"""按实例配对的随机实验统计，以及二维最小化前沿的质量指标。"""
from __future__ import annotations

from itertools import combinations
from typing import Sequence

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import friedmanchisquare, rankdata, wilcoxon


def paired_comparisons(runs: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """以同一实例中的种子为区组。每个实例单独做 Holm 校正，不跨实例推断。"""
    if runs.empty or not runs.validation_status.eq("passed").all():
        raise ValueError("需要非空、完整验证的记录")
    if not runs.status.isin(["optimal", "feasible"]).all() or runs.objective.nunique() != 1:
        raise ValueError("必须为同一目标的成功记录")
    rng = np.random.default_rng(seed)
    rows = []
    for dataset, group in runs.groupby("dataset"):
        matrix = group.pivot(index="seed", columns="algorithm", values="objective_value")
        if min(matrix.shape) < 2 or not np.isfinite(matrix.to_numpy()).all():
            raise ValueError("每个实例至少需要两个种子、两种算法及完整配对")
        if "evaluations" in group and group.evaluations.nunique(dropna=False) != 1:
            raise ValueError("函数评价预算不同")
        omnibus = None
        if matrix.shape[1] >= 3:
            omnibus = (1.0 if (matrix.nunique(axis=1) == 1).all()
                       else float(friedmanchisquare(*matrix.to_numpy().T).pvalue))
        pairs = []
        for a, b in combinations(matrix.columns, 2):
            d = (matrix[a] - matrix[b]).to_numpy(dtype=float)
            nz = d[d != 0]
            ranks = rankdata(abs(nz))
            effect = float(ranks @ np.sign(nz) / ranks.sum()) if len(nz) else 0.0
            p = float(wilcoxon(nz, alternative="two-sided").pvalue) if len(nz) else 1.0
            ci = np.percentile(rng.choice(d, (5000, len(d))).mean(axis=1), [2.5, 97.5])
            pairs.append(dict(dataset=dataset, a=a, b=b, n=len(d), mean_a_minus_b=d.mean(),
                              ci_low=ci[0], ci_high=ci[1], rank_biserial=effect,
                              p_raw=p, friedman_p=omnibus))
        adjusted = 0.0
        for k, pair in enumerate(sorted(pairs, key=lambda item: item["p_raw"])):
            adjusted = max(adjusted, min(1.0, pair["p_raw"] * (len(pairs) - k)))
            pair["p_holm"] = adjusted
        rows.extend(pairs)
    return pd.DataFrame(rows)


def _points(values: Sequence[Sequence[float]]) -> np.ndarray:
    points = np.asarray(values, dtype=float)
    if (points.ndim != 2 or points.shape[1] != 2 or not len(points)
            or not np.isfinite(points).all()):
        raise ValueError("需要非空、有限的二维目标向量")
    return points


def hypervolume_2d(front: Sequence[Sequence[float]], reference: Sequence[float]) -> float:
    """计算二维最小化前沿相对公共劣参考点的覆盖面积，越大越好。"""
    points = _points(front)
    x_max, y = _points([reference])[0]
    if (points > [x_max, y]).any():
        raise ValueError("参考点不能优于任何样本的任一坐标")
    area = 0.0
    for x, new_y in sorted(map(tuple, points)):
        if new_y < y:
            area += (x_max - x) * (y - new_y)
            y = new_y
    return float(area)


def igd(front: Sequence[Sequence[float]], reference: Sequence[Sequence[float]]) -> float:
    """从参考前沿各点到候选前沿最近点的平均欧氏距离，越小越好。"""
    return float(cdist(_points(reference), _points(front)).min(axis=1).mean())
