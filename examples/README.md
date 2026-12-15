# Examples

Short runnable scripts that show the main interfaces:

| File | Purpose |
|---|---|
| `01_solve_case1.py` | Dispatch rules + CP-SAT + exhaustive check on case 1 |
| `02_benchmark_ft06.py` | CP-SAT, GA and TS on the public FT06 instance |
| `03_dynamic_breakdown.py` | Freeze + breakdown + urgent order rolling reschedule |
| `04_fair_experiment.py` | Small fixed-seed comparison with the experiment API |

Run from the repository root after `python -m pip install -e ".[dev]"`:

```bash
python examples/01_solve_case1.py
python examples/02_benchmark_ft06.py
python examples/03_dynamic_breakdown.py
python examples/04_fair_experiment.py
```

These scripts are smoke demonstrations, not the full benchmark report. The reported experiment is configured in `configs/experiment_report.json`.
