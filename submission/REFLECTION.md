# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. | Test `test_s13_exposition_text` phát hiện epoch bị làm tròn khi dùng định dạng số `:g`; đã đổi sang biểu diễn timestamp đầy đủ để không làm lệch thời điểm quan sát. Kiểm policy OPA cũng phát hiện tên helper trùng biến trong test cùng package; đã đổi tên helper mà không sửa test. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | Detector dựa trên mẫu không nhận diện mọi tên người, địa chỉ hoặc PII sai định dạng; precision/recall bằng 1 chỉ trên corpus công khai. Mask email và giới hạn vùng không tương đương khử nhận dạng; dữ liệu nguồn, quarantine và tệp DuckDB vẫn cần quyền lưu trữ riêng. S14 dùng giả định 365 ngày/năm để đọc SLA, nhưng hồ sơ vi phạm kiểm thêm mốc kỷ niệm năm năm; tính DSAR theo UTC và lịch nghỉ truyền vào cần được Legal xác nhận khi dùng thật. |
| Mức dùng AI theo RULES, công cụ, phần dùng và cách kiểm. | Codex được yêu cầu triển khai code core, SQL, workflow CI, nhãn cột, S1–S14 và soạn cả REPORT/REFLECTION. Bản viết này do AI soạn, không phải lời xác nhận rằng người học đã tự thực hiện hoặc hiểu toàn bộ. Kiểm bằng test công khai nguyên trạng, `run.py all`, `evaluate.py`, policy test OPA, DCC, các phép kiểm GX/MLflow và kiểm manifest frozen; bằng chứng nằm trong results/. Người nộp cần đọc lại và tự giải thích trước khi nộp. |
