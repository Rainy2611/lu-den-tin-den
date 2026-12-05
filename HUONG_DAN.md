# HƯỚNG DẪN HOÀN THÀNH "LŨ ĐẾN TIN ĐẾN" (cho người chưa từng lập trình)

Hạn nộp: **23h59 ngày 30/11/2026**. Mục tiêu: có sản phẩm chạy được, có số đo thật, có video, PDF, Prompt Log.

---------------------------------------------------------------------
## 0. Bạn đang có gì trong thư mục này

| Tệp / thư mục | Là gì | Bạn cần làm gì |
|---|---|---|
| `app.py` | Ứng dụng web (giao diện + xử lý) | Chạy, không cần sửa |
| `ai.py` | Phần AI: gọi Gemini, quy tắc an toàn, phát hiện tin trùng | Đọc hiểu; chỉnh System Prompt nếu cần |
| `templates/`, `static/` | Giao diện (HTML/CSS) | Không cần sửa |
| `make_dataset.py` | Tạo bộ 100 tin mẫu **giả lập** có nhãn chuẩn | Chạy 1 lần, rồi tự rà soát nhãn |
| `data/test_messages.csv` | Bộ 100 tin mẫu (đã tạo sẵn) | Nên tự viết thêm tin thật "đời" hơn |
| `evaluate.py` | Chạy AI trên 100 tin và tính chỉ số | Chạy để có số liệu cho báo cáo |
| `.env.example` | Mẫu cấu hình (khóa API...) | Sao chép thành `.env` |
| `requirements.txt` | Danh sách thư viện cần cài | Dùng với `pip install` |

**Quan trọng, đọc kỹ:**
1. Mã nguồn này do AI (Claude) viết giúp bạn. Khi nộp, trong **Bản kê khai** phải ghi trung thực: "AI hỗ trợ viết mã nguồn", và phần bạn tự làm (thiết kế, rà soát nhãn dữ liệu, kiểm thử, đo, quay video, viết báo cáo...). Đừng ghi là tự viết hoàn toàn.
2. Phần gọi **Gemini thật** chưa được chạy thử (nơi mình làm không có mạng ra ngoài). Phần còn lại (web, cơ sở dữ liệu, gộp tin, thống kê, script đo) đã chạy thử ở chế độ `rules`. Nếu bước gọi Gemini báo lỗi, xem mục 9.
3. Bộ 100 tin: 72 tin sinh từ mẫu câu nên **dễ hơn đời thật**. Đừng công bố số liệu như "độ chính xác ngoài thực tế". Xem mục 6.
4. Sản phẩm là **bản demo**, không dùng điều phối cứu hộ thật.

---------------------------------------------------------------------
## 1. Cài phần mềm (một lần, khoảng 15 phút)

1. **Python**: vào https://www.python.org/downloads/ , tải bản mới nhất, khi cài **tick ô "Add python.exe to PATH"** rồi bấm Install.
2. **VS Code** (trình soạn code, nên có): https://code.visualstudio.com/
3. Kiểm tra: mở **PowerShell** (bấm Start, gõ PowerShell), gõ:
   ```
   python --version
   ```
   Ra "Python 3.x.x" là được. Nếu báo không tìm thấy, thử `py --version`, và dùng `py` thay cho `python` ở mọi lệnh bên dưới.

## 2. Cài thư viện cho dự án

1. Giải nén gói `lu-den-tin-den.zip` (ví dụ ra `D:\lu-den-tin-den`).
2. Mở VS Code, **File → Open Folder** chọn thư mục đó. Bấm **Terminal → New Terminal**.
3. Gõ từng lệnh (Enter sau mỗi dòng):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   - Nếu lệnh `activate` báo lỗi "running scripts is disabled": gõ `Set-ExecutionPolicy -Scope Process Bypass` rồi chạy lại lệnh activate.
   - Thành công khi đầu dòng có chữ `(.venv)`.
   - Lần sau mở lại dự án chỉ cần chạy lại lệnh `.venv\Scripts\activate`.

## 3. Lấy khóa Gemini API (miễn phí)

1. Vào https://aistudio.google.com , đăng nhập Gmail, bấm **Get API key → Create API key**.
2. Sao chép khóa (một chuỗi dài). **Không gửi cho ai, không đăng lên mạng.**
3. Trong thư mục dự án, sao chép `.env.example` thành `.env` (trong VS Code: chuột phải → Copy / Paste → đổi tên thành `.env`).
4. Mở `.env`, thay `dan_khoa_api_cua_ban_vao_day` bằng khóa của bạn. Giữ `AI_MODE=gemini`.
5. Tên mô hình `GEMINI_MODEL=gemini-2.5-flash` có thể đã đổi. Trong AI Studio, xem tên mô hình Flash hiện có và gói miễn phí, rồi sửa nếu cần.

## 4. Chạy ứng dụng lần đầu

```
python app.py
```
Mở trình duyệt: http://127.0.0.1:5000

- Trang đầu là **biểu mẫu người dân gửi tin**. Thử gửi một tin.
- Bấm **Dành cho cán bộ**, nhập tên bất kỳ, PIN `1234` (đổi trong `.env`).
- Vào **Bảng điều phối**, bấm **Nạp 100 tin mẫu (demo)**. Dòng thông báo sẽ cho biết thời gian xử lý.
- Bấm vào một ca: xem nội dung gốc, kết quả AI, sửa, xác minh, đổi trạng thái, xem nhật ký.
- Ca có "có thể trùng": bấm vào, chọn **Gộp** hoặc **Không trùng** (hệ thống chỉ đề xuất, người quyết định).
- Dừng ứng dụng: bấm `Ctrl + C` trong Terminal.

Thử trước không cần khóa API: đặt `AI_MODE=rules` trong `.env` (chế độ bộ luật từ khóa).

## 5. Đo chỉ số (phần ăn điểm nhất của Bảng B)

```
python evaluate.py --mode rules
python evaluate.py --mode gemini
```
- `rules` = bộ luật từ khóa, **không dùng AI**: làm "đường cơ sở". `gemini` = có AI. So hai cột này trong báo cáo: AI hơn quy tắc ở đâu.
- Kết quả nằm trong `data/`: `eval_gemini.md` (bảng tóm tắt), `eval_gemini.csv` (từng tin: đáp án chuẩn và AI trả lời), `eval_gemini.json`.
- **Việc của bạn:** mở `eval_gemini.csv`, lọc cột `priority_ok = 0` và `loc_ok = 0`, đọc từng tin AI sai, ghi vào báo cáo nguyên nhân. Giám khảo đánh giá cao phần phân tích lỗi trung thực.
- Quan tâm nhất: **Recall ca P1** (có bỏ sót ca khẩn không) và các ca P1 bị xếp thấp hơn (danh sách `p1_missed_ids`).
- Gói miễn phí giới hạn số yêu cầu mỗi phút. Chương trình gửi 10 tin/lần và tự thử lại khi bị giới hạn nên có thể mất 1–3 phút. Đây là thời gian thật, ghi đúng vào báo cáo.

## 6. Làm bộ dữ liệu "thật" hơn (rất nên làm, 1–2 giờ)

Nhãn chuẩn (cột `gold_*`) là **đáp án do người đánh giá thống nhất**. Hãy:
1. Mở `data/test_messages.csv` bằng Excel. Đọc lại 100 tin và nhãn, **sửa chỗ bạn không đồng ý** (hoặc nhờ 1–2 bạn đọc độc lập rồi thống nhất; ghi "2 người đánh giá thống nhất" vào báo cáo).
2. Tự viết thêm khoảng 20–30 tin "đời": nhờ bạn bè, người nhà (người từng chịu lũ) viết lại cách họ sẽ nhắn. Thêm vào file theo đúng các cột.
3. Giữ nguyên các cột: `id, text, gold_location, gold_people, gold_priority, gold_needs, gold_dup_group, note`. Với tin sinh từ mẫu, cột `note` bắt đầu bằng "sinh từ mẫu"; tin bạn tự viết thì ghi note khác (để script tách nhóm "khó" và "dễ").
4. Nếu số tin khác 100, vẫn chạy được `evaluate.py`; chỉ cần ghi đúng số tin thật trong báo cáo.
5. Quy ước nhãn: P1 = nguy hiểm tính mạng; P2 = cần hỗ trợ sớm; P3 = chưa nguy hiểm tức thời. `gold_people` để trống nếu tin không nêu rõ số người. Tin trùng cùng một hộ/điểm thì cùng `gold_dup_group`.

## 7. Đo thời gian làm thủ công (để so sánh trong video)

1. Mở `data/test_messages.csv`, chọn 30 tin đầu. Mở Excel trống với các cột: khu vực, số người, nhu cầu, mức ưu tiên.
2. Bấm giờ, **tự đọc và chép từng tin** vào Excel, đánh dấu tin trùng, xếp theo ưu tiên. Ghi tổng thời gian.
3. Tính: thời gian mỗi tin × 100 = **ước tính** thủ công cho 100 tin (ghi rõ "ước tính từ 30 tin"; nếu có sức, làm đủ 100).
4. Thời gian tự động = thời gian chạy lô (từ `evaluate.py` hoặc dòng thông báo khi nạp) **+ thời gian cán bộ xác minh các ca bị gắn cờ** (bấm giờ khi bạn tự duyệt các ca "⚑ xác minh"). Đây là cách đo trung thực mà tài liệu của nhóm đã nêu.
5. Quay màn hình khi làm thủ công (dùng làm cảnh so sánh trong video).

## 8. Lịch 4 ngày (26/11 tối → 30/11)

| Thời điểm | Việc | Kết quả cần có |
|---|---|---|
| **Tối 26/11** | Mục 1–4: cài đặt, chạy app, thử `rules` rồi `gemini` | App chạy, nạp được 100 tin |
| **27/11** | Mục 5–6: chạy `evaluate`, đọc lỗi, rà soát và bổ sung dữ liệu, chạy lại. Chụp ảnh màn hình cấu hình (mục 10) | `eval_rules.*` và `eval_gemini.*` chốt |
| **28/11** | Mục 7: đo thủ công. Viết **Prompt Log** và **Bản kê khai** (mục 10). Viết nháp PDF | Số liệu so sánh; nháp PDF |
| **29/11** | Quay video (kịch bản mục 11). Hoàn thiện PDF 12 trang theo **Mẫu 2** của Ban Tổ chức | Video + PDF |
| **30/11 (sáng)** | Rà soát toàn bộ, đóng gói, **nộp trước 18h** | Đã nộp |

Gặp lỗi không giải quyết được trong 30 phút: hỏi lại mình, kèm **dòng lỗi chụp màn hình** và việc bạn vừa làm.

## 9. Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `python` không nhận | Dùng `py`; hoặc cài lại Python và tick "Add to PATH" |
| `No module named flask` | Chưa chạy `.venv\Scripts\activate` hoặc chưa `pip install -r requirements.txt` |
| `AI_MODE=gemini nhưng chưa có GEMINI_API_KEY` | `.env` chưa có khóa, hoặc tên tệp là `.env.txt` (bật "hiện đuôi tệp" để kiểm tra) |
| `Gemini lỗi 404 ... model` | Tên mô hình đã đổi: sửa `GEMINI_MODEL` trong `.env` theo AI Studio |
| `Gemini lỗi 400/403` | Khóa sai, hoặc chưa bật quyền dùng. Tạo lại khóa |
| `429 / quá tải` | Gói miễn phí giới hạn phút. Chờ rồi chạy lại; đặt `BATCH_SIZE=5` trong `.env` |
| Dashboard hiện "Lỗi AI" | Chương trình tự chuyển sang bộ luật và gắn cờ xác minh; xem chi tiết lỗi ở trang ca |
| Cổng 5000 bận | Thêm `PORT=5001` vào `.env` |
| Muốn làm lại từ đầu | Bấm "Xóa dữ liệu demo" hoặc xóa `data/app.db` |

## 10. Chuẩn bị 4 hạng mục nộp Vòng 2 (theo thể lệ Bảng B)

**(1) Hồ sơ PDF, tối đa 12 trang, theo Mẫu 2, bắt buộc có sơ đồ Trigger → xử lý → AI → hành động → kết quả.** Dùng mẫu của Ban Tổ chức. Gợi ý nội dung:
1. Vấn đề và đối tượng (lấy từ file Word của nhóm). 2. Mục tiêu và chỉ tiêu. 3. **Sơ đồ quy trình** (bên dưới). 4. Chức năng chính kèm ảnh chụp màn hình. 5. Cách dùng AI: System Prompt, schema JSON, quy tắc an toàn. 6. Bộ dữ liệu và cách gán nhãn. 7. **Kết quả đo: bảng `rules` và `gemini`, ma trận nhầm lẫn, phân tích lỗi.** 8. So sánh thủ công và tự động (cả thời gian xác minh). 9. Rủi ro, giới hạn, an toàn dữ liệu. 10. Hướng phát triển (bản đồ, tự động hóa nâng cao, n8n...).

Sơ đồ gợi ý:
```
TRIGGER: tin mới (biểu mẫu QR / cán bộ dán từ nhóm chat / ảnh / ghi âm)
   ↓
XỬ LÝ: lưu nội dung gốc + mã tin + thời gian; đọc ảnh/âm thanh
   ↓
AI (Gemini): trích xuất địa điểm, số người, nhóm dễ tổn thương, nhu cầu, mức nước, dấu hiệu nguy hiểm
            → đề xuất P1/P2/P3 + lý do + độ tin cậy
   ↓
QUY TẮC AN TOÀN: có từ khóa nguy hiểm thì chỉ NÂNG mức, không hạ vì thiếu dữ liệu
   ↓
KIỂM TRA TRÙNG: đề xuất tin có thể trùng
   ↓
HÀNH ĐỘNG: bảng điều phối xếp ưu tiên; gắn cờ xác minh; câu hỏi gợi ý gọi lại; nhắc gọi 112/114/115
   ↓
CON NGƯỜI QUYẾT ĐỊNH: xác minh, sửa, gộp/không gộp, phân công, đóng ca (có nhật ký)
   ↓
KẾT QUẢ: trạng thái ca, thống kê, xuất CSV
```

**(2) Video tối đa 7 phút**: xem kịch bản mục 11. Đăng YouTube chế độ "Không công khai" hoặc Google Drive đã mở quyền xem; **mở thử bằng cửa sổ ẩn danh** để chắc ai cũng xem được.

**(3) Tệp xuất quy trình hoặc mã nguồn kịch bản, kèm ảnh cấu hình từng bước, đã che khóa API/mật khẩu.**
- Bản này dùng **mã nguồn Python** (không dùng n8n), nên nộp: nén toàn bộ thư mục thành `.zip` **KHÔNG kèm `.env`, `.venv`, `data/app.db`, `uploads/`**.
- Ảnh cấu hình: chụp (a) `.env` với khóa đã **che bằng ô đen** (hoặc chỉ chụp `.env.example`), (b) đoạn `SYSTEM_PROMPT` và `_ITEM_SCHEMA` trong `ai.py`, (c) cấu hình phát hiện trùng, (d) màn hình AI Studio (đã che khóa), (e) Terminal lúc cài và chạy.
- Nếu bạn dùng thêm n8n, Google Forms... thì xuất/chụp thêm, nhưng **đừng khai thứ không dùng**.

**(4) Bộ dữ liệu thử nghiệm mẫu (đã ẩn danh) và kết quả đầu ra tương ứng**: `data/test_messages.csv` + `data/eval_gemini.csv` (+ `eval_rules.csv`) + `eval_gemini.md`.

**Hồ sơ chung cả 3 bảng:**
- **Prompt Log đầy đủ: System Prompt + toàn bộ lịch sử hội thoại với công cụ AI.** System Prompt của sản phẩm là biến `SYSTEM_PROMPT` trong `ai.py`. Hội thoại: lưu **toàn bộ** các cuộc trò chuyện bạn đã dùng AI (ý tưởng, viết mã, sửa lỗi, viết báo cáo): bấm sao chép/ xuất từng cuộc trò chuyện vào một tệp Word/PDF, đánh số theo ngày. Làm ngay hôm nay, đừng để cuối.
- **Bản kê khai công cụ AI, mô hình, thư viện, Dataset, API, mã nguồn, tài nguyên; phân định phần tự làm, AI hỗ trợ, kế thừa.** Gợi ý:

| Hạng mục | Chi tiết | Phân loại |
|---|---|---|
| Gemini API (mô hình ghi đúng tên bạn dùng) | Trích xuất, phân loại mức ưu tiên | Công cụ AI dùng trong sản phẩm |
| Claude | Hỗ trợ thiết kế, viết mã nguồn ban đầu, viết bộ dữ liệu mẫu và tài liệu | **AI hỗ trợ** |
| Python, Flask, Requests, SQLite | Thư viện/nền tảng mã nguồn mở | Kế thừa |
| Mã nguồn `app.py`, `ai.py`, `evaluate.py`... | Do AI viết; nhóm đọc hiểu, chạy, kiểm thử, chỉnh sửa (ghi rõ chỗ bạn sửa) | AI hỗ trợ + nhóm hoàn thiện |
| Bộ 100 tin mẫu | Giả lập; nhóm rà soát/gán nhãn, bổ sung N tin tự viết | AI hỗ trợ sinh mẫu + nhóm làm |
| Thiết kế sản phẩm, đo thủ công, đánh giá, video, báo cáo | Nhóm thực hiện | Tự làm |

## 11. Kịch bản video 7 phút

| Thời gian | Nội dung | Ghi chú |
|---|---|---|
| 0:00–0:40 | Vấn đề: mưa lũ, tin về dồn dập, người trực phải chép tay | Nói ngắn, có hình/ảnh minh họa |
| 0:40–2:10 | **Cách làm thủ công**: cảnh đọc, chép 30 tin vào Excel, hiện đồng hồ bấm giờ, nêu ước tính 100 tin | Cắt nhanh cũng được, nhưng thấy rõ đồng hồ |
| 2:10–5:00 | **Một lần chạy trọn vẹn** (quay liên tục, không cắt): gửi vài tin qua biểu mẫu → "Nạp 100 tin mẫu" → bảng xếp P1 lên đầu → mở 1 ca P1 xem lý do → ca thiếu địa chỉ có cờ và câu hỏi gợi ý → gộp 1 cặp trùng → đổi trạng thái (P1 phải tick xác nhận) → xem nhật ký | Đề bắt buộc "ghi hình một lần chạy trọn vẹn" |
| 5:00–6:15 | **Kết quả đo**: bảng so sánh rules và Gemini, recall P1, các ca AI sai và cách hệ thống gắn cờ; so sánh thời gian thủ công và tự động (cộng thời gian xác minh) | Nói thẳng giới hạn |
| 6:15–7:00 | An toàn và giới hạn: AI chỉ đề xuất, con người quyết định, không thay 112/114/115, dữ liệu giả lập; hướng phát triển | Kết |

Mẹo: quay bằng **Win + G** (Xbox Game Bar) hoặc OBS Studio; thu giọng rõ; tắt thông báo; che khóa API khi quay.

## 12. Những điều cần nói thật trong hồ sơ
- Số liệu đo trên dữ liệu giả lập, không phải thực tế; nêu rõ số tin, cách gán nhãn, ai gán.
- "Độ tin cậy" do mô hình tự báo, chưa được hiệu chuẩn.
- Chưa thử nghiệm với cán bộ hay lực lượng cứu hộ thật; không dùng cho điều phối thật.
- Chưa có: ngoại tuyến, mã hóa cơ sở dữ liệu, tài khoản riêng từng người (bản demo dùng PIN chung).
- Chưa làm: Speech-to-Text riêng và OCR riêng (ảnh/ghi âm được gửi thẳng cho Gemini đọc/nghe; hãy tự thử vài ảnh/ghi âm và ghi nhận kết quả thật), bản đồ, n8n.
