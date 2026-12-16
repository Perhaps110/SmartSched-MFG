# AGENTS.md — SmartSched MFG maintenance guide

## Scope

This repository is a local-first research/teaching project. Do not push to a remote, create releases, change licenses, buy services or use paid APIs without explicit user approval.

## Read first

1. [`PROGRESS.md`](docs/project/PROGRESS.md) — current verified state and next steps.
2. [`TASKS.md`](docs/project/TASKS.md) — completed/open work.
3. `ARCHITECTURE.md` — module boundaries and constraint semantics.
4. [`PLAN.md`](docs/project/PLAN.md) — design decisions and phase history.
5. `docs/research.md` — licenses, upstream projects and benchmark sources.

## Non-negotiable rules

- **Do not fabricate results.** Every number must be reproducible from a command and raw record.
- **Do not call a heuristic optimum.** Use `optimal` only when the solver proved it.
- **Do not expose unsupported constraints in the UI.** Algorithms declare `capabilities`; the runner refuses unsupported instances.
- **Do not silently drop failures.** Experiments record errors instead of deleting them.
- **Keep algorithm results independent of validation logic.** Run `tests/test_validator.py` when changing scheduling or dynamic logic.
- **Maintain dataset licensing.** Benchmark files are CC-BY-SA-4.0, code is MIT. Do not relabel data as MIT or remove `NOTICE`.
- **Avoid fake identities/links.** No invented authors, affiliations, users, stars, papers or repository URLs.
- **Do not add paid APIs or network dependencies to the core.** The app is expected to run locally.
- **Do not hide changes that invalidate results.** If the model, budget, data or constraints change, regenerate experiments, screenshots and reports.

## Commands

```bash
python -m pytest -q
python -m pytest --cov=smartsched --cov-report=term-missing
python -m ruff check smartsched tests examples app.py
python -m smartsched solve --instance case1 --algorithm CP-SAT --time-limit 5
python -m streamlit run app.py
python -m smartsched experiment --config configs/experiment_smoke.json --output reports/experiments
```

Current environment: Python 3.12, OR-Tools 9.15.6755. The project requires Python >=3.10.

## Where things live

- Models and constraints: `smartsched/models.py`
- Metrics: `smartsched/metrics.py`
- Independent validation: `smartsched/validator.py`
- Encoding/decoding: `smartsched/scheduling/encoding.py`
- Solver interface/registry: `smartsched/scheduling/base.py`, `registry.py`
- Algorithm implementations: `smartsched/scheduling/{dispatch,cpsat,ga,sa,ts,hybrid,nsga2}.py`
- Dynamic policy: `smartsched/dynamic.py`
- Benchmark loading: `smartsched/benchmark.py`
- Data formats: `smartsched/dataio.py`
- Experiments: `smartsched/experiments.py`
- CLI: `smartsched/cli.py`
- UI pages: `smartsched/web/views/`
- Figures: `smartsched/visualization.py`
- Docs: `docs/`; practice code: `learning/`
- Raw evidence: `reports/`, `screenshots/`

## Changing an algorithm

1. Read the current class and its tests.
2. Define the exact constraint support and result semantics.
3. Implement `solve(instance, *, objective, time_limit, seed, **parameters) -> SolveResult` for single-objective algorithms.
4. Fill `SolveResult.metrics` with computed metrics, `status` conservatively.
5. Add tests: feasible, invalid, determinism (when applicable), objectives, constraints, budget effects.
6. Update registry, docs support matrix, `CHANGELOG.md`, and (only if it should be interactive) UI parameter definitions.
7. Verify with the independent validator. Do not compare a solution without it.

NSGA-II is a special case: it does not subclass `BaseScheduler`, uses `objectives` and returns `NSGAResult`. Keep it out of single-objective experiment/CLI paths.

## Changing UI

- Durable configuration lives in `st.session_state["config"]`. Do not put algorithm/objective settings back in transient widget keys; leaving a page clears widget-only keys.
- UI must not import algorithm internals to fake results.
- Keep the restrained industrial style: light paper background, dark sidebar, thin lines, tables, no large gradients/glass effects.
- Update or regenerate screenshots when layout or data changes.
- UI pages read docs from the repository root; if the app is installed without docs, the learning page must fail gracefully.

## Tests and evidence

- Do not delete failing tests to make a build pass.
- After changing counts/core coverage, update `docs/verification_report.md` and `README*`.
- The current verified local state is in [`PROGRESS.md`](docs/project/PROGRESS.md).
- Browser screenshots must come from the running app; no mockups or third-party screenshots.

## Known limits

- Dynamic page is tied to built-in case 3 and is non-preemptive.
- No energy/carbon, workers, multi-factory, digital twin, RL/GNN or cloud-manufacturing implementations.
- CSV loses setup matrix/downtime; use JSON/Excel.
- No database/authentication; no production claims.

## If context ends

Record in [`PROGRESS.md`](docs/project/PROGRESS.md):

- what was completed and verified;
- exact commands and result files;
- what failed and why;
- what remains next;
- any uncommitted changes.
