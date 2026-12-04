"""S11: lineage cấp orchestrator. Mô phỏng sự kiện mà provider OpenLineage của Airflow 3 phát ra.

Một DAG run có job tên dag_id, jobType DAG. Mỗi task có job tên "{dag_id}.{task_id}", jobType TASK,
và facet parent trỏ về DAG run (root cũng là DAG run). Nhờ đó Marquez/DataHub nối task với DAG.
Hằng số và hàm kiểm nằm ở stretch/ol_facets.py; runId dùng lib.clock.run_id(batch, job).
"""


def dag_run_events(dag_id: str, logical_date: str, tasks: list, failed_task: str | None = None) -> list:
    """Nhận dag_id, logical_date UTC dạng "...Z", danh sách task theo thứ tự chạy
    [{"task_id", "inputs": [tên dataset], "outputs": [tên dataset]}] và task lỗi (nếu có).
    Trả danh sách RunEvent 2-0-2 theo thứ tự thời gian:
    DAG START, rồi mỗi task START và COMPLETE (task lỗi phát FAIL, các task sau không chạy),
    cuối cùng DAG COMPLETE hoặc FAIL.

    Quy ước:
    - batch = "{dag_id}/{logical_date}"; runId = run_id(batch, tên job).
    - eventTime = logical_date + i giây, i là chỉ số sự kiện trong danh sách (0, 1, 2, ...).
    - job.facets.jobType: processingType "BATCH", integration "AIRFLOW", jobType "DAG" hoặc "TASK".
    - Sự kiện task có run.facets.parent: run.runId và job của DAG, root cũng trỏ về DAG run.
    - Dataset dùng namespace NAMESPACE, facets rỗng. Sự kiện DAG không có inputs/outputs.
    Mọi facet có _producer = PRODUCER và _schemaURL đúng phiên bản. validate_full phải qua.

    Khi bị kẹt, xem docs/STRETCH.md mục S11 và tài liệu Airflow OpenLineage "Job hierarchy".
    """
    from datetime import timedelta
    from lib.clock import parse_utc, run_id
    from lib.runevent import dataset, to_wire
    from lib.types import DatasetRef, RunContext
    from stretch.ol_facets import NAMESPACE, PRODUCER, PARENT_SCHEMA, JOB_TYPE_SCHEMA
    start = parse_utc(logical_date)
    batch = f"{dag_id}/{logical_date}"
    dag_run = run_id(batch, dag_id)
    parent = {"_producer": PRODUCER, "_schemaURL": PARENT_SCHEMA,
              "run": {"runId": dag_run}, "job": {"namespace": NAMESPACE, "name": dag_id},
              "root": {"run": {"runId": dag_run}, "job": {"namespace": NAMESPACE, "name": dag_id}}}
    events = []
    def emit(job, state, task=None):
        context = RunContext(run_id(batch, job), job, start + timedelta(seconds=len(events)))
        inputs = [dataset(DatasetRef(NAMESPACE, name)) for name in task["inputs"]] if task else []
        outputs = [dataset(DatasetRef(NAMESPACE, name)) for name in task["outputs"]] if task and state == "COMPLETE" else []
        event = to_wire(context, state, inputs, outputs)
        event["job"]["facets"]["jobType"] = {"_producer": PRODUCER, "_schemaURL": JOB_TYPE_SCHEMA,
            "processingType": "BATCH", "integration": "AIRFLOW", "jobType": "TASK" if task else "DAG"}
        if task:
            event["run"]["facets"]["parent"] = parent
        events.append(event)
    emit(dag_id, "START")
    failed = False
    for task in tasks:
        job = f"{dag_id}.{task['task_id']}"
        emit(job, "START", task)
        failed = task["task_id"] == failed_task
        emit(job, "FAIL" if failed else "COMPLETE", task)
        if failed:
            break
    emit(dag_id, "FAIL" if failed else "COMPLETE")
    return events


def derive_task_graph(events: list) -> list:
    """Nhận danh sách sự kiện do dag_run_events tạo.
    Chỉ xét sự kiện COMPLETE của task (có facet parent). Một cạnh nối task A → task B khi một output
    của A là input của B và cả hai cùng DAG run. Trả [{"upstream", "downstream", "dataset"}]
    với upstream/downstream là tên job, sắp theo (upstream, downstream, dataset).
    """
    completed = [e for e in events if e["eventType"] == "COMPLETE" and "parent" in e["run"].get("facets", {})]
    edges = set()
    for upstream in completed:
        for downstream in completed:
            if upstream["job"] == downstream["job"]:
                continue
            if upstream["run"]["facets"]["parent"]["run"]["runId"] != downstream["run"]["facets"]["parent"]["run"]["runId"]:
                continue
            outputs = {(d["namespace"], d["name"]) for d in upstream["outputs"]}
            inputs = {(d["namespace"], d["name"]) for d in downstream["inputs"]}
            for namespace, name in outputs & inputs:
                edges.add((upstream["job"]["name"], downstream["job"]["name"], name))
    return [dict(upstream=a, downstream=b, dataset=d) for a, b, d in sorted(edges)]
