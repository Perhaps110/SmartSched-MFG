"""复核仓库中的完整实验归档，按固定评价预算重放并比较排程。"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from smartsched.experiments import load_config, run_config, save_experiment, verify_archive  # noqa: E402


def check(folder: Path) -> dict[str, object]:
    record = {"archive": folder.name, "validated": verify_archive(folder)}
    config = load_config(folder / "config.json")
    if config["max_evaluations"] is None:
        return record

    output = run_config(config)
    with TemporaryDirectory() as tmp:
        record["rerun_checked"] = verify_archive(save_experiment(output, tmp))
    runs = pd.read_csv(folder / "runs.csv", dtype={"dataset": str}, keep_default_na=False)
    columns = ["dataset", "algorithm", "objective", "seed", "status", "evaluations", "objective_value"]
    record["mismatch_rows"] = [
        i for i, (a, b) in enumerate(zip(runs.to_dict("records"), output.runs.to_dict("records"), strict=True))
        if any(a[k] != b[k] for k in columns)
    ]
    with gzip.open(folder / "records.jsonl.gz", "rt", encoding="utf-8") as stream:
        record["same_schedules"] = sum(
            json.loads(line)["schedule"] == result["schedule"]
            for line, result in zip(stream, output.records, strict=True)
        )
    return record


def main() -> int:
    archives = sorted((ROOT / "reports/experiments").glob("*/records.jsonl.gz"))
    if not archives:
        raise FileNotFoundError("没有找到包含 records.jsonl.gz 的实验归档。")
    checks = [check(path.parent) for path in archives]
    print(json.dumps(checks, indent=2, ensure_ascii=False))
    return int(any(
        row.get("mismatch_rows") or row["same_schedules"] != row["validated"]
        or row["rerun_checked"] != row["validated"]
        for row in checks if "rerun_checked" in row
    ))


if __name__ == "__main__":
    sys.exit(main())
