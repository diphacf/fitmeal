"""Test cho scripts/simulate_payment.py (Issue #26).

Không cần Postgres hay backend thật: dùng một server HTTP tối thiểu chạy trong
luồng riêng, làm đúng hợp đồng trong docs/api_contract.md (kiểm HMAC bằng
compare_digest trên raw body, 401 khi sai chữ ký, payment_ref trùng thì không
xử lý lại).
"""
import hashlib
import hmac
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SECRET = "secret-chi-dung-cho-test"
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "simulate_payment.py"


def load_script():
    spec = importlib.util.spec_from_file_location("simulate_payment", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StandInState:
    def __init__(self, accept_any_signature: bool = False, duplicate_status: int = 200):
        self.accept_any_signature = accept_any_signature
        self.duplicate_status = duplicate_status
        self.order_status = "pending"
        self.processed = 0
        self.seen_refs: set[str] = set()
        self.raw_bodies: list[bytes] = []
        self.signatures: list[str] = []


@pytest.fixture
def make_server():
    servers = []

    def _make(accept_any_signature: bool = False, duplicate_status: int = 200):
        state = StandInState(accept_any_signature, duplicate_status)

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, code, obj):
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                signature = self.headers.get("X-Signature", "")
                state.raw_bodies.append(raw)
                state.signatures.append(signature)
                expected = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
                if not state.accept_any_signature and not hmac.compare_digest(expected, signature):
                    return self._reply(401, {"detail": "invalid signature"})
                body = json.loads(raw)
                if body["payment_ref"] in state.seen_refs:
                    return self._reply(state.duplicate_status, {"processed": False})
                state.seen_refs.add(body["payment_ref"])
                state.processed += 1
                state.order_status = "paid"
                return self._reply(200, {"processed": True})

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return state, f"http://127.0.0.1:{server.server_address[1]}"

    yield _make
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", SECRET)
    return load_script()


def run(script, monkeypatch, *argv):
    monkeypatch.setattr("sys.argv", ["simulate_payment.py", *argv])
    return script.main()


def test_sign_matches_documented_formula(script):
    body = b'{"order_id":1}'
    expected = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    assert script.sign(SECRET, body) == expected


def test_body_has_exactly_the_contract_fields(script):
    payload = json.loads(script.build_body(15, "SIM-15", 65000))
    assert payload == {"order_id": 15, "payment_ref": "SIM-15", "amount": 65000, "status": "paid"}


def test_valid_signature_marks_order_paid(script, make_server, monkeypatch):
    state, url = make_server()
    code = run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url)
    assert code == 0
    assert state.order_status == "paid"
    assert state.processed == 1


def test_signature_covers_the_exact_bytes_sent(script, make_server, monkeypatch):
    state, url = make_server()
    run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url)
    sent = state.raw_bodies[0]
    assert state.signatures[0] == hmac.new(SECRET.encode(), sent, hashlib.sha256).hexdigest()


def test_replay_does_not_process_twice(script, make_server, monkeypatch):
    state, url = make_server()
    code = run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url, "--replay")
    assert code == 0
    assert len(state.raw_bodies) == 2  # đã gửi 2 lần
    assert state.processed == 1  # nhưng chỉ xử lý 1 lần


@pytest.mark.parametrize("duplicate_status, expected_code", [(409, 0), (401, 1), (500, 1)])
def test_replay_status_rules(script, make_server, monkeypatch, duplicate_status, expected_code):
    # Lần 2 hợp lệ chỉ khi trả 2xx hoặc 409; 401/5xx nghĩa là server xử lý sai.
    state, url = make_server(duplicate_status=duplicate_status)
    code = run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url, "--replay")
    assert code == expected_code
    assert state.processed == 1


def test_bad_signature_is_rejected_and_order_untouched(script, make_server, monkeypatch):
    state, url = make_server()
    code = run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url, "--bad-signature")
    assert code == 0  # mong đợi 401 nên coi là đạt
    assert state.order_status == "pending"
    assert state.processed == 0


def test_script_fails_when_server_accepts_a_bad_signature(script, make_server, monkeypatch):
    _, url = make_server(accept_any_signature=True)
    code = run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url, "--bad-signature")
    assert code == 1


def test_missing_secret_exits_without_calling_server(script, make_server, monkeypatch, tmp_path):
    state, url = make_server()
    monkeypatch.delenv("PAYMENT_WEBHOOK_SECRET", raising=False)
    monkeypatch.setattr(script, "load_dotenv_if_needed", lambda: None)  # không đọc .env thật của repo
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url)
    assert "PAYMENT_WEBHOOK_SECRET" in str(exc.value)
    assert state.raw_bodies == []


def test_secret_is_never_printed(script, make_server, monkeypatch, capsys):
    _, url = make_server()
    run(script, monkeypatch, "--order-id", "15", "--amount", "65000", "--base-url", url, "--replay")
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err
