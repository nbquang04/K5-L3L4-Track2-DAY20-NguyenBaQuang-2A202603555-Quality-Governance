# Phần mở rộng

Đã triển khai S1–S14. Cách kiểm và tính điểm ở [STRETCH](../docs/STRETCH.md).

Core dùng dữ liệu tổng hợp và LLM mock. S1 chạy GX Checkpoint thật, S2 gọi datacontract-cli 1.2.12
trong môi trường riêng qua uv, S3 dùng OPA 1.23.0, S4 gửi sự kiện tới Marquez cục bộ.
S11 mô phỏng giao thức sự kiện DAG/task của Airflow, không khẳng định đã chạy Airflow thật.
S12 đã kiểm round-trip MLflow với SQLite; S13 xuất text Prometheus và có hàm push tùy chọn.
S14 áp dụng quy tắc của fixture, không thay thế việc xác nhận chính sách vận hành với Legal.

Trên Windows, gọi Python trong `.venv/Scripts/python.exe`. Cài môi trường và chạy lại:

```powershell
python -m uv sync --locked --extra gx --extra obs
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force .work | Out-Null
$env:PYTEST_ADDOPTS = '--basetemp=.work/pytest-local'
$env:LAB_OPA_BIN = (Resolve-Path .work/tools/opa.exe).Path
.work/tools/opa.exe test policy/
.venv/Scripts/python.exe run.py all
.venv/Scripts/python.exe stretch/dcc_parity.py
.venv/Scripts/python.exe stretch/draft_contract.py
.venv/Scripts/python.exe stretch/erasure.py
.venv/Scripts/python.exe run.py up
.venv/Scripts/python.exe stretch/replay_lineage.py
.venv/Scripts/python.exe -m pytest -q --junitxml=results/stretch/public-tests.xml
.venv/Scripts/python.exe run.py down
.venv/Scripts/python.exe run.py preflight
.venv/Scripts/python.exe evaluate.py
.venv/Scripts/python.exe run.py submit-check
.venv/Scripts/python.exe -m labkit
```

OPA là công cụ cục bộ trong `.work/tools/`, không đưa binary vào Git. Khi tải lại, chọn artifact
Windows amd64 của bản 1.23.0 và kiểm SHA-256 với checksum của chính bản phát hành.
Không sửa lock hoặc cài DCC vào venv của core: adapter DCC dùng DuckDB riêng và đọc file tạm
có storage compatibility v1.4.0. Các mã thoát CLI và JUnit được ghi thật, không suy ra từ kết luận core.
Nếu không chạy Marquez, dùng `-m 'not docker'` và ghi rõ chưa kiểm S4.

| Mã | Lệnh hoặc điểm vào | Bằng chứng |
|---|---|---|
| S1 | `uv sync --locked --extra gx`, sau đó `python -m pytest tests/stretch/test_s1_gx.py` | GX Checkpoint so với Q03–Q05 |
| S2 | `python stretch/dcc_parity.py` | `results/stretch/dcc_parity.json` và ba tệp JUnit |
| S3 | `opa test policy/`, sau đó `python -m pytest tests/stretch/test_s3_opa_parity.py` | Quyết định Rego khớp PDP Python |
| S4 | `python run.py up`, `python stretch/replay_lineage.py`, `python run.py down` | `results/stretch/marquez_jobs.json` |
| S5 | `python stretch/draft_contract.py` | Báo cáo bốn lỗi và log chi phí chế độ mock |
| S6 | `volume.volume_check`, `freshness_check`, `baseline_band`, `distribution_check`, `slo_check` | Năm tín hiệu quan sát Ch5: volume, freshness, dải nền, phân phối và SLO |
| S7 | `training_gate.check_training` | ID feature đến sau giờ dự báo và đơn trùng split |
| S8 | `python stretch/erasure.py` | Kế hoạch xoá theo tài sản dẫn xuất |
| S9 | `unit_drift.classify_unit_change`, `unit_drift.unit_drift_check` | Đổi đơn vị major và tỷ lệ trung vị |
| S10 | `escalation.validate_raci`, `escalation.escalation_decision` | Một A, người quyết định và hạn phản hồi |
| S11 | `orchestrated_lineage.dag_run_events`, `derive_task_graph` | Sự kiện DAG/task có ParentRunFacet và đồ thị task |
| S12 | `training_lineage.training_run_record`, `training_event`, `log_to_mlflow` | Tag `lineage.*`, dataset input và facet `mlflow` |
| S13 | `quality_metrics.render_metrics`, `push_metrics` | Text exposition Prometheus, tùy chọn Pushgateway |
| S14 | `retention.contract_retention_days`, `retention_plan`, `dsar_deadlines` | Kế hoạch retention và hạn DSAR |

`ol_facets.py` là helper có sẵn để kiểm facet parent và jobType theo schema đã vendor.
