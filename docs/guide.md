# HƯỚNG DẪN THỰC HIỆN DỰ ÁN CHO TOÀN BỘ THÀNH VIÊN
**Dự án:** Website Thương Mại Điện Tử FITMEAL & Hệ Thống Quản Trị Thông Minh (AI Data Assistant + MCP + Auto Email Report)  
**Môn học:** Thương mại điện tử | **Nền tảng:** Python (FastAPI, dlt, DuckDB, dbt, Dagster, MCP, SMTP) & Web Responsive | **Quy mô:** 8 thành viên  
**Cách đọc:** Xem **Phần 0 (sơ đồ)** trước, sau đó nhảy tới phần dành cho đội của bạn.  
**Căn cứ nội dung:** `BÀI TẬP CHƯƠNG 2.docx` (Kế hoạch kinh doanh FITMEAL). Bảng đối chiếu từng mục ở **1.4**; danh sách những gì đã chỉnh ở **Phụ lục** cuối file.

> 💡 Sơ đồ dạng Mermaid hiển thị tự động trên **GitHub** và **VS Code** (cài extension *Markdown Preview Mermaid Support*). Nếu mở bằng Notepad, xem bản sơ đồ chữ (ASCII) ở mục 0.4.

---

## MỤC LỤC
0. [Sơ đồ tổng thể – "Bản đồ" của dự án](#phần-0-sơ-đồ-tổng-thể)
1. [Hiểu nhanh dự án FITMEAL, đối chiếu Chương 2, 12 yêu cầu Website & ai làm gì](#phần-1-hiểu-nhanh-dự-án--ai-làm-gì)
2. [Cài đặt môi trường (mọi người làm)](#phần-2-cài-đặt-môi-trường)
3. [Tạo project GitHub & thêm thành viên (PM làm)](#phần-3-tạo-project-github--thêm-thành-viên)
4. [Bộ lệnh Git đầy đủ](#phần-4-bộ-lệnh-git-đầy-đủ)
5. [Hướng dẫn code theo từng Team & từng Giai đoạn (Chi tiết MCP & Auto Email)](#phần-5-hướng-dẫn-code-theo-từng-team)
6. [Quy tắc chung, Checklist, Xử lý lỗi & Quy cách đóng gói nộp bài (.zip)](#phần-6-quy-tắc-chung-checklist-và-lỗi-thường-gặp)
7. [Mock data FITMEAL & Bản đồ rubric để hướng tới điểm A](#phần-7-mock-data--bản-đồ-rubric-để-hướng-tới-điểm-a)
8. [Deploy miễn phí & mở Website trên điện thoại](#phần-8-deploy-miễn-phí--mở-website-trên-điện-thoại)
9. [Phụ lục: Nhật ký chỉnh sửa theo BÀI TẬP CHƯƠNG 2](#phụ-lục-nhật-ký-chỉnh-sửa-theo-bài-tập-chương-2)

---

## PHẦN 0: SƠ ĐỒ TỔNG THỂ

### 0.1. Sơ đồ kiến trúc hệ thống (hệ thống gồm những gì?)

```mermaid
flowchart LR
    subgraph KH["👤 LUỒNG KHÁCH HÀNG (WEBSITE TMĐT)"]
        U["Khách hàng<br/>(Desktop / Mobile)"] --> WEB["🌐 Website FITMEAL (Responsive)<br/>TEAM WEB FRONTEND<br/>1. Lọc, tìm kiếm | 2. Sắp xếp<br/>3. Đăng nhập/xuất | 4. Giỏ hàng, thanh toán<br/>5. Ảnh sản phẩm | 6. Responsive<br/>7. Liên hệ, feedback | 8. Khuyến mại, giá mới/cũ<br/>9. Chính sách đổi trả, vận chuyển<br/>10. Google Maps | 11. Đánh giá, bình luận"]
    end

    subgraph BE["⚙️ BACKEND – TEAM BACKEND"]
        API["FastAPI + Uvicorn<br/>/api/auth /api/meals /api/orders<br/>/api/subscriptions /api/reviews<br/>/api/feedbacks /api/payments /api/admin"]
        PG[("PostgreSQL – OLTP (7 bảng)<br/>Users | Meals | Subscriptions<br/>Orders | OrderItems<br/>Reviews | Feedbacks")]
        API <--> PG
    end

    WEB -- "HTTP / REST JSON" --> API
    API -- "QR động MoMo / VNPay / Chuyển khoản / COD" --> WEB
    APP["🛵 GrabFood / ShopeeFood<br/>(bán lẻ qua nền tảng,<br/>chiết khấu 15–20%)"] -- "nhập đơn<br/>(sales_channel)" --> API

    subgraph DA["📊 AI ANALYTICS & MCP – TEAM DATA & AI"]
        DLT["dlt<br/>(kéo data)"] --> DDB[("DuckDB<br/>Kho dữ liệu OLAP")]
        DDB --> DBT["dbt<br/>(làm sạch, bảng chuẩn:<br/>fct_monthly_financials,<br/>fct_product_performance,<br/>fct_subscription_metrics)"]
        DAG["Dagster<br/>(lập lịch tự động)"] -. "điều phối" .-> DLT
        DAG -. "điều phối" .-> DBT
        MCP["🔌 FITMEAL MCP Server<br/>(FastMCP: Phân tích KD +<br/>Xuất file CSV/HTML + Gửi Mail)"]
        DBT --> MCP
    end

    PG -- "đọc dữ liệu" --> DLT

    subgraph AD["🛡️ LUỒNG TRANG QUẢN TRỊ (YÊU CẦU SỐ 12) & BÁO CÁO EMAIL"]
        A["Admin Website"] --> WAD["🖥️ Trang Quản Trị (/admin)<br/>Quản lý Thực đơn, Đơn hàng, Gói ăn,<br/>Duyệt Feedback & Khung Chat AI MCP"]
        WAD <--> API
        API <--> CL["Claude API<br/>(AI Data Assistant)"]
        CL <--> MCP
        MCP -- "Xuất báo cáo HTML/CSV<br/>& Gửi qua SMTP" --> MAIL["📧 Hòm thư Email Admin<br/>(Nhận báo cáo tự động)"]
        DAG -. "Tự động kích hoạt<br/>báo cáo định kỳ" .-> MCP
    end

    classDef web fill:#dbeafe,stroke:#2563eb,color:#000;
    classDef be fill:#dcfce7,stroke:#16a34a,color:#000;
    classDef da fill:#fef3c7,stroke:#d97706,color:#000;
    class WEB,WAD,MAIL web;
    class API,PG be;
    class DLT,DDB,DBT,DAG,MCP,CL da;
```

### 0.2. Sơ đồ luồng người dùng & luồng Admin phân tích – gửi báo cáo qua Email

```mermaid
sequenceDiagram
    actor K as Khách hàng
    participant W as Website FITMEAL
    participant API as FastAPI Backend
    participant DB as PostgreSQL
    participant P as MoMo/VNPay/Chuyển khoản/COD
    participant CL as Claude API + MCP Server
    participant M as Hòm thư Email Admin

    Note over K,P: 1. LUỒNG KHÁCH HÀNG MUA SUẤT ĂN LẺ (65K) HOẶC ĐĂNG KÝ GÓI ĐỊNH KỲ (150K - 195K/NGÀY)
    K->>W: Truy cập Web -> Lọc chế độ (Chay/Mặn/Gym), Tìm kiếm, Sắp xếp theo giá/calo
    W->>API: GET /api/meals?diet_type=gym&sort_by=price_asc
    API->>DB: SELECT meals (kèm old_price, new_price, calories, protein_g)
    DB-->>API: Danh sách suất ăn & gói định kỳ
    API-->>W: JSON
    W-->>K: Hiển thị Ảnh sản phẩm, Giá cũ gạch ngang, Giá mới khuyến mãi, Đánh giá sao
    K->>W: Đăng nhập -> Thêm vào giỏ hàng -> Chọn khung giờ giao -> Chọn QR MoMo/VNPay, chuyển khoản hoặc COD
    W->>API: POST /api/orders (hoặc POST /api/subscriptions)
    API->>DB: INSERT orders + order_items (status=pending)
    API->>P: Tạo mã QR thanh toán động
    API-->>W: order_id + QR URL
    K->>P: Quét QR & thanh toán
    P->>API: POST /api/payments/webhook (status=paid)
    API->>DB: UPDATE status=paid
    API-->>W: Thông báo chốt đơn thành công & Lịch giao từ Bếp trung tâm
    Note over API,DB: Bếp xử lý theo quy trình Mục 5.2 Chương 2: confirmed, preparing, cooking, packed, delivering, delivered
    K->>W: Sau bữa ăn: Gửi Đánh giá (1-5 sao + Bình luận) hoặc Gửi Feedback tại trang Liên hệ

    Note over W,M: 2. LUỒNG ADMIN PHÂN TÍCH TRÊN TRANG QUẢN TRỊ & TỰ ĐỘNG XUẤT BÁO CÁO GỬI EMAIL
    actor A as Admin Website
    A->>W: Mở Trang Quản Trị (/admin) -> Nhập câu hỏi phân tích & tích chọn "Xuất báo cáo gửi Email"
    W->>API: POST /api/admin/ai-analyze (prompt, send_email=True)
    API->>CL: Gửi yêu cầu tới Claude kèm danh sách MCP Tools
    CL->>CL: Gọi MCP Tools (get_fitmeal_financial_overview, compare_plan_vs_actual, run_sql, forecast_central_kitchen_prep)
    CL->>CL: Gọi MCP Tool (export_and_email_report) trích xuất CSV/HTML & gửi qua SMTP
    CL-->>M: 📧 Gửi Email kèm bảng tổng hợp KPI + File báo cáo .CSV đính kèm tới Admin
    CL-->>API: Trả về nội dung phân tích & xác nhận đã gửi mail
    API-->>W: Hiển thị báo cáo trực quan trên Trang Quản Trị + Thông báo gửi Email thành công
```

### 0.3. Sơ đồ lộ trình 4 giai đoạn & ai làm gì ở từng giai đoạn

```mermaid
flowchart TD
    G1["🟦 GIAI ĐOẠN 1: KHẢO SÁT & THIẾT KẾ<br/>Business: API Contract, Mock Data FITMEAL, khung Báo cáo Word<br/>Backend: Tạo 7 bảng PostgreSQL & nạp seed.sql<br/>Web Frontend + Data: Đọc tài liệu, cài môi trường, dựng khung HTML/CSS (KHÔNG code logic)"]
    G2["🟩 GIAI ĐOẠN 2: PHÁT TRIỂN ĐỘC LẬP<br/>Backend: Viết API trả dữ liệu giả + Auth JWT + CRUD<br/>Web Frontend: Code giao diện 12 chức năng Website dựa trên dữ liệu giả<br/>Data & AI: Viết pipeline dlt kéo 7 bảng giả sang DuckDB"]
    G3["🟨 GIAI ĐOẠN 3: TÍCH HỢP & MCP AUTO-REPORT<br/>Web gọi API thật -> Đặt đơn/Gói ăn/Đánh giá/Feedback vào PostgreSQL<br/>Data: dbt + Dagster + MCP Server + Claude phân tích trên Trang Quản Trị & Gửi Email báo cáo"]
    G4["🟥 GIAI ĐOẠN 4: KIỂM THỬ, DEPLOY & ĐÓNG GÓI (.ZIP)<br/>Code Freeze, test lỗi, deploy để mở Website trên điện thoại (Phần 8)<br/>Hoàn thiện Báo cáo (.docx có bảng % tham gia) + Slide (.pptx) + Source code<br/>Nén thành file TMDT_NHOM_X.zip nộp lên hệ thống"]

    G1 -- "đạt ≥ 80%" --> G2
    G2 -- "đạt ≥ 80%" --> G3
    G3 -- "đạt ≥ 80%" --> G4
```

### 0.4. Bản sơ đồ chữ (ASCII) – dùng khi không xem được Mermaid

```
 KHÁCH HÀNG (Trình duyệt Desktop / Mobile)
        |
        v
 [Website FITMEAL: 12 chức năng]  <--- Team Web Frontend
        |  HTTP/JSON
        v
 [FastAPI Backend] <--> [PostgreSQL (7 bảng)]  <--- Team Backend
        |                        |
        | QR MoMo / COD          | dlt (kéo data)
        v                        v
 (trả về khách)         [DuckDB] -> [dbt] -> [FITMEAL MCP Server]  <--- Team Data & AI
 [GrabFood/ShopeeFood] --(nhập đơn bán lẻ, phí nền tảng 15–20%)--> [FastAPI Backend]
                                ^  Dagster lập lịch     |
                                                        v
 ADMIN (Trang Quản Trị /admin) <--> [Claude API] <------+
                                                        |
                                                        +--> Xuất file HTML/CSV & Gửi SMTP
                                                        v
                                             [📧 Email của Admin Website]
```

### 0.5. Bảng "Tôi cần đọc gì?"

| Bạn thuộc đội | Đọc phần | Việc đầu tiên |
|---|---|---|
| **Business (PM)** | 3, 5.1, 6.5 | Tạo GitHub repo, mời 7 người, lập bảng phân công % tham gia |
| **Business (BA/QA)** | 5.1, 7 | Viết API Contract, chuẩn bị mock data FITMEAL, viết Test Cases |
| **Backend** | 5.2 | Tạo schema PostgreSQL (7 bảng), nạp `seed.sql` |
| **Web Frontend** | 5.3 | Cài môi trường, đọc API Contract, chia nhau 12 chức năng Website |
| **Data & AI (MCP)** | 5.4 | Cài môi trường, đọc schema, tạo Mật khẩu ứng dụng Gmail để gửi báo cáo |

---

## PHẦN 1: HIỂU NHANH DỰ ÁN & AI LÀM GÌ

### 1.1. Tóm tắt đề tài FITMEAL (theo `BÀI TẬP CHƯƠNG 2.docx`)
- **Mục tiêu dự án:** Xây dựng Website thương mại điện tử **FITMEAL – Dịch vụ đặt suất ăn theo chế độ dinh dưỡng** (Ăn chay, Ăn cân bằng/Mặn, Tăng cơ giảm mỡ/Gym) chế biến từ **Bếp trung tâm** tại TP. Hồ Chí Minh; kết hợp **Trang Quản Trị Thông Minh (`/admin`)** tích hợp **AI Data Assistant (Claude + MCP)** giúp phân tích kết quả kinh doanh, tự động xuất báo cáo (CSV/HTML) và gửi Email trực tiếp tới Admin.
- **Mô hình doanh thu (Mục tiêu tỷ trọng: 60% Subscription / 40% Retail):**
  1. **Suất ăn lẻ (Retail - 40% doanh thu):** Giá bán trung bình **65.000 VNĐ/suất** (khách hàng vãng lai hoặc đặt thử nghiệm từng bữa).
  2. **Gói đăng ký định kỳ (Subscription - 60% doanh thu, gồm 3 bữa Sáng, Trưa, Tối mỗi ngày, đăng ký theo tuần/tháng):**
     - **Gói Chay:** `140.000 VNĐ/ngày` (khoảng 47.000đ/bữa) – Sử dụng đạm thực vật, nấm, đậu và rau củ theo mùa, tối ưu chi phí nguyên liệu.
     - **Gói Mặn (Cân bằng):** `155.000 VNĐ/ngày` (khoảng 52.000đ/bữa) – Thực đơn đa dạng thịt, cá, gia cầm, cung cấp lượng calo tiêu chuẩn cho dân văn phòng.
     - **Gói Gym:** `185.000 VNĐ/ngày` (khoảng 62.000đ/bữa) – Sử dụng đạm chất lượng cao (bò, cá hồi, ức gà), tinh bột hấp thụ chậm, điều chỉnh tỷ lệ dinh dưỡng theo mục tiêu tăng cơ/giảm mỡ.
- **Các chỉ số tài chính cốt lõi (Lộ trình hòa vốn 10 tháng):**
  - **Vốn đầu tư ban đầu:** `100.000.000 VNĐ` (Dòng tiền lũy kế Tháng 0 = `-100.000.000 VNĐ`).
  - **Chi phí biến đổi (COGS – Giá vốn hàng bán):** Chiếm **40–45% doanh thu** (gồm nguyên vật liệu thực phẩm, hộp bã mía + nĩa gỗ thân thiện môi trường, và chi phí hao hụt 3–5%).
  - **Chi phí cố định & vận hành (Fixed Costs):** Khởi điểm **43.000.000 VNĐ/tháng** (Mặt bằng bếp trung tâm: 8 triệu; Nhân sự bếp chính, phụ bếp, đóng gói/CSKH: 22 triệu; Marketing & khuyến mãi: 10 triệu; Công nghệ, điện, nước, website: 3 triệu) và tăng dần lên **55.000.000 VNĐ/tháng** ở Tháng 10 khi mở rộng quy mô.
  - **Cột mốc tài chính:** Tháng 1–2 chịu lỗ (dòng tiền lũy kế chạm đáy `-120 triệu` ở Tháng 2) → **Tháng 3 bắt đầu hòa vốn hoạt động** (Doanh thu 75 triệu, Lợi nhuận ròng `+2 triệu`) → **Tháng 10 thu hồi toàn bộ 100 triệu vốn đầu tư** (Doanh thu 130 triệu, Chi phí biến đổi 52 triệu, Chi phí cố định 55 triệu, Lợi nhuận ròng `+23 triệu`, Biên lợi nhuận ròng `17,7%`, Dòng tiền lũy kế = `0`).
- **Kênh bán & khoản phát sinh ngoài Bảng 7.3 (Mục 2.3, 7.1, 7.2):**
  - Kênh: Website FITMEAL (kênh chính), Facebook, TikTok và ứng dụng giao đồ ăn (GrabFood, ShopeeFood).
  - Đơn bán lẻ qua ứng dụng giao đồ ăn chịu **phí chiết khấu nền tảng 15–20%**; đơn bán lẻ thường phát sinh **phí giao hàng từng đơn**.
  - Bảng 7.3 **không** tách riêng hai khoản này. Hệ thống ghi chúng thành cột riêng (`platform_fee`, `shipping_fee`) và báo cáo thành dòng riêng, để số liệu chính vẫn đối chiếu được với Bảng 7.3.
- **Tiếp thị & giữ chân khách hàng (Mục 4.2, 4.3):** ngân sách marketing 10 triệu/tháng; ưu đãi khách lần đầu, giảm giá gói dài hạn, giới thiệu bạn bè; tích điểm, ưu đãi gia hạn gói, khảo sát hài lòng định kỳ; cho phép **đổi món trong phạm vi gói**; mục tiêu tăng tỷ lệ quay lại và **CLV**.
- **Quy trình vận hành (Mục 5.2):** Khách đặt hàng → Xác nhận đơn → Chuẩn bị nguyên liệu → Chế biến → Đóng gói → Giao hàng → Tiếp nhận phản hồi.

**Bảng 7.3 – Kế hoạch 10 tháng (đơn vị: triệu VNĐ).** Team Data đưa bảng này vào dbt seed `plan_monthly_targets.csv` để AI so sánh thực tế với kế hoạch:

| Tháng | Doanh thu | Chi phí biến đổi | Chi phí cố định | Lợi nhuận ròng | Dòng tiền lũy kế |
|:---:|---:|---:|---:|---:|---:|
| 0 | – | – | – | – | (100) |
| 1 | 50 | 22 | 43 | (15) | (115) |
| 2 | 65 | 27 | 43 | (5) | (120) |
| 3 | 75 | 30 | 43 | 2 | (118) |
| 4 | 85 | 34 | 43 | 8 | (110) |
| 5 | 95 | 38 | 45 | 12 | (98) |
| 6 | 105 | 42 | 48 | 15 | (83) |
| 7 | 115 | 46 | 51 | 18 | (65) |
| 8 | 120 | 48 | 52 | 20 | (45) |
| 9 | 125 | 50 | 53 | 22 | (23) |
| 10 | 130 | 52 | 55 | 23 | 0 (hoàn vốn) |

### 1.2. Bản đồ đối chiếu 12 chức năng bắt buộc trong `TMDT_CASE STUDY.pdf`

| STT | Yêu cầu chức năng trong PDF | Cách triển khai trên Website FITMEAL | Đội phụ trách |
|:---:|---|---|---|
| 1 | **Lọc, tìm kiếm** | Tìm kiếm theo tên món/nguyên liệu (ức gà, cá hồi, nấm...); lọc theo chế độ ăn (`Chay`, `Mặn`, `Gym`), loại sản phẩm (`Suất lẻ`, `Gói tuần`, `Gói tháng`), mức Calo | Web FE + Backend |
| 2 | **Sắp xếp** | Sắp xếp danh sách món theo: Giá tăng dần, Giá giảm dần, Hàm lượng Protein/Calo, Bán chạy nhất, Điểm đánh giá cao nhất | Web FE + Backend |
| 3 | **Đăng nhập, đăng xuất** | Đăng ký/Đăng nhập bằng Email & Mật khẩu (JWT/Session); phân quyền Khách hàng (`customer`) và Quản trị viên (`admin`); xem lịch sử đơn & gói ăn | Web FE + Backend |
| 4 | **Giỏ hàng, thanh toán** | Thêm/tăng giảm/xóa suất ăn lẻ & gói định kỳ trong giỏ; chọn khung giờ giao hàng; thanh toán bằng QR động MoMo/VNPay, chuyển khoản hoặc COD | Web FE + Backend |
| 5 | **Ảnh sản phẩm** | Hình ảnh trực quan từng suất ăn và gói combo kèm nhãn dinh dưỡng (`Calories`, `Protein`, `Carbs`, `Fat`) | Business + Web FE |
| 6 | **Responsive** | Tương thích hoàn toàn trên màn hình Mobile, Tablet và Desktop (dùng TailwindCSS / Bootstrap 5) | Web FE |
| 7 | **Liên hệ, feedback** | Trang Liên hệ có Form gửi Feedback / Yêu cầu tư vấn chế độ ăn lưu trực tiếp vào Database để bộ phận CSKH phản hồi | Web FE + Backend |
| 8 | **Khuyến mại, giá mới, giá cũ** | Hiển thị `old_price` (giá cũ gạch ngang) và `new_price` (giá khuyến mãi trải nghiệm hoặc ưu đãi đăng ký gói dài hạn) + ô nhập mã giảm giá | Web FE + Backend |
| 9 | **Chính sách đổi trả, bảo hành, vận chuyển** | Trang Chính sách trình bày rõ: Cam kết VSATTP, sử dụng hộp bã mía thân thiện môi trường, đổi suất mới/hoàn tiền trong 2h nếu lỗi bảo quản, quy định giao hàng 3 bữa/ngày *(mức “2h” là đề xuất của nhóm; Chương 2 chỉ yêu cầu tuân thủ VSATTP và bao bì thân thiện môi trường)* | Business + Web FE |
| 10 | **Google Maps** | Nhúng bản đồ Google Maps (`<iframe>`) chỉ đường tới **Bếp trung tâm FITMEAL tại TP. Hồ Chí Minh** ở trang Liên hệ và Footer | Web FE |
| 11 | **Đánh giá sản phẩm, bình luận** | Khách hàng chấm điểm từ 1–5 sao (`rating`) và viết bình luận nhận xét hương vị dưới trang chi tiết từng suất ăn/gói ăn | Web FE + Backend |
| 12 | **Trang quản trị (Admin Dashboard)** | Quản lý thực đơn, đơn hàng (cập nhật trạng thái xử lý theo quy trình Mục 5.2), lịch giao Subscription, thông tin khách hàng, duyệt Feedback **+ Tích hợp Trợ lý AI MCP phân tích kinh doanh & Tự động xuất báo cáo gửi Email tới Admin** | Tất cả các đội |

### 1.3. Phân công 8 thành viên

| Đội | Người | Vai trò | Sản phẩm bàn giao |
|---|:---:|---|---|
| **Business** | 2 | 1 PM, 1 BA/QA | Kế hoạch dự án, API Contract, Mock Data FITMEAL, Test Cases, Báo cáo Word (`.docx`) có bảng % tham gia, Slide thuyết trình (`.pptx`) |
| **Web Frontend** | 2 | 2 Web UI Dev | **Website Khách hàng** (11 chức năng giao diện, Responsive) + **Trang Quản Trị (`/admin`)** tích hợp bảng điều khiển AI MCP |
| **Backend** | 2 | 2 API Dev | Schema PostgreSQL (7 bảng), FastAPI (Auth, Meals, Subscriptions, Orders, Reviews, Feedbacks, QR Payment, Admin API) |
| **Data & AI (MCP)** | 2 | 2 Data/MCP Dev | Pipeline `dlt → DuckDB → dbt → Dagster`, **FITMEAL MCP Server** (phân tích KD + xuất báo cáo CSV/HTML + gửi Email SMTP tới Admin) |

**Quy tắc vàng:** Giai đoạn sau chỉ bắt đầu khi giai đoạn trước đạt **80%**. Phải hoàn thành **≥ 85%** công việc tổng thể theo tiêu chí chấm điểm nhóm.

### 1.4. Đối chiếu `BÀI TẬP CHƯƠNG 2.docx` → dự án

| Mục Chương 2 | Nội dung chính | Thể hiện trong dự án | Đội |
|---|---|---|---|
| 1. Tóm tắt dự án | 130 triệu/tháng ở Tháng 10; tỷ trọng 60/40; hoàn vốn 100 triệu trong 10 tháng | KPI trên Trang Quản Trị, `expected_kpis.json`, seed `plan_monthly_targets.csv` | Business + Data |
| 2.1 Tầm nhìn, sứ mệnh | Suất ăn dinh dưỡng tiện lợi, giao tận nơi | Trang “Về FITMEAL” (tùy chọn) + phần mở đầu báo cáo | Business + Web FE |
| 2.2 Mô hình B2C/D2C | Retail + Subscription trả trước | `meal_type`, `order_type`, trang đăng ký gói | Backend + Web FE |
| 2.3 BMC | Kênh: Website, Facebook, TikTok, app giao đồ ăn; đối tác thanh toán, vận chuyển | `sales_channel`, link mạng xã hội ở Footer, 4 hình thức thanh toán; bảng BMC trong báo cáo và slide | Business + Backend |
| 3.1 Khách hàng mục tiêu | Văn phòng 22–40 tuổi, người tập gym, sinh viên | Cột `users.segment`; bộ lọc Chay/Mặn/Gym | Backend + Data |
| 3.2–3.3 Thị trường, SWOT | Lợi thế: thực đơn linh hoạt, thông tin dinh dưỡng minh bạch | Nhãn Calories/Protein/Carbs/Fat trên từng món; SWOT trong báo cáo | Business + Web FE |
| 4.1 Sản phẩm & giá | 4 dòng: suất lẻ, gói chay, gói cân bằng, gói gym; giá ưu đãi cho gói dài hạn | Giá cũ/giá mới, gói 7/14/30 ngày | Web FE + Backend |
| 4.2 Quảng bá | 10 triệu/tháng; ưu đãi lần đầu, giảm giá gói dài hạn, giới thiệu bạn bè | Ô mã giảm giá, `discount_amount` | Web FE + Backend |
| 4.3 Giữ chân khách hàng | Tích điểm, ưu đãi gia hạn, khảo sát hài lòng, đổi món trong gói, CLV | `loyalty_points`, `renewed_from_id`, API đổi món, `fct_subscription_metrics` | Backend + Data |
| 5.1 Nền tảng công nghệ | Chọn chế độ ăn, số suất, thời gian giao; chuyển khoản, ví điện tử, COD; quản lý đơn, lịch đăng ký, khách hàng; bảo vệ dữ liệu | 12 chức năng + `delivery_time_slot`, `bank_transfer`, JWT, `.env` | Tất cả |
| 5.2 Quy trình vận hành | 7 bước từ đặt hàng đến phản hồi | `fulfillment_status`, MCP dự báo bếp, form đánh giá/feedback | Backend + Data |
| 6. Tổ chức nhân sự | 5 bộ phận, có thể kiêm nhiệm | Mô tả trong báo cáo; hệ thống chỉ phân quyền `customer`/`admin` | Business |
| 7.1–7.4 Tài chính | Giá bán, COGS 40–45%, chi phí cố định, Bảng 7.3, các giai đoạn lỗ/hòa vốn/hoàn vốn | `fct_monthly_financials`, `fct_plan_vs_actual`, MCP | Data |
| 8. Kết luận | Cần kiểm chứng bằng kết quả kinh doanh thực tế | Trang Quản Trị so sánh thực tế với kế hoạch; nói rõ dữ liệu là mô phỏng | Tất cả |

---

## PHẦN 2: CÀI ĐẶT MÔI TRƯỜNG
*(Mọi thành viên làm trong Giai đoạn 1)*

### 2.1. Công cụ cần cài
| Công cụ | Dùng để | Kiểm tra |
|---|---|---|
| Python 3.11+ | Ngôn ngữ chính (Backend, Data, MCP) | `python --version` |
| Git | Quản lý code | `git --version` |
| VS Code | Soạn code | — |
| Docker Desktop | Chạy PostgreSQL nhanh | `docker --version` |
| Trình duyệt Web (Chrome/Edge) | Test Website, DevTools Responsive & Trang Quản Trị | — |

### 2.2. Cấu hình Git lần đầu
```bash
git config --global user.name "Ten Cua Ban"
git config --global user.email "email-dang-ky-github@example.com"
```

### 2.3. Clone project & tạo môi trường ảo
```bash
git clone https://github.com/<ten-org-hoac-user>/fitmeal-ecommerce.git
cd fitmeal-ecommerce

python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 2.4. File `.env` (KHÔNG BAO GIỜ commit lên GitHub)
Copy `.env.example` thành `.env` rồi điền:
```env
# 1. Cấu hình Backend & PostgreSQL
DATABASE_URL=postgresql://fitmeal:fitmeal123@localhost:5432/fitmeal_db
API_BASE_URL=http://localhost:8000
JWT_SECRET_KEY=fitmeal_secret_key_2026

# Tham số kinh doanh (Mục 7.1–7.2 Chương 2). Mức cụ thể là giả định của nhóm.
# Chiết khấu GrabFood/ShopeeFood: Chương 2 ghi 15–20%
PLATFORM_FEE_RATE=0.18
# Phí giao đơn lẻ: Chương 2 không nêu mức, nhóm tự đặt
RETAIL_SHIPPING_FEE=15000

# 2. Cấu hình Kho dữ liệu DuckDB & Claude AI (MCP)
DUCKDB_PATH=./data/fitmeal_warehouse.duckdb
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-5-5

# 3. Cấu hình SMTP Gửi Báo Cáo Tự Động Tới Email Admin
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=fitmeal.system.report@gmail.com
SMTP_APP_PASSWORD=xxxx_xxxx_xxxx_xxxx
ADMIN_EMAIL_RECIPIENT=admin.fitmeal@gmail.com
REPORT_EXPORT_DIR=./reports_exported

# 4. Chế độ Trợ lý AI (Phần 8.7): tools = miễn phí, claude = tốn credit, off = tắt (dùng trên Render)
AI_MODE=tools
```
> ⚠️ API key và `SMTP_APP_PASSWORD` là **bí mật**. Lộ lên GitHub = bị khóa tài khoản. Luôn kiểm tra `.gitignore` có dòng `.env`.

### 2.5. Cách lấy `SMTP_APP_PASSWORD` (Mật khẩu ứng dụng Gmail) để MCP gửi mail
1. Mở tài khoản Google (Gmail dùng để gửi báo cáo) → chọn **Quản lý tài khoản Google (Manage your Google Account)** → tab **Bảo mật (Security)**.
2. Bật **Xác minh 2 bước (2-Step Verification)**.
3. Tại ô tìm kiếm trên cùng, gõ **Mật khẩu ứng dụng (App passwords)** → tạo mật khẩu mới với tên `FITMEAL_MCP` → copy chuỗi 16 ký tự và dán vào `SMTP_APP_PASSWORD` trong file `.env`.

### 2.6. Chạy PostgreSQL bằng Docker (Team Backend tạo file này)
`docker-compose.yml`:
```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: fitmeal
      POSTGRES_PASSWORD: fitmeal123
      POSTGRES_DB: fitmeal_db
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
volumes:
  pgdata:
```
Chạy: `docker compose up -d`

### 2.7. Thư viện cần cài (`requirements.txt`)
Mọi thành viên chạy **một lệnh** (nhớ bật `venv` trước):
```bash
pip install -r requirements.txt
```
Nội dung chuẩn của `requirements.txt`:
```text
# Nhóm Chung
python-dotenv>=1.0.0
requests>=2.31.0
httpx>=0.27.0
pydantic>=2.7.0
pandas>=2.2.0
Faker>=25.0.0

# Nhóm Backend & Website
fastapi>=0.111.0
uvicorn[standard]>=0.30.0
SQLAlchemy>=2.0.30
psycopg2-binary>=2.9.9
jinja2>=3.1.4
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4
qrcode[pil]>=7.4.2
python-multipart>=0.0.9

# Nhóm Data & AI (MCP)
duckdb>=1.0.0
dlt[duckdb,postgres]>=0.5.0
dbt-core>=1.8.0
dbt-duckdb>=1.8.0
dagster>=1.7.0
dagster-webserver>=1.7.0
dagster-dbt>=0.23.0
mcp[cli]>=1.2.0,<2.0.0
anthropic>=0.34.0

# Nhóm Kiểm thử
pytest>=8.2.0
pytest-asyncio>=0.23.0
ruff>=0.4.0
```

| Nhóm | Thư viện | Dùng để | Đội chính |
|---|---|---|---|
| Chung | `python-dotenv`, `requests`, `httpx`, `pydantic`, `pandas`, `Faker` | Đọc `.env`, gọi API, kiểm tra dữ liệu, xuất bảng CSV/HTML, sinh dữ liệu giả | Tất cả |
| Backend & Web | `fastapi`, `uvicorn[standard]`, `SQLAlchemy`, `psycopg2-binary`, `jinja2`, `python-jose[cryptography]`, `passlib[bcrypt]`, `qrcode[pil]`, `python-multipart` | API, giao diện Web, đăng nhập JWT, kết nối PostgreSQL, tạo ảnh QR thanh toán | Backend + Web FE |
| Data & AI (MCP) | `duckdb`, `dlt[duckdb,postgres]`, `dbt-core`, `dbt-duckdb`, `dagster`, `dagster-webserver`, `dagster-dbt`, `mcp[cli]`, `anthropic` | Kho dữ liệu OLAP, ETL, làm sạch dữ liệu, lập lịch tự động, MCP Server, gọi Claude | Data & AI |
| Kiểm thử | `pytest`, `pytest-asyncio`, `ruff` | Test và kiểm tra chất lượng code | Tất cả |

**Lưu ý quan trọng:**
- `mcp` được ghim `<2.0.0` để khớp với cú pháp `from mcp.server.fastmcp import FastMCP` trong Phần 5.4.
- Thư viện gửi mail `smtplib` và `email.message` đã có sẵn trong Python chuẩn, không cần cài đặt thêm.
- Thêm thư viện mới: cài xong phải ghi vào `requirements.txt` trong cùng Pull Request, rồi báo cả nhóm chạy lại `pip install -r requirements.txt`.

### 2.8. Nạp dữ liệu mock FITMEAL vào PostgreSQL
Bộ dữ liệu đã tạo sẵn trong `mock_data/` (chi tiết ở Phần 7). Cách nạp:
```bash
# Mac/Linux/Git Bash
docker compose up -d
docker compose exec -T db psql -U fitmeal -d fitmeal_db < mock_data/seed.sql

# Windows PowerShell (không dùng được dấu "<")
Get-Content mock_data\seed.sql -Raw | docker compose exec -T db psql -U fitmeal -d fitmeal_db
```
Kiểm tra đã nạp đúng:
```bash
docker compose exec db psql -U fitmeal -d fitmeal_db -c "SELECT COUNT(*) FROM orders;"
```
Kết quả đúng: `2093`. Muốn sinh lại dữ liệu: `python mock_data/generate_mock_data.py` (dữ liệu cố định theo seed, ai chạy cũng ra cùng kết quả).

---

## PHẦN 3: TẠO PROJECT GITHUB & THÊM THÀNH VIÊN
*(Chỉ **PM** làm, các thành viên khác đọc để biết)*

### Bước 1: Tạo repository
1. Đăng nhập GitHub → bấm dấu **+** góc phải trên → **New repository**.
2. Đặt tên: `fitmeal-ecommerce`.
3. Chọn **Private** (dự án nhóm, tránh lộ).
4. Tick **Add a README file**, chọn `.gitignore` template **Python**.
5. Bấm **Create repository**.

### Bước 2: Thêm 7 thành viên còn lại
1. Vào repo → tab **Settings** → **Collaborators** (hoặc *Collaborators and teams*).
2. Bấm **Add people** → nhập username/email GitHub từng người → chọn quyền **Write**.
3. Mỗi thành viên sẽ nhận **email mời** → bấm **Accept invitation**.

### Bước 3: Tạo nhánh `dev`
Trên máy PM:
```bash
git clone https://github.com/<user>/fitmeal-ecommerce.git
cd fitmeal-ecommerce
git checkout -b dev
git push -u origin dev
```

### Bước 4: Khóa nhánh `main` và `dev` (không cho push trực tiếp)
1. **Settings** → **Branches** → **Add branch protection rule** (hoặc *Rulesets*).
2. Branch name pattern: `main` → tick:
   - ✅ *Require a pull request before merging*
   - ✅ *Require approvals* (1)
3. Lặp lại cho `dev`.
> Gói GitHub miễn phí có thể giới hạn tính năng này với repo private. Nếu không dùng được, **cả nhóm tuân thủ quy tắc bằng kỷ luật**: không push thẳng vào `main`/`dev`.

### Bước 5: Tạo cấu trúc thư mục chuẩn
PM (hoặc Backend) commit cấu trúc này lên `dev` để mọi người cùng làm:
```
fitmeal-ecommerce/
├── README.md
├── requirements.txt         # TẤT CẢ thư viện (xem mục 2.7)
├── requirements-web.txt     # chỉ thư viện Backend & Web, dùng khi deploy (Phần 8)
├── render.yaml              # cấu hình deploy Render (Phần 8.6)
├── .env.example
├── .gitignore               # phải có dòng: .env, venv/, *.duckdb, reports_exported/
├── docker-compose.yml
├── docs/
│   ├── api_contract.md      # Business viết
│   ├── test_cases.md        # BA/QA viết (kiểm tra 12 chức năng PDF + MCP Email)
│   ├── demo_script.md       # Kịch bản thuyết trình
│   ├── Bao_Cao_FITMEAL.docx # File Word báo cáo chính thức (có bảng % tham gia)
│   └── Slide_FITMEAL.pptx   # File trình chiếu
├── mock_data/               # đã có sẵn, xem Phần 7
│   ├── generate_mock_data.py
│   ├── seed.sql             # tạo 7 bảng + nạp dữ liệu FITMEAL vào PostgreSQL
│   ├── meals.json / meals.csv
│   ├── users.csv / subscriptions.csv / orders.csv / order_items.csv
│   ├── reviews.csv / feedbacks.csv
│   ├── expected_kpis.json   # đáp án chuẩn để QA đối chiếu báo cáo của AI MCP
│   └── plan_monthly_targets.csv # Bảng 7.3 Chương 2, dùng làm dbt seed
├── backend/                 # TEAM BACKEND
│   ├── main.py
│   ├── database.py
│   ├── models.py            # 7 bảng SQLAlchemy
│   ├── schemas.py
│   ├── auth.py              # Đăng nhập, Đăng xuất, Phân quyền Admin
│   ├── routers/
│   │   ├── meals.py         # Lọc, tìm kiếm, sắp xếp, giá cũ/giá mới
│   │   ├── orders.py        # Giỏ hàng & đặt suất ăn lẻ
│   │   ├── subscriptions.py # Đăng ký gói định kỳ (Chay 150k, Mặn 165k, Gym 195k)
│   │   ├── reviews.py       # Đánh giá sao & bình luận sản phẩm
│   │   ├── feedbacks.py     # Liên hệ & feedback khách hàng
│   │   ├── payments.py      # Tạo QR thanh toán & webhook
│   │   └── admin.py         # Quản trị + API gọi AI MCP phân tích & gửi Email
│   └── services/qr_service.py
├── web_frontend/            # TEAM WEB FRONTEND
│   ├── templates/
│   │   ├── base.html        # Navbar Responsive, Footer, Google Maps
│   │   ├── index.html       # Trang chủ, Khuyến mãi, Lọc, Tìm kiếm, Sắp xếp
│   │   ├── meal_detail.html # Chi tiết suất ăn, Dinh dưỡng, Giá cũ/mới, Bình luận
│   │   ├── subscription.html# Đăng ký gói ăn định kỳ (Chay / Mặn / Gym)
│   │   ├── cart.html        # Giỏ hàng & Thanh toán QR / COD
│   │   ├── login.html       # Đăng nhập / Đăng ký
│   │   ├── policy.html      # Chính sách đổi trả, bảo hành VSATTP, vận chuyển
│   │   ├── contact.html     # Liên hệ, Feedback & Bản đồ Google Maps Bếp trung tâm
│   │   └── admin.html       # Trang quản trị + Trợ lý AI MCP & Nút Xuất Báo Cáo Gửi Mail
│   └── static/
│       ├── css/
│       ├── js/
│       └── images/
└── data_platform/           # TEAM DATA & AI (MCP)
    ├── dlt_pipeline.py
    ├── dbt_project/
    ├── dagster_app/
    └── mcp_server/
        ├── server.py        # FITMEAL MCP Server (Truy vấn DuckDB + Xuất file + Gửi Mail)
        └── ai_client.py     # Kết nối Claude API với MCP Server cho Trang Quản Trị
```

### Bước 6: Tạo GitHub Project (bảng Kanban để theo dõi tiến độ)
1. Tab **Projects** → **New project** → chọn **Board**.
2. Tạo cột: `Backlog` → `Đang làm` → `Review` → `Xong`.
3. Mỗi việc là 1 **Issue** (tab **Issues** → **New issue**), gán cho đúng người (**Assignees**) và gắn nhãn đội (`business`, `frontend`, `backend`, `data`).
4. Mỗi giai đoạn tạo 1 **Milestone** (Settings của Issues → Milestones): `GD1`, `GD2`, `GD3`, `GD4`.

---

## PHẦN 4: BỘ LỆNH GIT ĐẦY ĐỦ

### 4.1. Quy trình 5 bước hằng ngày (BẮT BUỘC)

| Bước | Việc | Lệnh |
|:---:|---|---|
| 1 | Lấy code mới nhất | `git checkout dev` rồi `git pull origin dev` |
| 2 | Tạo nhánh riêng | `git checkout -b feature-ten-chuc-nang` |
| 3 | Code xong → lưu | `git add .` rồi `git commit -m "[team] Mô tả việc đã làm"` |
| 4 | Đẩy lên GitHub | `git push origin feature-ten-chuc-nang` |
| 5 | Tạo Pull Request | Trên GitHub: **Compare & pull request** → base: `dev` |

**Pull Request phải có 1 bạn khác review rồi mới bấm Merge.** Không tự merge code của mình khi chưa ai xem.

### 4.2. Quy ước đặt tên nhánh và commit
| Loại | Mẫu | Ví dụ |
|---|---|---|
| Nhánh tính năng | `feature-<team>-<tên>` | `feature-frontend-loc-sap-xep` |
| Nhánh sửa lỗi | `fix-<team>-<tên>` | `fix-data-gui-mail-mcp` |
| Commit | `[team] mô tả ngắn` | `[backend] thêm API đánh giá sản phẩm` |

### 4.3. Lệnh xem trạng thái
```bash
git status                  # file nào đã sửa?
git log --oneline -10       # 10 commit gần nhất
git branch                  # đang ở nhánh nào? (nhánh có dấu *)
git diff                    # xem chính xác dòng nào đã sửa
git branch -a               # liệt kê cả nhánh trên GitHub
```

### 4.4. Chuyển nhánh / tạo nhánh
```bash
git checkout dev                        # chuyển sang nhánh dev
git checkout -b feature-frontend-menu   # tạo + chuyển sang nhánh mới
git checkout feature-frontend-menu      # quay lại nhánh cũ
```

### 4.5. Cập nhật nhánh của bạn khi `dev` có code mới
Khi bạn đang làm dở và đồng đội đã merge code mới vào `dev`:
```bash
git checkout dev
git pull origin dev
git checkout feature-cua-ban
git merge dev          # gộp code mới của dev vào nhánh bạn
```

### 4.6. Xử lý xung đột (conflict)
Khi Git báo `CONFLICT`:
1. Mở file bị báo trong VS Code, tìm đoạn:
```
<<<<<<< HEAD
code của bạn
=======
code của đồng đội
>>>>>>> dev
```
2. Chọn giữ bên nào (hoặc gộp cả hai), **xóa 3 dòng đánh dấu** `<<<<<<<`, `=======`, `>>>>>>>`.
3. Lưu file rồi chạy:
```bash
git add .
git commit -m "Giải quyết conflict"
```
> Không chắc nên giữ code nào → **hỏi người viết đoạn code kia**, đừng đoán.

### 4.7. Cứu nguy khi làm sai

| Tình huống | Lệnh |
|---|---|
| Vứt bỏ **toàn bộ** thay đổi chưa commit, về trạng thái sạch | `git reset --hard HEAD` ⚠️ mất hết thay đổi |
| Bỏ thay đổi của **1 file** | `git checkout -- ten_file.py` |
| Bỏ `git add` vừa làm nhầm | `git reset` |
| Sửa lời nhắn commit vừa tạo (chưa push) | `git commit --amend -m "Lời nhắn mới"` |
| Hủy commit vừa tạo nhưng giữ code | `git reset --soft HEAD~1` |
| Cất tạm code đang dở để chuyển nhánh | `git stash` (lấy lại: `git stash pop`) |
| Lỡ code trên nhánh `dev` | `git stash` → `git checkout -b feature-moi` → `git stash pop` |
| Xóa nhánh đã merge xong | `git branch -d feature-cu` |

> ⚠️ **TUYỆT ĐỐI KHÔNG** dùng `git push --force` trên `main` hoặc `dev`.

### 4.8. Lỡ commit file bí mật (.env) lên GitHub
Báo ngay cho PM. **Đổi (revoke) API key hoặc mật khẩu ứng dụng Gmail đó ngay lập tức**, vì xóa file sau đó vẫn còn trong lịch sử Git.

---

## PHẦN 5: HƯỚNG DẪN CODE THEO TỪNG TEAM

> Mỗi team có 4 giai đoạn. Làm **đúng thứ tự**. Mỗi việc xong, tick ✅ và chuyển Issue sang cột "Xong".

---

### 5.1. TEAM BUSINESS (PM + BA/QA)

#### 🟦 Giai đoạn 1 – Khảo sát & thiết kế
**PM:**
- [ ] Tạo repo, mời thành viên, khóa nhánh, tạo cấu trúc thư mục, tạo Project board (Phần 3).
- [ ] Tạo Issue cho **mọi việc** bên dưới, gán người, đặt hạn.
- [ ] Họp đầu tuần/cuối tuần (15 phút): ai đang kẹt gì?

**BA/QA – viết `docs/api_contract.md`** (đây là tài liệu quan trọng nhất GĐ1, vì 3 team khác dựa vào đó):

| API | Method | Dữ liệu vào | Dữ liệu ra | Phục vụ yêu cầu PDF |
|---|---|---|---|---|
| `/api/meals` | GET | `q`, `diet_type` (`chay`/`man`/`gym`), `meal_type`, `sort_by` (`price_asc`, `price_desc`, `calories_asc`, `rating_desc`) | Danh sách `{id, name, diet_type, old_price, new_price, calories, protein_g, image_url, avg_rating, stock}` | 1. Lọc, tìm kiếm<br/>2. Sắp xếp<br/>5. Ảnh sản phẩm<br/>8. Khuyến mại, giá mới/cũ |
| `/api/auth/login` & `/register` | POST | `{email, password, full_name, phone, address}` | `{access_token, user_info, role}` | 3. Đăng nhập, đăng xuất |
| `/api/orders` | POST | `{user_id, order_type, sales_channel, payment_method, items:[{meal_id, quantity}], delivery_address, delivery_time_slot, coupon_code}` | `{order_id, subtotal, shipping_fee, discount_amount, total_price, status, qr_url}` | 4. Giỏ hàng, thanh toán |
| `/api/subscriptions` | POST | `{user_id, plan_type, duration_days, start_date, delivery_time_slot, payment_method}` | `{subscription_id, total_price, status, qr_url}` | Đặt gói Chay (150k) / Mặn (165k) / Gym (195k) |
| `/api/subscriptions/{id}/menu` | PATCH | `{date, meal_slot ('sang'/'trua'/'toi'), new_meal_id}` | `{ok: true}` (chỉ đổi sang món cùng `diet_type`) | Đổi món trong phạm vi gói (Mục 4.3 Chương 2) |
| `/api/meals/{id}/reviews` | GET / POST | `{user_id, rating (1-5), comment}` | Danh sách đánh giá & điểm sao trung bình | 11. Đánh giá sản phẩm, bình luận |
| `/api/feedbacks` | POST | `{full_name, email, phone, subject, message}` | `{ok: true, feedback_id}` | 7. Liên hệ, feedback |
| `/api/admin/dashboard` | GET | Header `Authorization: Bearer <admin_token>` | Thống kê nhanh đơn hàng, doanh thu, danh sách quản lý | 12. Trang quản trị |
| `/api/admin/orders/{id}/status` | PATCH | `{fulfillment_status}` | `{order_id, fulfillment_status}` | 12. Trang quản trị – quy trình xử lý đơn (Mục 5.2) |
| `/api/admin/customers` | GET | Header admin | Khách hàng kèm `segment`, `loyalty_points`, gói đang dùng | 12. Trang quản trị – quản lý khách hàng (Mục 5.1) |
| `/api/admin/ai-analyze` | POST | `{prompt, send_email: true/false, admin_email}` | `{analysis_markdown, exported_file, email_sent_status}` | 12. Trang quản trị (MCP phân tích + Gửi Email báo cáo) |

**Các trường dữ liệu phải thống nhất (cả nhóm dùng đúng tên này):**
- `users`: `id, email, password_hash, full_name, phone, address, role ('customer'/'admin'), segment ('office'/'gym'/'student'/'other'), loyalty_points, created_at`
- `meals`: `id, name, diet_type ('chay'/'man'/'gym'), meal_type ('retail'/'subscription'), old_price, new_price, cogs_estimate, calories, protein_g, carbs_g, fat_g, image_url, stock`
- `subscriptions`: `id, user_id, plan_type ('chay'/'man'/'gym'), duration_days (7 = 1 tuần, 14 = 2 tuần, 30 = 1 tháng), daily_price, total_price, start_date, end_date, delivery_time_slot, status, payment_method, renewed_from_id, created_at`
- `orders`: `id, user_id, subscription_id, order_type ('retail'/'subscription'), sales_channel ('website'/'grabfood'/'shopeefood'), total_price, discount_amount, shipping_fee, platform_fee, status ('pending'/'paid'/'cancelled'), fulfillment_status ('confirmed'/'preparing'/'cooking'/'packed'/'delivering'/'delivered'), payment_method ('momo'/'vnpay'/'bank_transfer'/'cod'), delivery_address, delivery_time_slot, created_at`
- `order_items`: `id, order_id, meal_id, quantity, unit_price, unit_cogs`
- `reviews`: `id, user_id, meal_id, rating, comment, created_at`
- `feedbacks`: `id, full_name, email, phone, subject, message, status, created_at`

> **Quy ước tiền:** `total_price` là số tiền khách trả (đã cộng `shipping_fee`, trừ `discount_amount`). **Doanh thu để đối chiếu Bảng 7.3** = `quantity × unit_price` trong `order_items` của đơn `paid`, không gồm phí giao hàng. `platform_fee` là chi phí riêng, không trừ vào doanh thu.

**Mock data:** nhóm đã có sẵn bộ dữ liệu trong `mock_data/` (45 suất ăn & gói định kỳ, 300 người dùng, 313 hợp đồng Subscription, 2.093 đơn hàng xuyên suốt 10 tháng, xem Phần 7). Ví dụ một dòng sản phẩm trong `meals.json`:
```json
[
  {
    "id": 1,
    "name": "Ức gà áp chảo sốt tiêu đen & Cơm gạo lứt",
    "diet_type": "gym",
    "meal_type": "retail",
    "old_price": 79000,
    "new_price": 65000,
    "cogs_estimate": 28000,
    "calories": 520,
    "protein_g": 42,
    "carbs_g": 55,
    "fat_g": 12,
    "image_url": "https://.../uc_ga_gao_lut.jpg",
    "stock": 120
  }
]
```
- [ ] Kiểm tra dữ liệu mock với `expected_kpis.json`; dùng file này làm **đáp án** để chấm câu trả lời và file báo cáo Email của AI MCP ở GĐ3.
- [ ] Tạo `mock_data/plan_monthly_targets.csv` từ Bảng 7.3 (mục 1.1), cột: `month, planned_revenue, planned_variable_cost, planned_fixed_cost, planned_net_profit, planned_cumulative_cash_flow` (đơn vị VNĐ). Đưa cho Team Data làm dbt seed.
- [ ] Bổ sung vào `generate_mock_data.py` các cột mới theo Chương 2 (`segment`, `loyalty_points`, `sales_channel`, `shipping_fee`, `platform_fee`, `fulfillment_status`, `renewed_from_id`, `bank_transfer`), chạy lại để có `seed.sql` mới, rồi kiểm tra lại `expected_kpis.json`.

#### 🟩 Giai đoạn 2
- [ ] Viết **test case** `docs/test_cases.md`: kiểm tra từng chức năng trong **12 yêu cầu của `TMDT_CASE STUDY.pdf`** (lọc, tìm kiếm, sắp xếp, đăng nhập/đăng xuất, giỏ hàng/thanh toán, ảnh sản phẩm, responsive trên điện thoại, liên hệ/feedback, khuyến mại giá mới/giá cũ, chính sách đổi trả/vận chuyển, Google Maps, đánh giá/bình luận, trang quản trị) và **luồng lỗi** (giỏ rỗng, số lượng âm, hết hàng, khách thường truy cập trang `/admin`).
- [ ] Soạn nội dung trang **Chính sách đổi trả, bảo hành VSATTP và vận chuyển** (cam kết nguyên liệu tươi sạch, hộp bã mía thân thiện môi trường, đổi mới trong 2h nếu lỗi bảo quản, giao 3 khung giờ/ngày) để đưa cho Team Web Frontend.
- [ ] Soạn nội dung trang **Về FITMEAL** (tùy chọn): tầm nhìn, sứ mệnh (Mục 2.1) và 3 nhóm khách hàng mục tiêu (Mục 3.1).
- [ ] Soạn **kịch bản thuyết trình** `docs/demo_script.md` (có đoạn mở Website trên điện thoại, xem Phần 8) và chuẩn bị khung báo cáo Word.

#### 🟨 Giai đoạn 3
- [ ] QA test từng luồng trên Website ngay khi 2 team ráp xong; ghi lỗi vào GitHub **Issues** (nhãn `bug`), nói rõ: *bước làm → kết quả thực tế → kết quả mong muốn*.
- [ ] Test câu hỏi Admin trên Trang Quản Trị (`/admin`): so sánh thực tế với Bảng 7.3, tiến độ hòa vốn 10 tháng, tỷ trọng 60% Subscription / 40% Retail, hiệu quả 3 gói Chay/Mặn/Gym, kiểm tra hòm thư xem Email báo cáo kèm file CSV có gửi về đúng không.

#### 🟥 Giai đoạn 4
- [ ] PM tuyên bố **Code Freeze** (từ lúc này chỉ sửa lỗi, không thêm tính năng).
- [ ] Hoàn thiện file báo cáo **`Bao_Cao_FITMEAL.docx`**: phần Kế hoạch kinh doanh giữ đúng 8 mục của `BÀI TẬP CHƯƠNG 2.docx` (Tóm tắt; Doanh nghiệp, mô hình & BMC; Thị trường & SWOT; Tiếp thị & bán hàng; Công nghệ & vận hành; Nhân sự; Tài chính với Bảng 7.3; Kết luận), sau đó là ảnh chụp 12 chức năng Website (cả bản điện thoại), kiến trúc MCP, link deploy và **Bảng danh sách nhóm + % tham gia**.
- [ ] Cùng Team Backend chọn cách deploy và tập demo trên điện thoại (Phần 8).
- [ ] Hoàn thiện **`Slide_FITMEAL.pptx`**, chuẩn bị kịch bản demo trực tiếp và phần phản biện nhóm khác.
- [ ] Tạo tag phiên bản cuối: `git tag v1.0` rồi `git push origin v1.0` (sau khi merge `dev` vào `main`), đóng gói file **`TMDT_NHOM_<SỐ NHÓM>.zip`** để nộp.

---

### 5.2. TEAM BACKEND (2 API Dev)

#### 🟦 Giai đoạn 1 – Thiết lập nền móng
- [ ] Chạy `docker compose up -d` để có PostgreSQL.
- [ ] Tạo schema `backend/models.py` / file SQL (**cách nhanh:** file `mock_data/seed.sql` đã chứa sẵn đúng schema 7 bảng này + dữ liệu mẫu, xem mục 2.8; đoạn SQL dưới đây để hiểu cấu trúc):

```sql
CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  full_name TEXT NOT NULL,
  phone TEXT,
  address TEXT,
  role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer','admin')),
  segment TEXT DEFAULT 'other' CHECK (segment IN ('office','gym','student','other')),  -- Mục 3.1
  loyalty_points INT NOT NULL DEFAULT 0,                                                 -- Mục 4.3
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE meals (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  diet_type TEXT NOT NULL CHECK (diet_type IN ('chay','man','gym')),
  meal_type TEXT NOT NULL CHECK (meal_type IN ('retail','subscription')),
  old_price NUMERIC(12,0) NOT NULL CHECK (old_price >= 0),
  new_price NUMERIC(12,0) NOT NULL CHECK (new_price >= 0),
  cogs_estimate NUMERIC(12,0) NOT NULL DEFAULT 27000,
  calories INT NOT NULL,
  protein_g INT NOT NULL,
  carbs_g INT NOT NULL,
  fat_g INT NOT NULL,
  image_url TEXT NOT NULL,
  description TEXT,
  stock INT DEFAULT 100
);

CREATE TABLE subscriptions (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id),
  plan_type TEXT NOT NULL CHECK (plan_type IN ('chay','man','gym')),
  duration_days INT NOT NULL CHECK (duration_days IN (7, 14, 30)),
  daily_price NUMERIC(12,0) NOT NULL,
  total_price NUMERIC(12,0) NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  delivery_time_slot TEXT DEFAULT '07:00-08:00',
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('pending','active','paused','completed','cancelled')),
  payment_method TEXT CHECK (payment_method IN ('momo','vnpay','bank_transfer','cod')),
  renewed_from_id INT REFERENCES subscriptions(id),   -- gói gia hạn từ gói nào (Mục 4.3)
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE orders (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id),
  subscription_id INT REFERENCES subscriptions(id) NULL,
  order_type TEXT NOT NULL DEFAULT 'retail' CHECK (order_type IN ('retail','subscription')),
  sales_channel TEXT NOT NULL DEFAULT 'website' CHECK (sales_channel IN ('website','grabfood','shopeefood')),  -- Mục 2.3
  total_price NUMERIC(12,0) NOT NULL,
  discount_amount NUMERIC(12,0) DEFAULT 0,
  shipping_fee NUMERIC(12,0) DEFAULT 0,      -- phí giao đơn lẻ (Mục 7.1)
  platform_fee NUMERIC(12,0) DEFAULT 0,      -- chiết khấu nền tảng 15–20% (Mục 7.2)
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','paid','cancelled')),
  fulfillment_status TEXT DEFAULT 'confirmed' CHECK (fulfillment_status IN
    ('confirmed','preparing','cooking','packed','delivering','delivered')),            -- Mục 5.2
  payment_method TEXT CHECK (payment_method IN ('momo','vnpay','bank_transfer','cod')),
  delivery_address TEXT,
  delivery_time_slot TEXT,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE order_items (
  id SERIAL PRIMARY KEY,
  order_id INT REFERENCES orders(id) ON DELETE CASCADE,
  meal_id INT REFERENCES meals(id),
  quantity INT NOT NULL CHECK (quantity > 0),
  unit_price NUMERIC(12,0) NOT NULL,
  unit_cogs NUMERIC(12,0) NOT NULL
);

CREATE TABLE reviews (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id),
  meal_id INT REFERENCES meals(id),
  rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE feedbacks (
  id SERIAL PRIMARY KEY,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL,
  phone TEXT,
  subject TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT DEFAULT 'new' CHECK (status IN ('new','replied')),
  created_at TIMESTAMP DEFAULT NOW()
);
```
> ⚠️ So với bản trước, schema có thêm các cột theo Chương 2 (đánh dấu `-- Mục ...`). Nếu `seed.sql` được tạo trước khi chỉnh, chờ Business sinh lại (mục 5.1) rồi mới nạp.

- [ ] Nạp mock data bằng `seed.sql` (mục 2.8). Lưu ý: file này `DROP` rồi tạo lại 7 bảng, **chỉ chạy trên DB dev/test**.
- [ ] Báo cho Team Data biết schema đã xong (comment trong Issue).
- **Chặn:** chưa viết API trong GĐ1.

#### 🟩 Giai đoạn 2 – Xây API (trả dữ liệu giả trước)
- [ ] `backend/main.py`:
```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from backend.routers import meals, orders, subscriptions, reviews, feedbacks, payments, admin, auth

app = FastAPI(title="FITMEAL E-Commerce & AI Admin API")
app.mount("/static", StaticFiles(directory="web_frontend/static"), name="static")

app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(meals.router, prefix="/api/meals", tags=["Meals"])
app.include_router(orders.router, prefix="/api/orders", tags=["Orders"])
app.include_router(subscriptions.router, prefix="/api/subscriptions", tags=["Subscriptions"])
app.include_router(reviews.router, prefix="/api/reviews", tags=["Reviews"])
app.include_router(feedbacks.router, prefix="/api/feedbacks", tags=["Feedbacks"])
app.include_router(payments.router, prefix="/api/payments", tags=["Payments"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin & MCP"])

# Trả các trang HTML để mở Website bằng trình duyệt (máy tính lẫn điện thoại)
from fastapi import Request
from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory="web_frontend/templates")

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request, "index.html")

@app.get("/health")
def health():
    return {"ok": True}   # dùng cho kiểm tra khi deploy (Phần 8)
```
> Làm tương tự cho các trang còn lại (`/meals/{id}`, `/cart`, `/login`, `/policy`, `/contact`, `/admin`). Backend và Website chạy chung **một địa chỉ**, nên khi deploy chỉ cần một link.
- [ ] `GET /api/meals`: Ban đầu trả danh sách cứng từ `mock_data/meals.json` để Team Web Frontend có thể ghép giao diện ngay.
- [ ] `POST /api/orders`: Ban đầu trả `{order_id: 1, total_price: 65000, status: "pending", qr_url: "https://.../fake_qr.png"}`.
- [ ] **Chạy thử:** `uvicorn backend.main:app --reload` → mở `http://localhost:8000/docs` (giao diện Swagger tự động) để test và **gửi link cho Team Web Frontend**.
- [ ] Mở Pull Request → Team khác review → merge vào `dev`.

#### 🟨 Giai đoạn 3 – Nối PostgreSQL thật & Tích hợp Admin AI MCP
- [ ] Đổi `GET /api/meals` đọc từ bảng `meals` (hỗ trợ lọc `diet_type`, `meal_type`, tìm kiếm từ khóa `q`, sắp xếp `sort_by`).
- [ ] `POST /api/orders` và `POST /api/subscriptions` làm đúng thứ tự logic:
  1. Kiểm tra xác thực người dùng (`user_id`).
  2. Kiểm tra từng `meal_id` có tồn tại và đủ `stock`.
  3. Tính `total_price` **ở server** dựa trên `new_price` (Suất lẻ 65k; Gói Chay 150k/ngày; Gói Mặn 165k/ngày; Gói Gym 195k/ngày – không tin số tiền client gửi). Đơn lẻ cộng `shipping_fee` (`RETAIL_SHIPPING_FEE`), trừ `discount_amount` nếu mã hợp lệ. Đơn từ GrabFood/ShopeeFood ghi thêm `platform_fee` = tiền hàng × `PLATFORM_FEE_RATE`.
  4. Tạo `orders` (status `pending`) + các dòng `order_items`, trong **cùng 1 transaction**.
  5. Gọi `qr_service` tạo mã QR thanh toán → trả `qr_url`.
- [ ] Hoàn thiện API `POST /api/reviews` (đánh giá 1–5 sao & bình luận) và `POST /api/feedbacks` (liên hệ/góp ý).
- [ ] Thêm `PATCH /api/subscriptions/{id}/menu` (đổi món cùng `diet_type`), `PATCH /api/admin/orders/{id}/status` (chỉ cho chuyển trạng thái theo đúng thứ tự 6 bước của Mục 5.2) và `GET /api/admin/customers`. Khi khách gia hạn, tạo gói mới có `renewed_from_id` trỏ về gói cũ và cộng `loyalty_points`.
- [ ] `POST /api/admin/ai-analyze`: Kiểm tra user có `role == 'admin'`, sau đó gọi hàm `ask_claude_and_report(prompt, send_email, admin_email)` của Team Data & AI để phân tích dữ liệu trên Trang Quản Trị và gửi Email báo cáo.
- [ ] Xử lý lỗi: trả mã lỗi rõ (400 sai dữ liệu, 401/403 chưa đăng nhập hoặc không phải Admin, 404 không thấy món/đơn, 409 hết hàng).

#### 🟥 Giai đoạn 4
- [ ] Sửa lỗi QA báo; viết hướng dẫn chạy backend trong `README.md`.
- [ ] **Deploy miễn phí** theo Phần 8: tạo link Cloudflare Tunnel cho buổi demo, và (nếu cần link cố định) deploy Website lên Render + database lên Neon; gửi link cho cả nhóm test trên điện thoại.
- [ ] Không thêm tính năng mới (Code Freeze).

---

### 5.3. TEAM WEB FRONTEND (2 Web UI Dev)

> **Chia việc gợi ý:**  
> - **Dev 1 (Giao diện Khách hàng & Nội dung):** Trang chủ, Lọc/Tìm kiếm/Sắp xếp, Ảnh sản phẩm, Khuyến mãi (Giá cũ/Giá mới), Chi tiết suất ăn + Đánh giá/Bình luận, Trang Chính sách (Đổi trả/Bảo hành/Vận chuyển), Trang Liên hệ/Feedback + Google Maps, Responsive.  
> - **Dev 2 (Tài khoản, Giỏ hàng, Thanh toán & Trang Quản Trị AI):** Đăng nhập/Đăng xuất, Giỏ hàng, Thanh toán QR/COD, Trang đăng ký Gói Subscription và **Trang Quản Trị (`/admin`)** tích hợp Trợ lý AI MCP & Xuất báo cáo gửi Email.

#### 🟦 Giai đoạn 1 – CHƯA code logic
- [ ] Cài môi trường (Phần 2), đọc kỹ `docs/api_contract.md` và phần sơ đồ luồng 0.2. Thấy chỗ nào chưa rõ → hỏi BA/QA.
- [ ] Dựng khung giao diện `base.html` với TailwindCSS hoặc Bootstrap 5 đảm bảo co giãn mượt mà trên Mobile, Tablet, Desktop (**Responsive**). Bắt buộc có dòng `<meta name="viewport" content="width=device-width, initial-scale=1">` trong `<head>`, thiếu dòng này thì điện thoại sẽ hiển thị như bản thu nhỏ của máy tính.
- [ ] Footer có link Facebook/TikTok của FITMEAL (kênh phân phối Mục 2.3).
- [ ] Mọi lệnh gọi API trong JavaScript dùng **đường dẫn tương đối** (`fetch("/api/meals")`), **không** ghi cứng `http://localhost:8000`. Nhờ vậy Website chạy được ở mọi địa chỉ: máy mình, link Tunnel hay link Render.

#### 🟩 Giai đoạn 2 – Code giao diện với dữ liệu giả
- [ ] **Trang chủ & Thực đơn (`index.html`)**:
  - **1. Lọc & Tìm kiếm**: Ô nhập từ khóa tìm món ăn + các nút lọc chế độ (`Tất cả`, `🌱 Chay - 150k/ngày`, `🍱 Mặn - 165k/ngày`, `💪 Gym - 195k/ngày`, `🥗 Suất ăn lẻ - 65k`).
  - **2. Sắp xếp**: Dropdown chọn tiêu chí (`Giá thấp đến cao`, `Giá cao đến thấp`, `Hàm lượng Protein cao nhất`, `Đánh giá sao cao nhất`).
  - **5. Ảnh sản phẩm & 8. Khuyến mại, giá mới, giá cũ**: Hiển thị ảnh suất ăn rõ nét, thông số `Calories | Protein | Carb | Fat`, giá cũ gạch ngang (`<s>79.000đ</s>`) và giá khuyến mãi (`65.000đ`).
- [ ] **11. Đánh giá sản phẩm, bình luận (`meal_detail.html`)**: Hiển thị điểm sao trung bình (`⭐ 4.8/5`), danh sách bình luận của khách hàng và form chọn sao (1–5) + viết nhận xét.
- [ ] **9. Chính sách đổi trả, bảo hành, vận chuyển (`policy.html`)**: Hiển thị nội dung cam kết VSATTP, hộp bã mía thân thiện môi trường, hoàn tiền/đổi suất mới trong 2h và lịch giao hàng từ Bếp trung tâm.
- [ ] **7. Liên hệ, feedback & 10. Google Maps (`contact.html`)**: Form gửi phản hồi/yêu cầu tư vấn chế độ ăn + nhúng bản đồ `<iframe>` **Google Maps** chỉ vị trí Bếp trung tâm FITMEAL tại TP.HCM.

#### 🟨 Giai đoạn 3 – Gọi API thật & Hoàn thiện Trang Quản Trị (`/admin`)
- [ ] **3. Đăng nhập, đăng xuất (`login.html`) & 4. Giỏ hàng, thanh toán (`cart.html`, `subscription.html`)**: Xử lý lưu giỏ hàng, chọn gói 7/14/30 ngày, **chọn khung giờ giao** (sáng/trưa/tối), nhập mã giảm giá, hiển thị phí giao hàng, mã QR MoMo/VNPay, thông tin chuyển khoản hoặc chọn COD khi chốt đơn. Trang gói ăn có nút **Đổi món** trong phạm vi gói (Mục 4.3).
- [ ] **12. Trang quản trị (`admin.html`)**:
  1. **Kiểm tra quyền**: Chỉ tài khoản có `role = 'admin'` mới truy cập được; tài khoản thường tự động chuyển hướng về trang chủ.
  2. **Bảng quản trị**: Quản lý danh sách món ăn (thêm/sửa/xóa, chỉnh giá khuyến mãi); cập nhật trạng thái xử lý đơn theo quy trình Mục 5.2 (Xác nhận → Chuẩn bị NVL → Chế biến → Đóng gói → Đang giao → Đã giao); quản lý gói Subscription và thông tin khách hàng; xem danh sách Feedback khách gửi.
  3. **Bảng điều khiển "Trợ lý AI Phân Tích Kinh Doanh & Xuất Báo Cáo Email (MCP)"**:
     - Các nút gợi ý câu hỏi nhanh: `📊 Phân tích lộ trình hòa vốn 10 tháng`, `📈 So sánh thực tế với kế hoạch Bảng 7.3`, `🥗 Kiểm tra tỷ trọng 60% Subscription / 40% Retail`, `🔁 Tỷ lệ gia hạn gói & CLV`, `🍳 Dự báo nguyên liệu Bếp trung tâm ngày mai`.
     - Ô nhập yêu cầu phân tích + Checkbox `☑️ Tự động xuất file báo cáo (.CSV/.HTML) và gửi tới Email Admin` + ô nhập địa chỉ Email nhận.
     - Trong lúc chờ AI phân tích và gửi mail, hiển thị trạng thái `"⏳ AI đang truy vấn DuckDB qua MCP và gửi báo cáo tới Email..."`.

#### 🟥 Giai đoạn 4
- [ ] Sửa lỗi UX/UI QA báo; kiểm tra lại toàn bộ 12 chức năng trên cả màn hình máy tính và **điện thoại thật** (mở link deploy ở Phần 8, không chỉ dùng DevTools).
- [ ] Chụp ảnh màn hình từng chức năng gửi cho Team Business đưa vào file báo cáo Word.

---

### 5.4. TEAM DATA & AI (2 Data/MCP Dev)

> **Chia việc gợi ý:**  
> - **Data 1** = `dlt` + `DuckDB` + `dbt` + `Dagster` (pipeline dữ liệu & mô hình tài chính 10 tháng).  
> - **Data 2** = `FITMEAL MCP Server` (truy vấn DuckDB + xuất file CSV/HTML + gửi Email SMTP) + kết nối `Claude API` cho Trang Quản Trị.

#### 🟦 Giai đoạn 1 – CHƯA code
- [ ] Cài môi trường; cấu hình thử tài khoản Gmail (`SMTP_USER`, `SMTP_APP_PASSWORD`) trong `.env` (xem mục 2.5).
- [ ] Đọc schema 7 bảng, thống nhất với BA/QA các chỉ số kinh doanh cần phân tích theo đúng `BÀI TẬP CHƯƠNG 2.docx` (Vốn 100 triệu, COGS 40–45%, Fixed Cost 43–55 triệu/tháng theo từng tháng của Bảng 7.3, tỷ trọng 60% Subscription / 40% Retail, hòa vốn hoạt động Tháng 3, hoàn vốn Tháng 10, phí chiết khấu nền tảng 15–20% tách riêng, tỷ lệ gia hạn và CLV).

#### 🟩 Giai đoạn 2 – Pipeline với dữ liệu giả
- [ ] Nạp dữ liệu mock vào PostgreSQL bằng `mock_data/seed.sql` (Backend đã nạp ở GĐ1) rồi bắt đầu viết pipeline.
- [ ] **`dlt_pipeline.py`** – kéo 7 bảng từ Postgres sang DuckDB:
```python
import dlt
from dlt.sources.sql_database import sql_database

source = sql_database(
    credentials=dlt.secrets["sources.sql_database.credentials"],
    table_names=[
        "users", "meals", "subscriptions",
        "orders", "order_items", "reviews", "feedbacks"
    ],
)
pipeline = dlt.pipeline(
    pipeline_name="fitmeal",
    destination=dlt.destinations.duckdb("./data/fitmeal_warehouse.duckdb"),
    dataset_name="raw",
)
print(pipeline.run(source, write_disposition="replace"))
```
- [ ] Chạy thử và mở DuckDB kiểm tra:
```python
import duckdb
con = duckdb.connect("data/fitmeal_warehouse.duckdb")
print(con.sql("SELECT COUNT(*) FROM raw.orders").fetchall())
```

#### 🟨 Giai đoạn 3 – Làm sạch bằng `dbt`, lập lịch `Dagster` & Xây dựng `FITMEAL MCP Server`
- [ ] **dbt** (`data_platform/dbt_project/`): tạo các bảng chuẩn (semantic layer) để AI dễ hiểu:
  - `stg_orders`, `stg_order_items`, `stg_meals`, `stg_subscriptions` (đổi tên cột, ép kiểu, **chỉ giữ đơn `status = 'paid'`** khi tính doanh thu).
  - `fct_monthly_financials`: Tổng hợp theo từng tháng (Tháng 1 → Tháng 10): `total_revenue`, `subscription_revenue`, `retail_revenue`, `variable_cost_cogs`, `fixed_cost` (lấy từ seed `plan_monthly_targets.csv`: 43, 43, 43, 43, 45, 48, 51, 52, 53, 55 triệu), `shipping_fee`, `platform_fee`, `net_profit`, và `cumulative_cash_flow` (xuất phát từ `-100.000.000 VNĐ`).
  - `fct_product_performance`: Doanh thu, số lượng bán, biên lợi nhuận gộp và điểm đánh giá trung bình (`avg_rating`) của từng món/gói ăn.
  - `fct_subscription_metrics`: Số gói active theo `plan_type`, tỷ lệ gia hạn (gói có `renewed_from_id`), doanh thu trung bình mỗi khách và CLV ước tính (Mục 4.3).
  - `fct_plan_vs_actual`: Ghép `fct_monthly_financials` với seed `plan_monthly_targets` (Bảng 7.3), tính chênh lệch doanh thu, chi phí, lợi nhuận, dòng tiền theo tháng.
  - Viết **mô tả cột** (`description`) trong file `schema.yml` — đây chính là thứ giúp Claude hiểu bảng nào là gì.
  - Chép `mock_data/plan_monthly_targets.csv` vào `dbt_project/seeds/`.
  - Chạy: `dbt seed` → `dbt run` → `dbt test`.
- [ ] **Dagster** (`dagster_app/`): định nghĩa asset `dlt` → `dbt`, thêm schedule chạy tự động (ví dụ mỗi giờ hoặc mỗi tối) và có thể kích hoạt gửi báo cáo định kỳ. Chạy giao diện: `dagster dev`.
- [ ] **MCP Server** (`data_platform/mcp_server/server.py`) – cung cấp công cụ phân tích kinh doanh và xuất báo cáo gửi Email cho Admin:

```python
from mcp.server.fastmcp import FastMCP
import duckdb
import os
import json
import smtplib
from email.message import EmailMessage
from datetime import datetime

mcp = FastMCP("fitmeal-admin-analytics")
DB_PATH = os.getenv("DUCKDB_PATH", "./data/fitmeal_warehouse.duckdb")
EXPORT_DIR = os.getenv("REPORT_EXPORT_DIR", "./reports_exported")
os.makedirs(EXPORT_DIR, exist_ok=True)

def get_conn():
    return duckdb.connect(DB_PATH, read_only=True)

@mcp.tool()
def describe_tables() -> str:
    """Liệt kê các bảng và cột trong kho dữ liệu DuckDB của FITMEAL."""
    with get_conn() as con:
        rows = con.sql("""
            SELECT table_schema, table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema IN ('raw', 'main')
            ORDER BY table_schema, table_name
        """).fetchall()
    return str(rows)

@mcp.tool()
def run_sql(query: str) -> str:
    """Chạy câu SELECT trên DuckDB (chỉ đọc) để phân tích kết quả kinh doanh FITMEAL."""
    q = query.strip().lower()
    forbidden = ["insert ", "update ", "delete ", "drop ", "alter ", "create ", "truncate "]
    if not (q.startswith("select") or q.startswith("with")) or any(w in q for w in forbidden):
        return "Chỉ cho phép câu lệnh SELECT."
    with get_conn() as con:
        df = con.sql(query).df()
        return df.to_json(orient="records", force_ascii=False, date_format="iso")

@mcp.tool()
def get_fitmeal_financial_overview() -> str:
    """
    Lấy báo cáo tổng hợp tiến độ tài chính 10 tháng của FITMEAL:
    - Tỷ trọng doanh thu Subscription (mục tiêu 60%) vs Bán lẻ Retail (mục tiêu 40%)
    - Doanh thu theo 3 chế độ ăn: Chay (150k/ngày), Mặn (165k/ngày), Gym (195k/ngày)
    - Tiến độ thu hồi vốn đầu tư ban đầu 100 triệu VNĐ.
    """
    with get_conn() as con:
        # Doanh thu = quantity × unit_price (không gồm phí giao hàng), khớp quy ước Bảng 7.3
        mix = con.sql("""
            WITH line AS (
                SELECT o.id, o.order_type, oi.quantity * oi.unit_price AS revenue
                FROM raw.orders o
                JOIN raw.order_items oi ON oi.order_id = o.id
                WHERE o.status = 'paid'
            )
            SELECT
                COUNT(DISTINCT id) AS paid_orders,
                SUM(revenue) AS total_revenue,
                SUM(CASE WHEN order_type='subscription' THEN revenue ELSE 0 END) AS sub_revenue,
                SUM(CASE WHEN order_type='retail' THEN revenue ELSE 0 END) AS retail_revenue,
                ROUND(100.0 * SUM(CASE WHEN order_type='subscription' THEN revenue ELSE 0 END) / NULLIF(SUM(revenue), 0), 2) AS sub_pct,
                ROUND(100.0 * SUM(CASE WHEN order_type='retail' THEN revenue ELSE 0 END) / NULLIF(SUM(revenue), 0), 2) AS retail_pct
            FROM line
        """).df().to_dict(orient="records")[0]

        platform = con.sql("""
            SELECT sales_channel, COUNT(*) AS orders, SUM(platform_fee) AS platform_fee
            FROM raw.orders WHERE status = 'paid'
            GROUP BY sales_channel
        """).df().to_dict(orient="records")

        by_diet = con.sql("""
            SELECT m.diet_type, SUM(oi.quantity) AS total_portions, SUM(oi.quantity * oi.unit_price) AS revenue
            FROM raw.order_items oi
            JOIN raw.orders o ON oi.order_id = o.id
            JOIN raw.meals m ON oi.meal_id = m.id
            WHERE o.status = 'paid'
            GROUP BY m.diet_type
        """).df().to_dict(orient="records")

    return json.dumps({
        "revenue_mix": mix,
        "revenue_by_diet": by_diet,
        "platform_fee_by_channel": platform,   # khoản ngoài Bảng 7.3, báo cáo riêng
        "business_targets": {
            "initial_investment_vnd": 100_000_000,
            "operating_breakeven_month": 3,
            "payback_month": 10,
            "month_10_target_revenue_vnd": 130_000_000,
            "target_subscription_pct": 60.0,
            "target_retail_pct": 40.0
        }
    }, ensure_ascii=False, indent=2)

@mcp.tool()
def forecast_central_kitchen_prep() -> str:
    """
    Dự báo số suất ăn Bếp trung tâm cần chuẩn bị cho các gói Subscription đang active
    và cảnh báo các món ăn đã hết hoặc sắp hết nguyên liệu (stock < 10).
    """
    with get_conn() as con:
        active_subs = con.sql("""
            SELECT plan_type, COUNT(*) AS active_contracts, COUNT(*) * 3 AS daily_meals_to_cook
            FROM raw.subscriptions
            WHERE status = 'active'
            GROUP BY plan_type
        """).df().to_dict(orient="records")

        low_stock = con.sql("""
            SELECT id, name, diet_type, stock, new_price
            FROM raw.meals
            WHERE stock < 10
            ORDER BY stock ASC
        """).df().to_dict(orient="records")

    return json.dumps({
        "active_subscription_demand": active_subs,
        "low_stock_warnings": low_stock
    }, ensure_ascii=False, indent=2)

@mcp.tool()
def compare_plan_vs_actual() -> str:
    """
    So sánh số liệu thực tế từng tháng với kế hoạch Bảng 7.3 (BÀI TẬP CHƯƠNG 2):
    doanh thu, chi phí biến đổi, chi phí cố định, lợi nhuận ròng, dòng tiền lũy kế và chênh lệch.
    """
    with get_conn() as con:
        df = con.sql("SELECT * FROM main.fct_plan_vs_actual ORDER BY month").df()
    return df.to_json(orient="records", force_ascii=False)

@mcp.tool()
def export_and_email_report(
    report_title: str,
    summary_markdown: str,
    sql_for_attachment: str,
    recipient_email: str = ""
) -> str:
    """
    Xuất kết quả truy vấn SQL ra file báo cáo (.csv và .html) lưu trên server,
    sau đó tự động gửi Email báo cáo kết quả kinh doanh kèm file đính kèm tới Admin của Website.
    """
    target_email = recipient_email.strip() or os.getenv("ADMIN_EMAIL_RECIPIENT", "")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(EXPORT_DIR, f"fitmeal_report_{timestamp}.csv")

    with get_conn() as con:
        df = con.sql(sql_for_attachment).df()
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        html_table = df.to_html(index=False, border=1)

    msg = EmailMessage()
    msg["Subject"] = f"[FITMEAL ADMIN REPORT] {report_title} ({datetime.now().strftime('%d/%m/%Y')})"
    msg["From"] = os.getenv("SMTP_USER", "noreply@fitmeal.vn")
    msg["To"] = target_email

    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #1f2937;">
        <h2 style="color: #16a34a;">🥗 BÁO CÁO PHÂN TÍCH KINH DOANH FITMEAL</h2>
        <p><strong>Tiêu đề báo cáo:</strong> {report_title}</p>
        <p><strong>Thời gian trích xuất:</strong> {datetime.now().strftime('%H:%M:%S %d/%m/%Y')}</p>
        <hr/>
        <h3>1. Nhận xét & Đề xuất từ AI Data Assistant (MCP):</h3>
        <div style="background: #f3f4f6; padding: 15px; border-radius: 8px; white-space: pre-line;">
          {summary_markdown}
        </div>
        <h3>2. Bảng số liệu chi tiết trích xuất từ DuckDB Warehouse:</h3>
        {html_table}
        <hr/>
        <p style="font-size: 12px; color: #6b7280;">
          Email này được tạo và gửi tự động bởi Hệ thống Quản trị FITMEAL MCP Server. File CSV chi tiết được đính kèm bên dưới.
        </p>
      </body>
    </html>
    """
    msg.set_content(summary_markdown)
    msg.add_alternative(html_content, subtype="html")

    with open(csv_path, "rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="text",
            subtype="csv",
            filename=os.path.basename(csv_path)
        )

    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_APP_PASSWORD")
    if smtp_user and smtp_pass and target_email:
        with smtplib.SMTP(os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", 587))) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return f"ĐÃ XUẤT FILE ({csv_path}) VÀ GỬI EMAIL THÀNH CÔNG TỚI: {target_email}"
    else:
        return f"ĐÃ XUẤT FILE BÁO CÁO TẠI: {csv_path} (Chưa gửi SMTP do chưa điền SMTP_APP_PASSWORD trong .env)."

if __name__ == "__main__":
    mcp.run()
```
  > 🔒 **Bắt buộc:** mở DuckDB ở chế độ `read_only=True` và chỉ cho `SELECT`, để AI không thể xóa/sửa dữ liệu.
- [ ] **`ask_claude_and_report(prompt, send_email, admin_email)`** (`data_platform/mcp_server/ai_client.py`): dùng `anthropic` SDK kết nối MCP Server để gọi các công cụ phân tích; nếu `send_email=True` thì yêu cầu Claude gọi thêm tool `export_and_email_report` để xuất file CSV và gửi mail cho Admin. Dặn trong system prompt: *"Chỉ trả lời dựa trên số liệu truy vấn được từ DuckDB; nếu không có dữ liệu, nói rõ là không có."*
- [ ] Đưa hàm `ask_claude_and_report` cho Team Backend gắn vào `/api/admin/ai-analyze`. Claude API **tốn tiền**, nên Backend có thêm chế độ `AI_MODE=tools` gọi thẳng các hàm MCP với chi phí $0 (Phần 8.7); hai chế độ phải cho cùng số liệu.
- [ ] **Kiểm chứng**: với mỗi câu hỏi mẫu, tự chạy SQL bằng tay để so sánh với câu trả lời và bảng CSV trong Email của AI.

#### 🟥 Giai đoạn 4
- [ ] Chạy thử toàn bộ chuỗi trước khi demo (Khách đặt đơn mới trên Web → pipeline chạy → Admin bấm phân tích trên Trang Quản Trị → Mở Gmail của Admin xem báo cáo vừa gửi tới).
- [ ] Chuẩn bị 5 câu lệnh phân tích mẫu đẹp nhất để demo trực tiếp.
- [ ] Viết hướng dẫn chạy phần Data & MCP trong `README.md`.

---

## PHẦN 6: QUY TẮC CHUNG, CHECKLIST VÀ LỖI THƯỜNG GẶP

### 6.1. Quy tắc nhóm
1. ❌ Không code trực tiếp trên `main` và `dev`.
2. ✅ Mỗi việc = 1 nhánh = 1 Pull Request nhỏ (nhỏ để dễ review).
3. ✅ Pull Request phải được **1 người khác** xem trước khi merge.
4. ✅ Kéo `dev` mới nhất **trước mỗi lần bắt đầu code**.
5. ❌ Không commit `.env`, mật khẩu ứng dụng Gmail, file `venv/`, file `.duckdb`.
6. ✅ Kẹt quá **30 phút** thì hỏi nhóm — đừng im lặng.
7. ✅ Đổi API/schema → **báo ngay** vào kênh chung và cập nhật `docs/api_contract.md`.

### 6.2. Điều kiện chuyển giai đoạn

| Chuyển | Điều kiện |
|---|---|
| GĐ1 → GĐ2 | API Contract xong, 7 bảng PostgreSQL đã tạo, mọi người cài xong môi trường |
| GĐ2 → GĐ3 | API mock chạy được; Website hiển thị thực đơn, lọc, tìm kiếm, sắp xếp bằng dữ liệu giả; `dlt` kéo được dữ liệu giả sang DuckDB |
| GĐ3 → GĐ4 | Toàn bộ 12 chức năng Website hoạt động thật với PostgreSQL; Trang Quản Trị dùng MCP phân tích đúng số liệu (khớp Bảng 7.3) và gửi được Email báo cáo kèm file CSV tới Admin |
| Kết thúc | Code Freeze, có link deploy mở được trên điện thoại (Phần 8), đóng gói file `TMDT_NHOM_<SỐ NHÓM>.zip` hoàn chỉnh, `dev` đã merge vào `main` |

### 6.3. Checklist Pull Request (người review xem)
- [ ] Code chạy được trên máy mình?
- [ ] Không có API key/mật khẩu trong code?
- [ ] Tên biến/hàm dễ hiểu, theo đúng API Contract?
- [ ] Có xử lý trường hợp lỗi (dữ liệu trống, người dùng nhập sai)?

### 6.4. Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `git push` bị từ chối | Chưa được mời hoặc chưa Accept lời mời | Kiểm tra email, nhờ PM mời lại |
| `ModuleNotFoundError` | Chưa bật `venv` hoặc chưa cài thư viện | Bật `venv`, chạy `pip install -r requirements.txt` |
| Website báo lỗi kết nối API | Backend chưa chạy hoặc sai `API_BASE_URL` | Chạy `uvicorn backend.main:app --reload`, kiểm tra địa chỉ |
| `connection refused` PostgreSQL | Docker chưa chạy | `docker compose up -d` |
| Conflict khi merge | 2 người sửa cùng đoạn code | Xem mục 4.6 |
| Lỗi `SMTPAuthenticationError` khi gửi mail | Dùng mật khẩu Gmail đăng nhập thường thay vì App Password | Bật xác minh 2 bước và lấy 16 ký tự App Password (mục 2.5) |
| AI trả số liệu sai | Bảng dbt thiếu mô tả hoặc đếm cả đơn chưa thanh toán | Bổ sung mô tả cột trong `schema.yml`, lọc `status='paid'` |
| Doanh thu lệch Bảng 7.3 | Cộng cả `shipping_fee` hoặc trừ `platform_fee` vào doanh thu | Doanh thu = `quantity × unit_price`; hai khoản phí báo cáo riêng |
| Điện thoại không mở được Website | Xem Phần 8.9 | — |

### 6.5. Danh sách "Hoàn thành dự án" & Quy cách đóng gói nộp bài (PM tick lần cuối)
- [ ] Website FITMEAL hoạt động trơn tru đầy đủ **12 chức năng trong `TMDT_CASE STUDY.pdf`**:
  1. Lọc, tìm kiếm
  2. Sắp xếp
  3. Đăng nhập, đăng xuất
  4. Giỏ hàng, thanh toán
  5. Ảnh sản phẩm
  6. Responsive (Mobile/Tablet/Desktop)
  7. Liên hệ, feedback
  8. Khuyến mại, giá mới, giá cũ
  9. Chính sách đổi trả, bảo hành, vận chuyển
  10. Google Maps
  11. Đánh giá sản phẩm, bình luận
  12. Trang quản trị (`/admin`)
- [ ] Dữ liệu đơn hàng lẻ (65k) và gói Subscription (Chay 150k, Mặn 165k, Gym 195k) nằm đúng trong PostgreSQL.
- [ ] Đủ các hình thức thanh toán của Mục 5.1 Chương 2 (ví điện tử MoMo/VNPay, chuyển khoản, COD) và luồng xử lý đơn 6 trạng thái của Mục 5.2.
- [ ] Có link deploy, mở được Website trên điện thoại bằng 4G (không cùng Wi-Fi với máy chủ), đã test đủ luồng đặt hàng trên điện thoại (Phần 8).
- [ ] Pipeline `dlt → DuckDB → dbt` chạy tự động bằng `Dagster`.
- [ ] Trên Trang Quản Trị (`/admin`), Admin đặt câu hỏi phân tích kinh doanh → AI gọi **MCP Server** trả lời đúng số liệu, tự động xuất file báo cáo và gửi Email tới Admin; người không phải Admin bị từ chối truy cập.
- [ ] Đã Code Freeze, `main` chứa bản chạy hoàn hảo, có tag `v1.0`.
- [ ] **Đóng gói nộp bài đúng quy định của `TMDT_CASE STUDY.pdf`** (chỉ 1 người đại diện nộp):
  - Tên file nén: **`TMDT_NHOM_<SỐ NHÓM>.zip`** (Ví dụ: `TMDT_NHOM_1.zip` – không gửi riêng lẻ).
  - Bên trong file `.zip` chứa đúng 3 thành phần:
    1. **Source code** (đã dọn sạch `venv/`, `.env` chứa mật khẩu thật), kèm `README.md` ghi link deploy và cách chạy.
    2. **Báo cáo (`Bao_Cao_FITMEAL.docx`)** – bắt buộc có **Bảng danh sách nhóm và mức độ tham gia (%)** theo mẫu:

| TT | Họ tên | Phần trăm tham gia | Ghi chú |
|:---:|---|:---:|---|
| 1 | Thành viên 1 (PM) | 100% | Quản lý dự án, kế hoạch kinh doanh & tài chính FITMEAL |
| 2 | Thành viên 2 (BA/QA) | 100% | API Contract, kịch bản kiểm thử 12 chức năng & nghiệm thu AI |
| 3 | Thành viên 3 (Web FE 1) | 100% | Giao diện Trang chủ, Lọc/Tìm kiếm/Sắp xếp, Chi tiết, Đánh giá, Maps |
| 4 | Thành viên 4 (Web FE 2) | 100% | Đăng nhập/Đăng xuất, Giỏ hàng, Thanh toán, Trang Quản Trị AI |
| 5 | Thành viên 5 (Backend 1) | 100% | Schema PostgreSQL 7 bảng, API Thực đơn, Gói ăn, Đánh giá, Feedback |
| 6 | Thành viên 6 (Backend 2) | 100% | API Auth JWT, Đơn hàng, QR Thanh toán & Admin API |
| 7 | Thành viên 7 (Data 1) | 100% | Pipeline `dlt -> DuckDB`, mô hình `dbt` & lập lịch `Dagster` |
| 8 | Thành viên 8 (Data 2 - MCP) | 100% | Xây dựng `FITMEAL MCP Server`, tích hợp Claude & Auto Email SMTP |

    3. **Trình chiếu (`Slide_FITMEAL.pptx`)**.

---

## PHẦN 7: MOCK DATA & BẢN ĐỒ RUBRIC ĐỂ HƯỚNG TỚI ĐIỂM A

> Không ai đảm bảo được điểm A, vì điểm do giảng viên chấm. Phần này giúp nhóm **có đủ dữ liệu để demo thuyết phục** và **đối chiếu từng tiêu chí trong đề cương**.

### 7.1. Bộ mock data FITMEAL gồm những gì?

| File | Nội dung (khớp với `BÀI TẬP CHƯƠNG 2.docx`) | Số lượng |
|---|---|---|
| `meals.json` / `meals.csv` | **36 suất ăn lẻ** (giá cũ `75.000đ–85.000đ`, giá mới trung bình `65.000đ/suất`) + **9 gói Subscription** (Gói Chay `140.000đ/ngày`, Gói Mặn `155.000đ/ngày`, Gói Gym `185.000đ/ngày` theo kỳ hạn 7, 14, 30 ngày) | 45 |
| `users.csv` | Khách hàng tại TP.HCM thuộc 3 phân khúc: Nhân viên văn phòng (22–40 tuổi), Người tập Gym/thể thao, Sinh viên + tài khoản Admin | 300 |
| `subscriptions.csv` | Hợp đồng đăng ký gói ăn định kỳ trong 10 tháng | 313 |
| `orders.csv` | Đơn hàng trong 10 tháng (mô phỏng đúng lộ trình doanh thu từ **50 triệu ở Tháng 1 → 75 triệu ở Tháng 3 → 130 triệu ở Tháng 10**), có `status` và `payment_method` | 2.093 |
| `order_items.csv` | Dòng sản phẩm trong đơn kèm `unit_price` và `unit_cogs` (giá vốn 40–45%) | 3.842 |
| `reviews.csv` & `feedbacks.csv` | Đánh giá sao (1–5 sao), bình luận món ăn và phản hồi từ trang Liên hệ | 650 (520 + 130) |
| `seed.sql` | Tạo 7 bảng + nạp toàn bộ dữ liệu vào PostgreSQL | — |
| `expected_kpis.json` | Số liệu đáp án (doanh thu 10 tháng, tỷ trọng 60/40, lợi nhuận ròng, dòng tiền lũy kế) để đối chiếu AI MCP | — |
| `generate_mock_data.py` | Script sinh dữ liệu cố định theo seed, chạy lại được | — |
| `plan_monthly_targets.csv` | Bảng 7.3 Chương 2 (kế hoạch 10 tháng), dùng làm dbt seed | 11 dòng (Tháng 0–10) |

> Số lượng bản ghi trên là của bộ mock hiện tại. Sau khi thêm các cột mới theo Chương 2 và sinh lại, cập nhật lại bảng này theo kết quả thật của `generate_mock_data.py`.

### 7.2. Những "câu chuyện" được cài sẵn trong dữ liệu (để demo có insight thật)

| Hiện tượng | Dùng để chứng minh |
|---|---|
| **Lộ trình tài chính 10 tháng khớp hoàn toàn Bảng 7.3 Chương 2:** Tháng 1 lỗ 15tr, Tháng 2 lỗ 5tr (dòng tiền lũy kế chạm đáy `-120tr`); **Tháng 3 bắt đầu có lãi ròng `+2tr`** (doanh thu 75tr); **Tháng 10 đạt doanh thu `130tr`, lãi ròng `+23tr`**, dòng tiền lũy kế = `0` (thu hồi đủ 100tr vốn đầu tư) | Hiệu quả tài chính & khả năng hoàn vốn (Mục 7.3 & 7.4 Chương 2) |
| **Cơ cấu doanh thu đạt chuẩn 60% Subscription / 40% Retail** từ nửa sau chu kỳ 10 tháng | Sức mạnh của mô hình đăng ký định kỳ giúp ổn định dòng tiền (Mục 2.2 & 7.1 Chương 2) |
| **Gói Gym (195k/ngày)** mang lại doanh thu cao nhất; **Gói Chay (150k/ngày)** có tỷ suất lợi nhuận gộp tốt nhất nhờ nguyên liệu nấm, đậu, rau củ theo mùa *(Chương 2 chỉ nêu Gói Chay tối ưu chi phí nguyên liệu; thứ hạng doanh thu là giả định của bộ mock)* | Chiến lược sản phẩm & định giá (Mục 4.1 & 7.1 Chương 2) |
| **Tỷ lệ hao hụt nguyên liệu giảm về mức 3,2%** (trong khoảng 3–5% của Mục 7.2) nhờ khách đặt trước gói tuần/tháng; có 1 món hết hàng (`stock = 0`) và 3 món sắp hết (`stock < 10`) | Quản lý Bếp trung tâm, kiểm soát COGS 40–45% và test luồng "hết hàng" (Mục 5.2 & 7.2 Chương 2) |
| Khuyến mãi giảm giá gói dài hạn và ưu đãi khách mới giúp lượng khách tăng đều qua 10 tháng | Hiệu quả chiến dịch Digital Marketing với ngân sách 10 triệu/tháng (Mục 4.2 Chương 2) |
| Một phần đơn bán lẻ đến từ GrabFood/ShopeeFood và chịu `platform_fee` *(cần bổ sung khi sinh lại mock)* | Ảnh hưởng của phí chiết khấu nền tảng 15–20% tới lợi nhuận bán lẻ (Mục 7.2 Chương 2) |
| Một phần khách gia hạn gói (`renewed_from_id`) và tích `loyalty_points` *(cần bổ sung khi sinh lại mock)* | Chiến lược giữ chân khách hàng và CLV (Mục 4.3 Chương 2) |

### 7.3. Câu hỏi mẫu cho Admin trên Trang Quản Trị (`/admin`) & Kiểm tra Email báo cáo
Mỗi câu BA/QA đối chiếu với `expected_kpis.json` hoặc tự chạy SQL, đồng thời mở Gmail kiểm tra file CSV đính kèm:

1. `Phân tích lộ trình dòng tiền 10 tháng của FITMEAL và xuất báo cáo gửi mail cho Admin.`  
   → Đáp án chuẩn: Tổng lợi nhuận ròng 10 tháng đạt **100.000.000đ** (trung bình **10.000.000đ/tháng**; giai đoạn tháng 6–10 trung bình **19.600.000đ/tháng**), chính thức hòa vốn đầu tư vào Tháng 10 với biên lợi nhuận ròng **17,7%**.
2. `Tỷ trọng doanh thu giữa gói Subscription và bán lẻ Retail hiện tại là bao nhiêu? Đã đạt mục tiêu 60/40 chưa?`  
   → AI gọi `get_fitmeal_financial_overview`, chỉ rõ tỷ trọng đạt chuẩn ~60% từ gói định kỳ và ~40% từ bán lẻ.
3. `So sánh doanh thu và số lượng khách đăng ký giữa 3 gói: Chay (150k/ngày), Mặn (165k/ngày) và Gym (195k/ngày).`  
   → AI truy vấn bảng `subscriptions` & `order_items`, lập bảng so sánh và xuất file CSV gửi qua Email.
4. `Ngày mai Bếp trung tâm cần chuẩn bị bao nhiêu suất ăn cho khách Subscription và có món nào sắp hết nguyên liệu không?`  
   → AI gọi `forecast_central_kitchen_prep`, báo cáo tổng số suất cần nấu (số gói active × 3 bữa), cảnh báo 1 món đã hết (`stock = 0`) và 3 món sắp hết (`0 < stock < 10`).
5. `Liệt kê Top 5 suất ăn được đánh giá sao cao nhất và các món có bình luận dưới 4 sao cần bếp điều chỉnh.`  
   → AI kết hợp bảng `meals` và `reviews` để đưa ra khuyến nghị cải thiện chất lượng món ăn.
6. `So sánh doanh thu, chi phí và lợi nhuận thực tế từng tháng với kế hoạch Bảng 7.3. Tháng nào lệch nhiều nhất?`  
   → AI gọi `compare_plan_vs_actual`; với bộ mock bám kế hoạch, chênh lệch phải gần 0.
7. `Tỷ lệ gia hạn gói Subscription và CLV ước tính của từng gói là bao nhiêu?`  
   → AI truy vấn `fct_subscription_metrics` (Mục 4.3 Chương 2).
8. `Phí chiết khấu nền tảng làm giảm lợi nhuận bán lẻ bao nhiêu? Nếu 20% đơn lẻ chuyển sang GrabFood/ShopeeFood thì sao?`  
   → AI tính trên cột `platform_fee` và nói rõ đây là khoản **ngoài** Bảng 7.3.

> Quy ước doanh thu: **chỉ tính đơn `status='paid'`**, tính bằng `quantity × unit_price` ở bảng `order_items`. Team Data ghi quy ước này vào `schema.yml` của dbt để Claude hiểu. `shipping_fee` và `platform_fee` không tính vào doanh thu, mà báo cáo thành dòng riêng.

### 7.4. Bản đồ rubric trong đề cương → việc cần có
Điểm học phần: chuyên cần 10%, tiểu luận/báo cáo nhóm 40%, thuyết trình bài tập lớn 50%. Nhóm 8 thành viên.

| Rubric | Tiêu chí chính | Nhóm cần có |
|---|---|---|
| **A5.1** Chất lượng bài nộp (40%) | Tối đa 1 lỗi thuật ngữ; lập luận chặt chẽ, logic | Mỗi chương trong báo cáo Word có số liệu và hình chụp thực tế từ Website FITMEAL & báo cáo MCP; một người rà soát thuật ngữ trước khi nộp |
| **A5.1** Hình thức (30%) | Đúng số trang, lề, font, cỡ chữ, quy cách nộp `.zip` | Đọc kỹ yêu cầu định dạng, kiểm tra bảng % tham gia và tên file `TMDT_NHOM_<SỐ NHÓM>.zip` |
| **A5.1** Thuyết trình, vấn đáp (30%) | Giao tiếp mắt, giọng rõ, trả lời trôi chảy, hình ảnh rõ, đúng giờ | Tập thử ít nhất 2 lần có bấm giờ; phân công người trả lời từng mảng (Web UI, Backend, Data & MCP, Kinh doanh/Tài chính) |
| **A5.2** Quy trình nhóm (20%) | Chủ động và công bằng; hoàn thành ≥ 85% công việc | Lịch sử GitHub (commit, PR, Issue) làm bằng chứng phân công và đóng góp; bảng Kanban |
| **A5.2** Phối hợp (20%) | Phối hợp tốt theo quy định nhóm đề xuất | Họp ngắn định kỳ, ghi biên bản vào `docs/` |
| **A5.2** Sản phẩm (60%) | Hoàn thành ≥ 85% | Checklist hoàn thành ở mục 6.5 (đủ 12 chức năng Website + MCP Auto Email Report) |
| **A5.3** Quy trình và phản biện | Mô tả đủ: phân công, quản lý kiểm soát, ra quyết định, thu thập xử lý thông tin, phối hợp, giải quyết xung đột | Phần 4 và 6 của tài liệu này là nền để viết; bổ sung quy tắc ra quyết định và xử lý xung đột (bỏ phiếu đa số, PM quyết nếu hòa) |
| **A5.3** Đánh giá bài nhóm khác | Đánh giá theo tiêu chí, chất lượng cao | Soạn sẵn bảng tiêu chí chấm chéo từ A5.1 và A5.5 |
| **A5.5** Thuyết trình | Nội dung, độ chính xác, tương tác với người nghe, trả lời câu hỏi, phối hợp | Có phần demo trực tiếp Website + bấm xuất báo cáo trên Trang Quản Trị và mở Gmail nhận mail ngay tại lớp; chiếu mã QR để giảng viên/bạn học mở Website trên điện thoại của họ (Phần 8) |

### 7.5. Dự án này chứng minh các chương của môn học thế nào
Gợi ý để báo cáo Word và bài thuyết trình bám sát nội dung môn Thương mại điện tử (Chương 2 → 8):

| Chương | Nội dung môn học | Dự án FITMEAL thể hiện bằng |
|---|---|---|
| **2. Mô hình kinh doanh** | Mô hình B2C/D2C, kế hoạch kinh doanh & tài chính | Bán suất ăn lẻ (65k) & gói định kỳ Chay/Mặn/Gym (150k–195k/ngày), lộ trình hoàn vốn 100 triệu trong 10 tháng; BMC, SWOT, Bảng 7.3 trong báo cáo; Trang Quản Trị so sánh thực tế với kế hoạch |
| **3. Hạ tầng công nghệ** | Website TMĐT, kiến trúc hệ thống, cơ sở dữ liệu | Website Responsive 12 chức năng, FastAPI, PostgreSQL (OLTP), DuckDB + dbt + Dagster (OLAP) và MCP Server |
| **4. An ninh thông tin** | Giải pháp kỹ thuật, quản trị & phân quyền | Xác thực JWT, phân quyền Admin/Customer, bảo mật `.env`, DuckDB mở chế độ `read_only=True` và chỉ cho phép `SELECT`, tính tiền ở server |
| **5. Thanh toán** | Hình thức thanh toán điện tử, rủi ro | Tạo QR động MoMo/VNPay, chuyển khoản ngân hàng & COD; đối soát trạng thái đơn `pending`/`paid`/`cancelled` |
| **6. Tiếp thị** | Digital Marketing, khuyến mãi, giữ chân khách hàng (CLV) | Hiển thị giá cũ/giá mới khuyến mãi, ưu đãi gói dài hạn, đánh giá sao/bình luận và form tư vấn thực đơn cá nhân hóa |
| **7. Logistics & Vận hành** | Quản lý kho bếp trung tâm, hoàn tất đơn hàng | Dự báo suất ăn cần chế biến mỗi ngày qua MCP, cảnh báo nguyên liệu sắp hết, giao hàng theo khung giờ bằng hộp bã mía |
| **8. Phát triển hệ thống** | Khảo sát, thiết kế, tích hợp, kiểm thử | Lộ trình 4 giai đoạn (Phần 0.3), API Contract, Code Freeze, bộ Test Cases kiểm chứng 12 chức năng & AI |

### 7.6. Dặn dò khi dùng mock data
- Dữ liệu là **giả lập** theo kế hoạch kinh doanh 10 tháng, khi thuyết trình phải nói rõ là dữ liệu mô phỏng để kiểm chứng hệ thống, không trình bày như doanh thu đã phát sinh ngoài đời thực.
- Ảnh suất ăn nên dùng ảnh chụp món ăn healthy thật, rõ nét (cơm gạo lứt, ức gà, cá hồi, salad, đậu hũ, nấm...) để giao diện Website đẹp mắt nhất khi demo trước giảng viên.
- Nếu Business muốn chỉnh sửa danh sách món, giá bán hay thông số tài chính: sửa trong `generate_mock_data.py`, chạy lại để tạo `seed.sql` mới và **thông báo cả nhóm nạp lại** để mọi người dùng chung một bộ dữ liệu thống nhất.

## PHẦN 8: DEPLOY MIỄN PHÍ & MỞ WEBSITE TRÊN ĐIỆN THOẠI
*(Team Backend phụ trách, PM kiểm tra; làm ở Giai đoạn 4, nhưng nên **thử một lần ngay cuối Giai đoạn 2** để phát hiện lỗi sớm)*

> Thông tin gói miễn phí dưới đây được kiểm tra vào **tháng 10/2026** từ tài liệu của từng nhà cung cấp. Các gói free có thể thay đổi, nên trước khi deploy hãy mở lại trang giá của từng dịch vụ để xác nhận.

### 8.1. Kiến trúc deploy $0

| Thành phần | Chạy ở đâu | Chi phí | Cần thẻ thanh toán? | Giới hạn cần biết |
|---|---|---|---|---|
| Website + FastAPI | **Render** – Free web service | $0 | Không (đăng nhập bằng GitHub) | Ngủ sau 15 phút không có truy cập, khởi động lại khoảng 1 phút; 750 giờ chạy/tháng; băng thông 5 GB/tháng; 500 phút build/tháng |
| PostgreSQL | **Neon** – gói Free | $0 | Không | 1 GB mỗi project; 100 CU-giờ/tháng; tự ngủ sau 5 phút (lần truy vấn đầu chậm hơn một chút); gói free vĩnh viễn, không phải dùng thử |
| DuckDB + dlt + dbt + Dagster | Laptop của nhóm | $0 | — | Chỉ chạy khi laptop bật |
| MCP Server + gửi Email (Gmail SMTP) | Laptop của nhóm | $0 | — | Gmail giới hạn số mail mỗi ngày, dư cho demo |
| Link demo công khai | **Cloudflare Quick Tunnel** | $0 | Không cần cả tài khoản | Link đổi mỗi lần chạy; tối đa 200 request đồng thời |
| Mã nguồn | GitHub (repo private) | $0 | Không | — |
| Bản đồ | Google Maps nhúng `<iframe>` (Google Maps → Chia sẻ → Nhúng bản đồ) | $0 | Không cần API key | — |
| Thanh toán | Mã QR mô phỏng bằng thư viện `qrcode` | $0 | — | Không thu tiền thật; nói rõ khi thuyết trình |
| Trợ lý AI trả lời **câu hỏi tự do** | Claude API | **Không miễn phí** | Có | Xem 8.7: có chế độ `tools` chạy $0 |

**Vì sao không dùng PostgreSQL của Render?** Database Free của Render **hết hạn sau 30 ngày** rồi bị xóa, không hợp với dự án kéo dài cả học kỳ. Neon Free không có hạn sử dụng và không cần thẻ.

**Ba cách mở Website:**

| Cách | Khi nào dùng | Điện thoại mở được từ | Đủ AI MCP + Email? |
|---|---|---|---|
| **A. Cùng Wi-Fi (LAN)** | Tự test nhanh trong nhóm | Chỉ điện thoại cùng Wi-Fi với laptop | ✅ |
| **B. Cloudflare Quick Tunnel** ⭐ | **Buổi demo trên lớp** | Mọi nơi (4G, Wi-Fi khác) | ✅ (mọi thứ chạy trên laptop) |
| **C. Render + Neon** | Cần **link cố định** ghi vào báo cáo, giảng viên mở lại sau buổi học | Mọi nơi | ❌ Website + Backend + Database + quản trị thường; khung AI tắt (lý do ở 8.6) |

**Khuyến nghị:** demo bằng **B**; làm thêm **C** để có link cố định nộp kèm báo cáo. Cả hai đều $0.

### 8.2. Quy tắc để không bao giờ bị trừ tiền
1. **Không nhập thẻ** vào Render, Neon, Cloudflare. Theo tài liệu Render, khi không có phương thức thanh toán, vượt hạn mức chỉ làm dịch vụ **bị tạm dừng đến tháng sau**, không phát sinh hóa đơn.
2. Khi tạo dịch vụ, luôn chọn **Free / Hobby**; không bấm **Upgrade**.
3. **Nén ảnh món ăn** dưới khoảng 200 KB (`.webp` hoặc `.jpg`). Trang chủ 20 ảnh × 150 KB ≈ 3 MB mỗi lượt xem, nên 5 GB băng thông đủ khoảng 1.700 lượt xem/tháng, dư cho một lớp học.
4. **Không** dùng dịch vụ “ping giữ thức” cho Render: tốn giờ free và không cần. Chỉ cần mở link trước buổi demo 1–2 phút.
5. **Không đưa** `ANTHROPIC_API_KEY`, `SMTP_APP_PASSWORD` lên Render. Bản Render chạy `AI_MODE=off`.
6. Nếu nhóm quyết định dùng Claude API (chế độ `claude` ở 8.7): Claude API dùng **credit trả trước**, nạp bao nhiêu thì tối đa chỉ tiêu bấy nhiêu. Chỉ một người giữ key, nạp mức nhỏ nhất, không bật tự động nạp thêm.

### 8.3. Chuẩn bị chung trong code (bắt buộc cho cả 3 cách)
- `base.html` có thẻ `<meta name="viewport" content="width=device-width, initial-scale=1">` (mục 5.3).
- JavaScript gọi API bằng đường dẫn tương đối (`fetch("/api/...")`), không ghi cứng `localhost`.
- FastAPI trả cả trang HTML lẫn API ở cùng một địa chỉ và có `/health` (mục 5.2, GĐ2).
- `backend/database.py` tạo kết nối có `pool_pre_ping=True`, để tự nối lại khi Neon vừa ngủ dậy:
```python
import os
from sqlalchemy import create_engine
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, pool_recycle=300)
```

### 8.4. Cách A – Mở trên điện thoại cùng Wi-Fi
1. Chạy Backend cho phép thiết bị khác truy cập (thêm `--host 0.0.0.0`):
```bash
docker compose up -d
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
2. Tìm địa chỉ IP của laptop: Windows chạy `ipconfig` (dòng **IPv4 Address**, ví dụ `192.168.1.25`); Mac chạy `ipconfig getifaddr en0`.
3. Trên điện thoại (cùng Wi-Fi) mở: `http://192.168.1.25:8000`.
> Không mở được: tường lửa Windows đang chặn. Khi Windows hỏi lần đầu chạy `uvicorn`, chọn **Allow** cho mạng Private; hoặc cho phép cổng 8000 trong *Windows Defender Firewall*. Wi-Fi trường học thường chặn các thiết bị nhìn thấy nhau, khi đó dùng Cách B.

### 8.5. Cách B – Cloudflare Quick Tunnel (dùng cho buổi demo) ⭐
Tạo một link `https` công khai trỏ về laptop đang chạy dự án. Không cần tài khoản hay tên miền.
1. Cài `cloudflared` (một lần):
```bash
# Windows
winget install --id Cloudflare.cloudflared
# Mac
brew install cloudflared
```
2. Chạy dự án như bình thường (PostgreSQL, `uvicorn backend.main:app --port 8000`, MCP Server nếu demo AI).
3. Mở **cửa sổ terminal thứ hai** và chạy:
```bash
cloudflared tunnel --url http://localhost:8000
```
4. Terminal in ra một link dạng `https://ten-ngau-nhien.trycloudflare.com`. Mở link đó trên điện thoại (dùng 4G cũng được).
5. Tạo mã QR để cả lớp quét (thư viện `qrcode` đã có trong `requirements.txt`):
```bash
python -c "import qrcode; qrcode.make('https://ten-ngau-nhien.trycloudflare.com').save('demo_qr.png')"
```
Chèn `demo_qr.png` vào slide.

**Lưu ý:**
- Link **đổi mỗi lần** chạy lại `cloudflared` và **ngừng hoạt động** khi tắt terminal hoặc laptop ngủ. Mở tunnel trước giờ demo khoảng 10 phút, tạo lại QR, cắm sạc và tắt chế độ ngủ của laptop.
- Cloudflare ghi rõ Quick Tunnel chỉ dành cho thử nghiệm, không cam kết uptime, tối đa 200 request đồng thời. Đủ cho một lớp học, không dùng làm sản phẩm thật.
- Chuẩn bị phương án dự phòng: điện thoại của một thành viên phát 4G cho laptop, phòng khi Wi-Fi lớp chặn kết nối.

### 8.6. Cách C – Render + Neon (link cố định, $0)
Trên Render Free: kết nối ra **cổng 25, 465, 587 bị chặn** (không gửi được Gmail SMTP), và **file trên ổ đĩa mất** khi deploy lại, khởi động lại hoặc ngủ (không giữ được DuckDB và file CSV). Vì vậy bản Render chỉ chạy **Website khách hàng + Backend + quản trị thường** (món ăn, đơn hàng, gói ăn, khách hàng, feedback) với `AI_MODE=off`. Khung Trợ lý AI và gửi Email demo bằng Cách B.

**Bước 1 – Tạo `requirements-web.txt`** (chỉ thư viện cho Website, để build nhanh và không tốn phút build):
```text
python-dotenv>=1.0.0
pydantic>=2.7.0
fastapi>=0.111.0
uvicorn[standard]>=0.30.0
SQLAlchemy>=2.0.30
psycopg2-binary>=2.9.9
jinja2>=3.1.4
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4
qrcode[pil]>=7.4.2
python-multipart>=0.0.9
```

**Bước 2 – Tạo PostgreSQL trên Neon:**
1. Vào [neon.com](https://neon.com) → **Sign up** bằng GitHub hoặc Google (không cần thẻ).
2. **Create project**: tên `fitmeal`, chọn region gần Việt Nam nhất trong danh sách (Singapore nếu có).
3. Ở **Connection details**, copy chuỗi kết nối dạng `postgresql://<user>:<password>@ep-xxxx.<region>.aws.neon.tech/neondb?sslmode=require`. Phải giữ phần `?sslmode=require`.
4. Coi chuỗi này là **bí mật** như mật khẩu; chỉ dán vào Render và `.env` của người phụ trách deploy.

**Bước 3 – Nạp dữ liệu mock lên Neon** (từ máy mình, đã cài Docker):
```bash
# Mac/Linux/Git Bash
docker run --rm -i postgres:16 psql "<NEON_DATABASE_URL>" < mock_data/seed.sql
# Windows PowerShell
Get-Content mock_data\seed.sql -Raw | docker run --rm -i postgres:16 psql "<NEON_DATABASE_URL>"
```
Kiểm tra: `docker run --rm postgres:16 psql "<NEON_DATABASE_URL>" -c "SELECT COUNT(*) FROM orders;"`.
> `seed.sql` cần nhỏ hơn 1 GB (giới hạn Neon Free). Bộ mock vài nghìn dòng chỉ vài MB.

**Bước 4 – Tạo Web Service trên Render:** vào [render.com](https://render.com) → đăng nhập bằng GitHub → **New → Web Service** → cấp quyền cho repo `fitmeal-ecommerce` (repo private vẫn được), nhánh `main` → điền:

| Ô | Giá trị |
|---|---|
| Runtime | Python |
| Region | Singapore |
| Build Command | `pip install -r requirements-web.txt` |
| Start Command | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | **Free** |
| Health Check Path | `/health` |

Tab **Environment** thêm:

| Biến | Giá trị |
|---|---|
| `DATABASE_URL` | Chuỗi kết nối Neon (Bước 2) |
| `JWT_SECRET_KEY` | Chuỗi ngẫu nhiên **khác** bản dùng ở máy |
| `PYTHON_VERSION` | `3.11.9` |
| `AI_MODE` | `off` |
| `PLATFORM_FEE_RATE`, `RETAIL_SHIPPING_FEE` | Như trong `.env` |

**Bước 5 – Deploy:** bấm **Create Web Service**, chờ log báo `Your service is live`, mở `https://<ten>.onrender.com` trên điện thoại. Từ đây mỗi lần merge vào `main`, Render tự deploy lại (mỗi lần build tốn vài phút trong 500 phút/tháng, nên chỉ merge vào `main` khi cần).

> Có thể lưu cấu hình Bước 4 thành `render.yaml` ở gốc repo để ai trong nhóm cũng deploy lại được (xem mục *Blueprints* trong tài liệu Render). Nhớ chọn `plan: free` trong file.

### 8.7. Trợ lý AI không tốn tiền: biến `AI_MODE`
Claude API **không có gói miễn phí lâu dài** (tài khoản mới có thể được một ít credit dùng thử, sau đó phải nạp trả trước). Để demo vẫn chạy được với $0, Backend hỗ trợ 3 chế độ:

| `AI_MODE` | Hoạt động | Chi phí | Dùng ở đâu |
|---|---|---|---|
| `tools` ⭐ | Các **nút câu hỏi nhanh** gọi thẳng hàm của MCP Server (không qua mô hình AI): lấy số liệu từ DuckDB, xuất CSV, gửi Email | $0 | Laptop (Cách A, B) – mặc định |
| `claude` | Admin gõ câu hỏi tự do, Claude chọn tool MCP và viết nhận xét | Tốn credit Claude API | Laptop, chỉ khi nhóm có key |
| `off` | Ẩn khung AI, hiện *“Tính năng AI chỉ chạy ở bản demo trên máy nhóm”* | $0 | Render (Cách C) |

Chế độ `tools` cũng có lợi khi chấm điểm: cùng một câu hỏi luôn ra cùng một con số, dễ đối chiếu với `expected_kpis.json`. Hàm gắn `@mcp.tool()` vẫn gọi được như hàm Python bình thường, nên Backend dùng lại được ngay:

```python
# backend/routers/admin.py (rút gọn)
import os
from fastapi import APIRouter, HTTPException

router = APIRouter()

@router.post("/ai-analyze")
def ai_analyze(body: dict):          # nhớ thêm kiểm tra role admin như mục 5.2
    mode = os.getenv("AI_MODE", "tools")
    if mode == "off":
        raise HTTPException(503, "Tính năng AI chỉ chạy ở bản demo trên máy nhóm")

    if mode == "claude":
        from data_platform.mcp_server.ai_client import ask_claude_and_report
        return ask_claude_and_report(body["prompt"], body.get("send_email", False), body.get("admin_email", ""))

    # mode == "tools": import trong hàm để bản Render (không cài duckdb) vẫn khởi động được
    from data_platform.mcp_server import server as t
    presets = {
        "financial_overview": t.get_fitmeal_financial_overview,
        "plan_vs_actual": t.compare_plan_vs_actual,
        "kitchen_prep": t.forecast_central_kitchen_prep,
    }
    key = body.get("preset")
    if key not in presets:
        raise HTTPException(400, "Chế độ miễn phí chỉ hỗ trợ các câu hỏi có sẵn")
    result = presets[key]()
    if body.get("send_email"):
        t.export_and_email_report(
            report_title=key,
            summary_markdown="Báo cáo tự động (AI_MODE=tools)",
            sql_for_attachment="SELECT * FROM main.fct_monthly_financials ORDER BY month",
            recipient_email=body.get("admin_email", ""),
        )
    return {"mode": "tools", "result": result}
```
> Cần file rỗng `data_platform/__init__.py` và `data_platform/mcp_server/__init__.py` để import được. Ở chế độ `tools`, mỗi nút câu hỏi nhanh trên `admin.html` gửi kèm `preset` tương ứng.

**Phương án khác:** Google Gemini API có gói miễn phí cho một số model Flash, nhưng hạn mức mỗi ngày thấp, hay thay đổi, và dữ liệu gửi lên ở gói miễn phí được dùng để cải thiện sản phẩm của Google. Đổi sang Gemini cũng phải viết lại `ai_client.py`. Nhóm chỉ nên cân nhắc nếu bắt buộc phải có câu hỏi tự do mà không có ngân sách.

**Gửi Email từ bản Render (tùy chọn):** Render chặn SMTP, nhưng có thể gửi qua API HTTPS của **Brevo** (gói free 300 mail/ngày, không cần thẻ; phải xác minh địa chỉ/tên miền người gửi). Không bắt buộc, vì Email đã demo được ở Cách B.

### 8.8. Checklist test trên điện thoại (QA làm, chụp màn hình cho báo cáo)
- [ ] Trang chủ hiển thị gọn trong màn hình, không phải kéo ngang; menu thu gọn thành nút ☰.
- [ ] Lọc Chay/Mặn/Gym, tìm kiếm, sắp xếp bấm được bằng ngón tay (nút đủ lớn).
- [ ] Ảnh món ăn tải nhanh, giá cũ gạch ngang và giá mới hiển thị đúng.
- [ ] Đăng nhập → thêm vào giỏ → chọn khung giờ giao → thanh toán QR/chuyển khoản/COD chạy hết luồng.
- [ ] Đăng ký gói 7/14/30 ngày và thử đổi món trong gói.
- [ ] Gửi đánh giá sao và form Liên hệ thành công; Google Maps mở được và chỉ đường được.
- [ ] Trang Chính sách đọc được, chữ không bị tràn.
- [ ] Tài khoản thường vào `/admin` bị chặn; tài khoản admin vào được.
- [ ] Bản Tunnel: bấm nút câu hỏi nhanh ở chế độ `tools`, nhận được Email kèm CSV.
- [ ] Test trên **ít nhất 1 Android và 1 iPhone**, bằng **4G** (không dùng chung Wi-Fi với laptop).

### 8.9. Lỗi thường gặp khi deploy

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Điện thoại hiện trang rất nhỏ như bản máy tính | Thiếu thẻ `<meta name="viewport">` | Thêm vào `base.html` (mục 5.3) |
| Trang mở được nhưng không có món ăn, giỏ hàng lỗi | JavaScript gọi `http://localhost:8000/api/...` | Đổi sang `fetch("/api/...")` |
| Cách A không vào được | Thiếu `--host 0.0.0.0`, tường lửa chặn, hoặc Wi-Fi chặn thiết bị nhìn thấy nhau | Kiểm tra 3 điểm này, hoặc chuyển sang Cách B |
| Link trycloudflare báo lỗi 502/1033 | `uvicorn` đã tắt, sai cổng, hoặc đã chạy lại `cloudflared` nên link cũ hết hạn | Kiểm tra `uvicorn` còn chạy ở cổng 8000, dùng link mới nhất |
| Render mở rất lâu | Service đang ngủ, khởi động lại khoảng 1 phút | Bình thường với gói Free; mở trước buổi demo |
| Render build lỗi hoặc rất lâu | Cài `requirements.txt` đầy đủ (dbt, Dagster) thay vì bản web | Build Command dùng `requirements-web.txt`; đọc tab **Logs** để biết thiếu thư viện gì |
| Render báo **Suspended** | Hết 750 giờ/tháng hoặc vượt 5 GB băng thông | Chờ sang tháng; nén ảnh nhỏ hơn; không nhập thẻ để tránh bị tính tiền |
| Lỗi `SSL connection is required` | Chuỗi Neon thiếu `?sslmode=require` | Dùng nguyên chuỗi copy từ Neon |
| Lỗi `server closed the connection unexpectedly` sau một lúc không dùng | Neon đã ngủ, kết nối cũ bị đóng | Thêm `pool_pre_ping=True` (mục 8.3), tải lại trang |
| `ModuleNotFoundError: duckdb` trên Render | Code import MCP Server ở đầu file | Import bên trong hàm như mẫu 8.7; Render đặt `AI_MODE=off` |
| Gửi Email lỗi trên Render | Gói Free chặn cổng SMTP | Bình thường; demo Email bằng Cách B (hoặc dùng Brevo API) |

---

## PHỤ LỤC: NHẬT KÝ CHỈNH SỬA THEO BÀI TẬP CHƯƠNG 2

Những gì đã thay đổi so với bản hướng dẫn trước, để cả nhóm biết cần cập nhật code và dữ liệu ở đâu:

| Nội dung | Căn cứ trong Chương 2 | Vị trí trong file này | Ảnh hưởng |
|---|---|---|---|
| Thêm toàn bộ Bảng 7.3 và seed `plan_monthly_targets.csv`; chi phí cố định lấy theo từng tháng thay vì “43tr → 55tr” | Mục 7.2, 7.3 | 1.1, 5.1, 5.4 (dbt), 7.1 | Business tạo file CSV; Data thêm `dbt seed` |
| Thêm `fct_plan_vs_actual`, `fct_subscription_metrics` và tool MCP `compare_plan_vs_actual` | Mục 4.3, 7.3, 8 | 5.4, 7.3 | Data viết thêm 2 model và 1 tool |
| Thêm kênh bán GrabFood/ShopeeFood, `sales_channel`, `platform_fee` 15–20%, `shipping_fee` | Mục 2.3, 7.1, 7.2 | 0.1, 1.1, 5.1, 5.2, `.env` | Đổi schema `orders`, sinh lại mock |
| Thêm thanh toán chuyển khoản (`bank_transfer`) | Mục 5.1 | 0.1, 0.2, 5.1, 5.2 | Đổi CHECK của `payment_method` |
| Thêm khung giờ giao cho đơn lẻ (`delivery_time_slot`) | Mục 5.1 | 5.1, 5.2, 5.3 | Đổi schema `orders`, giao diện giỏ hàng |
| Thêm 6 trạng thái xử lý đơn (`fulfillment_status`) | Mục 5.2 | 0.2, 1.2, 5.1–5.3 | API mới cho Admin |
| Thêm đổi món trong gói, gia hạn (`renewed_from_id`), tích điểm (`loyalty_points`), phân khúc khách (`segment`) | Mục 3.1, 4.3 | 1.4, 5.1–5.3 | Đổi schema, API mới |
| Doanh thu trong MCP tính bằng `quantity × unit_price` thay vì `total_price` | Quy ước đối chiếu Bảng 7.3 | 5.4, 7.3 | Sửa truy vấn trong `get_fitmeal_financial_overview` |
| Ngưỡng cảnh báo hết hàng thống nhất `stock < 10` (code cũ ghi `< 15`, mục 7.3 ghi `< 10`) | Mục 7.2 (kiểm soát hao hụt) | 5.4, 7.3 | Sửa 1 dòng SQL |
| Ghi rõ các điểm là **giả định của nhóm/bộ mock**, không có trong Chương 2 (đổi trả trong 2h, Gym doanh thu cao nhất, hao hụt 3,2%, mức phí giao hàng) | Mục 7.2, 8 | 1.2, 7.2, `.env` | Khi thuyết trình nói rõ là giả định |
| Báo cáo Word giữ đúng 8 mục của Chương 2 | Toàn bộ | 5.1 GĐ4 | Business sắp xếp lại dàn ý |
| Thêm **Phần 8: Deploy miễn phí & mở Website trên điện thoại**: Cloudflare Tunnel cho demo, Render (web) + Neon (database) cho link cố định, `AI_MODE` để Trợ lý AI chạy được với $0 | Mục 5.1 (nền tảng trực tuyến) | Phần 8, 0.3, 2.4, 5.2–5.4, 6.2, 6.5, 7.4 | Backend deploy và thêm `AI_MODE`; FE sửa viewport, đường dẫn API, gửi `preset` ở nút câu hỏi nhanh |
| Sửa link `git clone` bị lỗi định dạng; cập nhật `ANTHROPIC_MODEL` sang model hiện hành | — | 2.3, 3, 2.4 | Kiểm tra lại tên model trên docs.claude.com trước khi chạy |

---
*Tài liệu sống: ai thấy chỗ chưa rõ hoặc sai, tạo nhánh `docs-...` sửa file này và mở Pull Request.*