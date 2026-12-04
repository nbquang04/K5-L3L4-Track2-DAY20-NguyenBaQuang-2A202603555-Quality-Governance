import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    binary = os.environ.get("LAB_DCC_BIN") or shutil.which("datacontract")
    uv = shutil.which("uv") or str(Path(sys.base_prefix) / "Scripts/uv.exe")
    if binary:
        command = [binary]
    elif Path(uv).is_file():
        command = [uv, "tool", "run", "--python", "3.12", "--from",
                   "datacontract-cli[duckdb]==1.2.12", "datacontract"]
    else:
        raise RuntimeError("Install uv or datacontract-cli 1.2.12; optionally set LAB_DCC_BIN")
    core = ci_matrix(out / "core")
    results = []
    with TemporaryDirectory(dir=ROOT / ".work") as temp:
        work = Path(temp)
        base = CONTRACTS / "orders.odcs.yaml"
        rows = read_jsonl(FIXTURES / "cp3/orders_v2.jsonl")
        for name, proposed in (("minor_rename", "minor_rename.odcs.yaml"),
                               ("major_unapproved", "major.odcs.yaml"),
                               ("major_approved", "major.odcs.yaml")):
            database = work / f"{name}.duckdb"
            document = read_yaml(FIXTURES / "cp3" / proposed)
            columns = document["schema"][0]["properties"]
            with duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0"}) as con:
                types = {"string": "VARCHAR", "integer": "INTEGER", "bigint": "BIGINT"}
                fields = ", ".join('"' + col["name"] + '" ' + types[col["logicalType"]] for col in columns)
                con.execute(f"CREATE TABLE orders ({fields})")
                con.executemany("INSERT INTO orders VALUES (" + ",".join("?" for _ in columns) + ")",
                                [[row.get(col["name"]) for col in columns] for row in rows])
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": database.as_posix()}]
            candidate = work / f"{name}.yaml"
            candidate.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            env = dict(os.environ, PYTHONUTF8="1", NO_COLOR="1", DO_NOT_TRACK="1")
            breaking = subprocess.run(command + ["breaking", str(base), str(candidate)],
                                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)
            junit = out / f"{name}.xml"
            ci = subprocess.run(command + ["ci", str(candidate), "--server", "lab", "--json-schema",
                                str(SCHEMAS / "odcs-3.2.0.json"), "--output-format", "junit", "--output", str(junit)],
                                capture_output=True, text=True, encoding="utf-8", env=env, timeout=180)
            (out / f"{name}.log").write_text(breaking.stdout + breaking.stderr + ci.stdout + ci.stderr, encoding="utf-8")
            results.append({"case": name, "core": core[name].decision,
                            "breaking_exit": breaking.returncode, "ci_exit": ci.returncode,
                            "junit": junit.name})
    write_json(out / "dcc_parity.json", {"cases": results,
        "explanation": "DCC checks structural compatibility and fixture schema. Consumer approval, candidate digest and migration authorization are enforced separately by the core gate."})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
