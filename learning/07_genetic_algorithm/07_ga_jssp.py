"""07 · 遗传算法（GA）最简教学版：以 3×3 案例 1 为例。

先看：编码（工件号序列）、适应度（decode 的 makespan）、job_crossover、mutate。
要掌握：锦标赛选择、工件集交叉、交换变异、精英保留、固定随机种子。
自己重写：job_crossover()；再把变异换成“插入移动”。
验证掌握：最终解可行、makespan≥10 且不劣于初始种群；同种子复跑结果一致。
运行：python learning/07_genetic_algorithm/07_ga_jssp.py
"""

from __future__ import annotations

import random


OPS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
ALL_JOBS = tuple(OPS)
KNOWN_OPTIMUM = 10


def decode(sequence: tuple[int, ...]) -> int:
    """工件号序列 -> makespan。"""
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


def job_crossover(
    parent_a: tuple[int, ...],
    parent_b: tuple[int, ...],
    rng: random.Random,
) -> tuple[int, ...]:
    """工件集交叉：子代从 A 继承选中工件的所有位置，其余按 B 的顺序填充。"""
    chosen = {job for job in OPS if rng.random() < 0.5}
    if not chosen:
        chosen.add(rng.choice(ALL_JOBS))
    if len(chosen) == len(OPS):
        chosen.remove(rng.choice(sorted(chosen)))

    child: list[int | None] = [None] * len(parent_a)
    for position, label in enumerate(parent_a):
        if label in chosen:
            child[position] = label

    fill = iter(label for label in parent_b if label not in chosen)
    for position, value in enumerate(child):
        if value is None:
            child[position] = next(fill)

    assert all(value is not None for value in child)
    result = tuple(value for value in child if value is not None)
    assert sorted(result) == sorted(parent_a)
    return result


def mutate(
    sequence: tuple[int, ...], rng: random.Random, rate: float = 0.3
) -> tuple[int, ...]:
    """以 rate 概率交换两个不同工件的位置。"""
    if rng.random() >= rate:
        return sequence
    values = list(sequence)
    for _ in range(10):
        left, right = rng.sample(range(len(values)), 2)
        if values[left] != values[right]:
            values[left], values[right] = values[right], values[left]
            break
    return tuple(values)


def run_ga(
    seed: int = 42,
    population_size: int = 30,
    generations: int = 50,
) -> tuple[int, tuple[int, ...], int]:
    """返回 (最终最好 makespan, 最好序列, 初始种群最好 makespan)。"""
    assert population_size >= 2
    rng = random.Random(seed)
    cache: dict[tuple[int, ...], int] = {}

    def fitness(sequence: tuple[int, ...]) -> int:
        if sequence not in cache:
            cache[sequence] = decode(sequence)
        return cache[sequence]

    population = [random_sequence(rng) for _ in range(population_size)]
    values = [fitness(sequence) for sequence in population]
    initial_best = min(values)
    tournament_size = min(3, population_size)

    for _ in range(generations):
        # 精英保留：当前最好的 2 个个体直接进入下一代。
        order = sorted(range(population_size), key=lambda index: (values[index], index))
        new_population = [population[index] for index in order[:2]]
        new_values = [values[index] for index in order[:2]]

        while len(new_population) < population_size:
            parent_a = min(
                rng.sample(range(population_size), tournament_size),
                key=lambda index: values[index],
            )
            parent_b = min(
                rng.sample(range(population_size), tournament_size),
                key=lambda index: values[index],
            )
            child = job_crossover(population[parent_a], population[parent_b], rng)
            child = mutate(child, rng)
            new_population.append(child)
            new_values.append(fitness(child))

        population, values = new_population, new_values

    best_index = min(range(population_size), key=lambda index: values[index])
    return values[best_index], population[best_index], initial_best


def main() -> None:
    best_value, best_sequence, initial_best = run_ga(seed=42)
    print("seed = 42")
    print("初始种群最好 makespan =", initial_best)
    print("GA 最终最好 makespan =", best_value)
    print("最好序列 =", best_sequence)
    print("是否达到已知最优 10:", best_value == KNOWN_OPTIMUM)

    # 自检：可行编码、不劣于初始种群、下界。
    assert sorted(best_sequence) == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert best_value >= KNOWN_OPTIMUM
    assert best_value <= initial_best

    # 固定种子应可复现。
    again_value, again_sequence, _ = run_ga(seed=42)
    assert again_value == best_value
    assert again_sequence == best_sequence
    print("同种子复跑结果一致：通过")


if __name__ == "__main__":
    main()
