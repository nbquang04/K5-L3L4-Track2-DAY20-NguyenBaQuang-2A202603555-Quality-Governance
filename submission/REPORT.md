# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Nguồn số liệu: `results/quality.json`, `results/integration.json`, `results/gate.json`.

Trên dữ liệu tích hợp, Q01 có 32/4.054 đơn vị lỗi và Q02 có 8/2.000, đều áp dụng HOLD; Q03 có 9/4.252 và Q04 có 27/4.252, đều áp dụng QUARANTINE. Q05 có 162/4.090 khóa trùng nên WARN; Q06 có 60/4.252 lần nhận ngoài cửa sổ nhưng tỷ lệ đạt vẫn vượt 95%, do đó action là PASS, còn thông báo nhận muộn của pipeline là WARN. Q05 và Q06 được cấu hình mức WARN để replay hoặc một tỷ lệ nhỏ nhận muộn không tự chặn toàn lô; nâng action khi FAIL lên HOLD sẽ làm cổng nghiêm hơn, nhưng chỉ đổi severity không thay action FAIL trong đặc tả. Gold đối soát theo cutoff, ngày, vùng và tiền tệ để chênh lệch trái dấu giữa các nhóm không triệt tiêu trong tổng lô. Ca O-1042 chứng minh Silver là 240.000 VND nhưng ứng viên là 480.000 VND, khiến tổng ứng viên 700.000 VND bị HOLD và giữ `gold-prev`; ứng viên đúng 460.000 VND được PUBLISH. Sau xử lý và phục hồi, tích hợp công bố 1.630 đơn, 358.429.000 VND trong 42 nhóm, với một lần chuyển con trỏ.

## R2 · Nguồn đối chứng

Nguồn số liệu: `results/quarantine.jsonl`, `data/integration/order_events.jsonl#L817`, `data/integration/payments_ledger.csv`.

Lần nhận `orders:0:816` của O-00141, source_seq 2, ghi amount_vnd 261.500 và status `paid`, còn ledger cùng khóa ghi 261.000 VND. Số tiền là số nguyên không âm và trạng thái nằm trong miền nên hàng qua Q04, nhưng Q01 phát hiện chênh 500 VND và ghi tham chiếu hàng nguồn trong quarantine. Validity kiểm miền và kiểu, còn accuracy kiểm giá trị có khớp nguồn đối chứng hay không; một giá trị hợp lệ vẫn có thể sai nghiệp vụ. Hệ thật cần ledger thanh toán đáng tin cậy với khóa, thời điểm đối soát, quy tắc điều chỉnh và người chịu trách nhiệm rõ ràng; không lấy chính bảng cần kiểm làm nguồn xác nhận cho nó.

## R3 · Hợp đồng và RACI

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`, `results/stretch/dcc_parity.json`.

Đổi `status` thành `order_status` được biểu diễn bằng REMOVE và ADD bắt buộc: bản minor bị `BREAKING_REQUIRES_MAJOR`, bản major chưa duyệt bị `MISSING_CONSUMER_APPROVAL`, còn major có đủ duyệt và fixture đạt nhận `MIGRATION_VERIFIED`. Đề xuất dùng 2.0.0 cho bước bỏ cột cũ; có thể phát hành cột mới song song trước đó bằng một thay đổi tương thích nếu thiết kế migration cho phép, rồi giữ hai cột trong hai chu kỳ phát hành như một giả định vận hành cần owner xác nhận. Mọi consumer bắt buộc trong ownership gồm `revenue_dashboard`, `cancel_training_set`, `orders_agent` phải duyệt đúng version và SHA-256 candidate, tránh dùng phê duyệt cũ cho nội dung mới. Dòng RACI theo registry có `orders_owner=A`, `orders_steward=R`, `platform_custodian=R`, `privacy_officer=C`, với đúng một A. DCC thực chạy trả breaking_exit 1 và ci_exit 0 cho cả ba ca: schema fixture đạt không chứng minh đã được consumer phê duyệt, vì vậy cổng core vẫn cần hai BLOCK và một PASS.

## R4 · Lineage và độ phủ

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run ID của `normalize_orders` trong ca deck là `7924f02e-8cad-5692-bb04-7b3993fccb16`, cũng được gắn vào `_ol_run_id` của hàng Silver. Đường tác động là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`. Coverage 2/3 nghĩa là thiếu cạnh nguồn tới Bronze: tác động từ source tới view chỉ là POSSIBLE_IMPACT, trong khi đường từ Bronze đã quan sát đầy đủ nên CONFIRMED_IMPACT. Muốn xác nhận từ nguồn cần cặp START/COMPLETE hợp lệ của `ingest_orders`, thuộc run của lô và có column lineage cho cạnh thiếu; ca full có 3/3 và xác nhận đường này. Khi Gold bị HOLD, job publish phát FAIL và không công bố output Gold, nên không tạo bằng chứng sai về dữ liệu chưa xuất bản.

## R5 · Quyền đọc và lưu giữ

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json`, `docs/LEGAL_NOTES.md`.

`req-01` được ALLOW_REGION ở NORTH và trả một hàng qua một SQL có tham số, còn `req-03` yêu cầu SOUTH bằng principal NORTH bị REGION_DENIED, trả rỗng và không chạy SQL; cả tám request đều có audit với reason. Corpus công khai quan sát được TP=78, FP=0, FN=0, precision=recall=1, nhưng điều này chỉ chứng minh trên corpus đó, không bao phủ tên người hay mọi định dạng PII. Nhãn restricted của họ tên, email, điện thoại và số định danh cùng projection giới hạn cột tiếp tục bảo vệ khi detector không nhận ra mẫu; view chỉ che email và span ghi chú, không chứng minh khử nhận dạng hoàn toàn vì mã đơn vẫn có thể nối với nguồn khác. Theo phạm vi bài và các trích dẫn trong [LEGAL_NOTES](../docs/LEGAL_NOTES.md), Luật 91/2025/QH15 Điều 2 khoản 1, 11 và Điều 3 khoản 2–4 đặt yêu cầu nhận diện, mục đích, bảo vệ và thời gian phù hợp; Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11 liệt kê các nhóm dữ liệu cần bảo vệ, còn Điều 9 khoản 2 điểm b–c yêu cầu chính sách lưu/xóa phù hợp. Đề xuất quarantine tối đa 30 ngày để đối soát và phát lại, xóa sớm khi hoàn thành mục đích; đây là đề xuất của lab cần owner và Legal chấp thuận, không phải thời hạn luật định chung. Hồ sơ vi phạm thuộc trường hợp Điều 29 có yêu cầu riêng tối thiểu năm năm sau khắc phục; Legal cần xác nhận phạm vi áp dụng, legal hold và cách đếm ngày DSAR trước vận hành thật.
