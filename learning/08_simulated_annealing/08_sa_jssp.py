"""08 · 模拟退火（SA）最简教学版：以 3×3 案例 1 为例。

先看：邻域（交换两个不同工件的位置）、Metropolis 接受准则、降温循环。
要掌握：以概率 exp(-delta/T) 接受变差解、温度的作用、记录历史最好解。
自己重写：接受准则与降温循环；再试试插入移动作为邻域。
验证掌握：最终解可行、makespan≥10 且不劣于初始解；同种子复跑结果一致。
运行：python learning/08_simulated_annealing/08_sa_jssp.py
"""

from __future__ import annotations

import math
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


def run_sa(
    seed: int = 42,
    iterations: int = 1500,
    initial_temperature: float = 5.0,
    cooling: float = 0.995,
) -> tuple[int, tuple[int, ...], int, list[tuple[int, int, float]]]:
    """返回 (最好 makespan, 最好序列, 初始 makespan, 抽样的历史记录)。"""
    assert 0 < cooling < 1
    rng = random.Random(seed)
    current = list(random_sequence(rng))
    current_value = decode(tuple(current))
    best = list(current)
    best_value = current_value
    initial_best = current_value
    temperature = initial_temperature
    history: list[tuple[int, int, float]] = []

    for iteration in range(1, iterations + 1):
        left, right = rng.sample(range(len(current)), 2)
        if current[left] == current[right]:
            temperature *= cooling
            continue

        candidate = list(current)
        candidate[left], candidate[right] = candidate[right], candidate[left]
        candidate_value = decode(tuple(candidate))
        delta = candidate_value - current_value

        # delta <= 0：一定接受；否则以 exp(-delta/T) 的概率接受。
        accept = delta <= 0
        if not accept:
            accept = rng.random() < math.exp(-delta / temperature)
        if accept:
            current = candidate
            current_value = candidate_value
            if current_value < best_value:
                best = list(current)
                best_value = current_value

        temperature *= cooling
        if iteration % 300 == 0:
            history.append((iteration, best_value, round(temperature, 6)))

    return best_value, tuple(best), initial_best, history


def main() -> None:
    best_value, best_sequence, initial_best, history = run_sa(seed=42)
    print("seed = 42, 初始 makespan =", initial_best)
    print("SA 最终最好 makespan =", best_value)
    print("最好序列 =", best_sequence)
    print("每 300 次迭代记录 (迭代, 最好值, 温度):")
    for item in history:
        print(" ", item)
    print("是否达到已知最优 10:", best_value == KNOWN_OPTIMUM)

    # 自检：可行编码、不劣于初始解、下界。
    assert sorted(best_sequence) == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert best_value >= KNOWN_OPTIMUM
    assert best_value <= initial_best

    # 固定种子应可复现。
    again_value, again_sequence, _, _ = run_sa(seed=42)
    assert again_value == best_value
    assert again_sequence == best_sequence
    print("同种子复跑结果一致：通过")


if __name__ == "__main__":
    main()
