"""09 · 禁忌搜索（TS）最简教学版：以 3×3 案例 1 为例。

先看：全邻域（所有不同工件的位置交换）、禁忌表、特赦准则。
要掌握：在可允许的邻域里选最好移动（即使变差）、禁忌任期、历史最好解。
自己重写：禁忌表与特赦；再改成“相邻交换”邻域比较效果。
验证掌握：最终解可行、makespan≥10 且不劣于初始解；同种子复跑结果一致。
运行：python learning/09_tabu_search/09_tabu_jssp.py
"""

from __future__ import annotations

import random


OPS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
KNOWN_OPTIMUM = 10


def decode(sequence: tuple[int, ...]) -> int:
    next_op = {job: 0 for job in OPS}
    job_ready = {job: 0 for job in OPS}
    machine_ready = {"M1": 0, "M2": 0, "M3": 0}
    makespan = 0
    for job in sequence:
        machine, duration = OPS[job][next_op[job]]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        next_op[job] += 1
        job_ready[job] = end
        machine_ready[machine] = end
        makespan = max(makespan, end)
    return makespan


def random_sequence(rng: random.Random) -> tuple[int, ...]:
    labels = [job for job, route in OPS.items() for _ in route]
    rng.shuffle(labels)
    return tuple(labels)


def run_ts(
    seed: int = 42,
    iterations: int = 100,
    tenure: int = 5,
) -> tuple[int, tuple[int, ...], int, list[tuple[int, int]]]:
    """返回 (最好 makespan, 最好序列, 初始 makespan, 抽样历史)。"""
    rng = random.Random(seed)
    current = list(random_sequence(rng))
    current_value = decode(tuple(current))
    best = list(current)
    best_value = current_value
    initial_best = current_value
    tabu_until: dict[tuple[int, int], int] = {}
    history: list[tuple[int, int]] = []

    for iteration in range(1, iterations + 1):
        chosen_candidate: list[int] | None = None
        chosen_value: int | None = None
        chosen_pair: tuple[int, int] | None = None

        for left in range(len(current) - 1):
            for right in range(left + 1, len(current)):
                if current[left] == current[right]:
                    continue
                candidate = list(current)
                candidate[left], candidate[right] = candidate[right], candidate[left]
                candidate_value = decode(tuple(candidate))

                is_tabu = tabu_until.get((left, right), 0) > iteration
                aspirated = candidate_value < best_value
                if is_tabu and not aspirated:
                    continue

                if (
                    chosen_value is None
                    or candidate_value < chosen_value
                    or (
                        candidate_value == chosen_value
                        and chosen_pair is not None
                        and (left, right) < chosen_pair
                    )
                ):
                    chosen_candidate = candidate
                    chosen_value = candidate_value
                    chosen_pair = (left, right)

        if chosen_candidate is None or chosen_value is None or chosen_pair is None:
            break  # 没有可允许的移动（本小实例不会发生，但保留保护）

        current = chosen_candidate
        current_value = chosen_value
        # 反向移动在 tenure 轮内被禁止，除非命中特赦。
        tabu_until[chosen_pair] = iteration + tenure

        if current_value < best_value:
            best = list(current)
            best_value = current_value

        if iteration % 20 == 0:
            history.append((iteration, best_value))

    return best_value, tuple(best), initial_best, history


def main() -> None:
    best_value, best_sequence, initial_best, history = run_ts(seed=42)
    print("seed = 42, 初始 makespan =", initial_best)
    print("TS 最终最好 makespan =", best_value)
    print("最好序列 =", best_sequence)
    print("每 20 次迭代记录 (迭代, 最好值):", history)
    print("是否达到已知最优 10:", best_value == KNOWN_OPTIMUM)

    # 自检：可行编码、不劣于初始解、下界。
    assert sorted(best_sequence) == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert best_value >= KNOWN_OPTIMUM
    assert best_value <= initial_best

    # 同种子（初始序列相同、邻域枚举顺序固定）应可复现。
    again_value, again_sequence, _, _ = run_ts(seed=42)
    assert again_value == best_value
    assert again_sequence == best_sequence
    print("同种子复跑结果一致：通过")


if __name__ == "__main__":
    main()
