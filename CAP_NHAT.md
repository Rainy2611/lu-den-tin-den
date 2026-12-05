# Bản cập nhật giao diện + tính năng (27/11)

Chép đè các tệp trong gói này vào thư mục dự án của bạn (app.py, static/style.css, toàn bộ thư mục templates).
KHÔNG đụng vào .env, ai.py, data/test_messages.csv nếu bạn đã chỉnh. Xong chạy lại: python app.py

Mới:
- Bảng điều phối: thẻ chỉ số (P1/P2/P3 đang mở, cần xác minh, chờ quá lâu), lọc nhanh, bấm cả dòng để mở ca, tự làm mới 30 giây, dùng được trên điện thoại.
- Nhãn mức có chữ (P1 · Khẩn cấp...) để không chỉ dựa vào màu.
- Gộp tin trùng: nếu tin gộp có mức cao hơn thì ca chính tự được nâng mức (thận trọng) và ghi nhật ký.
- Biểu mẫu dân: mẫu điền sẵn, nút "Gửi kèm vị trí" (GPS, người gửi tự cung cấp, ghi rõ chưa xác minh), cán bộ mở được bản đồ.
- Bản in dự phòng (/print): danh sách ca đang mở để in ra giấy khi mất mạng.
- Trang Quy trình (/flow): sơ đồ Trigger → Xử lý → AI → Hành động → Kết quả, để chụp vào PDF.
- Thống kê: biểu đồ cột, thời gian từ lúc nhận đến lần xử lý đầu của người trực (trung vị), bảng so sánh rules và Gemini cạnh nhau.
- Nhật ký thay đổi dạng dòng thời gian. Chỉnh template không cần khởi động lại app.

---
## Bổ sung: Chatbox (bong bóng chat góc dưới bên phải)
- Có ở mọi trang (trừ bản in). Mở/thu nhỏ/đóng ngay trên trang, không chuyển trang; nhớ trạng thái mở/thu nhỏ khi đổi trang. Enter để gửi, có giờ gửi, lịch sử, số tin mới trên biểu tượng.
- Người dân: nhắn với trợ lý tự động (hỏi bổ sung địa chỉ, số người, mực nước; nhắc 112/114/115 khi nguy hiểm). Cán bộ (đăng nhập sẵn có): cùng bong bóng đó hiện hộp thư, trả lời trực tiếp, "Tạo ca" vào bảng điều phối (nguồn "chatbox"), "Đóng chat". Cán bộ đã trả lời thì trợ lý ngừng.
- AI_MODE=gemini thì trợ lý dùng Gemini (chưa chạy thử do không có mạng), lỗi thì dùng bộ luật.
- Tệp mới: chat.py, static/chat.css, templates/_chat_widget.html. Bảng mới tự tạo: chat_sessions, chat_messages.
- Sửa tối thiểu tệp cũ: app.py (+3 dòng cuối), templates/base.html (+1 link CSS, +1 dòng include).
