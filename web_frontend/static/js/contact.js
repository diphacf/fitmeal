// Trang liên hệ: form feedback lưu vào bảng feedbacks
$("#feedbackForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/feedbacks", {
      method: "POST",
      body: {
        full_name: $("#fbName").value, email: $("#fbEmail").value, phone: $("#fbPhone").value || null,
        subject: $("#fbSubject").value, message: $("#fbMessage").value,
      },
    });
    event.target.reset();
    $("#feedbackMsg").textContent = "Đã gửi. FITMEAL sẽ trả lời qua email hoặc số điện thoại bạn để lại.";
  } catch (error) {
    $("#feedbackMsg").textContent = error.message;
  }
});
