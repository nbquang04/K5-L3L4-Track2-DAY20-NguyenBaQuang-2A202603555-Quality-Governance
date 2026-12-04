from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import pandas as pd
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="orders")
    asset = source.add_dataframe_asset(name="receipts")
    batch = asset.add_batch_definition_whole_dataframe("all")
    frame = pd.DataFrame(rows, columns=["order_id", "source_seq", "customer_id", "amount_vnd", "status"])
    frame["customer_present"] = [isinstance(r.get("customer_id"), str) and bool(r["customer_id"].strip()) for r in rows]
    frame["amount_valid"] = [type(r.get("amount_vnd")) is int and 0 <= r["amount_vnd"] < 2**63 for r in rows]
    suite = context.suites.add(gx.ExpectationSuite(name="quality"))
    for column in ("customer_present", "amount_valid"):
        suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column=column, value_set=[True]))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="status"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)))
    suite.add_expectation(gx.expectations.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"], ignore_row_if="never"))
    validation = context.validation_definitions.add(gx.ValidationDefinition(name="orders", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(gx.Checkpoint(name="quality", validation_definitions=[validation]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
