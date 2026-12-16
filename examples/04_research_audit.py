"""复核固定预算归档并在 MK01 改变 SA 关键邻域概率。"""

import argparse
from pathlib import Path

import pandas as pd

from smartsched.experiments import load_config, run_config, save_experiment, verify_archive
from smartsched.statistics import paired_comparisons


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=Path("scratch/research"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    print("独立验证通过", verify_archive(args.archive))
    runs = pd.read_csv(args.archive / "runs.csv")
    paired_comparisons(runs).to_csv(args.out / "paired.csv", index=False)
    base = runs[(runs.algorithm == "SA") & (runs.dataset == "mk01")].copy()
    config = load_config(args.archive / "config.json")
    if len(base) != len(config["seeds"]) or config["max_evaluations"] is None:
        raise ValueError("需要包含 MK01 和 SA 的固定评价次数实验")
    config["datasets"], config["algorithms"] = ["mk01"], ["SA"]
    config["input_sha256"] = {"mk01": config["input_sha256"]["mk01"]}
    config["name"] = "sa-sensitivity"
    params = config["parameters"]["SA"]
    config["parameters"] = {"SA": params}
    base["algorithm"] = f"SA p={params.get('critical_probability', 0.65)}"
    frames = [base]
    for probability in (0.0, 0.35, 1.0):
        params["critical_probability"] = probability
        output = run_config(config)
        directory = save_experiment(output, args.out / "experiments", name=f"sa-p{probability}")
        if verify_archive(directory) != len(base):
            raise RuntimeError(f"运行不完整，请检查 {directory}")
        frames.append(output.runs.assign(algorithm=f"SA p={probability}"))
    full = pd.concat(frames, ignore_index=True)
    print(full.groupby("algorithm").objective_value.agg(["count", "mean", "std", "min", "max"]))
    paired_comparisons(full).to_csv(args.out / "sensitivity.csv", index=False)


if __name__ == "__main__":
    main()
