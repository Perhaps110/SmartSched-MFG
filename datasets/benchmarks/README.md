# Public benchmark instances

These files are **not** licensed under the MIT license that covers the SmartSched source code. They are redistributed under the upstream **CC-BY-SA-4.0** license.

## Source and attribution

- Upstream repository: [ScheduleOpt/benchmarks](https://github.com/ScheduleOpt/benchmarks)
- Upstream commit recorded in [manifest.json](manifest.json): `68e5de6ecf1627425f3e3cbf896341aa053c4846`
- Instance path: `jobshop/instances/json/` and `flexible-jobshop/instances/json/`
- Best-known / known optimum values: `jobshop/solutions/bks.json` and `flexible-jobshop/solutions/bks.json`
- License text and attribution: [LICENSE](LICENSE)

The raw JSON files are kept unchanged. The manifest adds provenance and reference metadata for SmartSched.

## Included instances

| Family | Names |
|---|---|
| JSSP | `ft06`, `ft10`, `ft20`, `la01`–`la05`, `ta01js`–`ta03js` |
| FJSP | `mk01`–`mk04` |

All selected entries in the upstream BKS file have equal lower and upper bounds and are marked `closed`; SmartSched therefore labels them `known_optimum`. If you add an instance whose lower and upper bounds differ, set `reference_type` to `best_known` instead. Do not call it “optimal” without evidence.

## Why not every JSPLIB instance is bundled?

SmartSched supports the classic JSPLIB/FJSPLIB text formats through `smartsched.benchmark.load_jsp_text` and `load_fjsplib_text`. The full JSPLIB archive is not included here because its repository did not expose a clear top-level license in the audited snapshot, and the project does not redistribute data whose terms have not been verified. Use the parsers for files you have independently verified and are allowed to use.

## Loading

```python
from smartsched.benchmark import load_benchmark

instance = load_benchmark("ft06")
print(instance.num_jobs, instance.num_operations)
```

The manifest also records source URLs, so an instance that is missing can be re-fetched from the documented upstream commit. Do not silently substitute a different commit or rewrite a benchmark.

## Verification already performed

The project's test suite checks, among other things:

- FT06 makespan 55 (known optimum 55);
- MK01 makespan 40 (known optimum 40);
- the benchmark JSON parsers preserve the number of jobs, machines and operations;
- the manifest records a license, source URL, commit and reference type for every bundled entry.

See `docs/verification_report.md` for the final test and coverage summary.
