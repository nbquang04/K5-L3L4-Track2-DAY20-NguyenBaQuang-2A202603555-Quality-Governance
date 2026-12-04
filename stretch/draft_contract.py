import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    allowed = {"status", "amount_vnd", "currency"}
    samples = [{k: v for k, v in row.get("after", {}).items() if k in allowed}
               for row in read_jsonl(DATA / "integration/order_events.jsonl")[:50]]
    reply = draft([{"role": "system", "content": "Draft an ODCS 3.2.0 orders contract; review is mandatory before use."},
                   {"role": "user", "content": canonical(samples)}], out)
    text = reply.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    write_text(out / "draft.odcs.yaml", text)
    try:
        doc = yaml.safe_load(text)
        issues = review(doc, load_contract(CONTRACTS / "orders.odcs.yaml"), load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, KeyError, TypeError, IndexError, AttributeError):
        issues = ["INVALID_DRAFT"]
    write_json(out / "draft_review.json", {"issues": issues, "sample_count": len(samples)})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
