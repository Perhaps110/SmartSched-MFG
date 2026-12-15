"""Deterministic chromosome move operators shared by local-search algorithms."""

from __future__ import annotations

import random
from typing import Any

from ..models import Instance
from .encoding import Encoding, flatten_operations


def swap_positions(encoding: Encoding, left: int, right: int) -> Encoding:
    if left == right:
        return encoding
    labels = list(encoding.os)
    labels[left], labels[right] = labels[right], labels[left]
    return Encoding(os=tuple(labels), machines=encoding.machines)


def insert_position(encoding: Encoding, source: int, target: int) -> Encoding:
    if source == target:
        return encoding
    labels = list(encoding.os)
    label = labels.pop(source)
    labels.insert(target, label)
    return Encoding(os=tuple(labels), machines=encoding.machines)


def change_machine(encoding: Encoding, operation_index: int, machine_id: str) -> Encoding:
    machines = list(encoding.machines)
    machines[operation_index] = machine_id
    return Encoding(os=encoding.os, machines=tuple(machines))


def flexible_operation_indices(instance: Instance) -> list[int]:
    return [
        index
        for index, operation in enumerate(flatten_operations(instance))
        if len(operation.eligible_machines) > 1
    ]


def random_neighbor(
    instance: Instance,
    encoding: Encoding,
    rng: random.Random,
    *,
    machine_probability: float = 0.2,
) -> tuple[Encoding, dict[str, Any]]:
    """Pick one OS or machine move uniformly from the supported move classes."""
    flexible = flexible_operation_indices(instance)
    use_machine = bool(flexible) and rng.random() < machine_probability
    length = len(encoding.os)
    if use_machine:
        index = rng.choice(flexible)
        operation = flatten_operations(instance)[index]
        current = encoding.machines[index]
        alternatives = [
            machine for machine in operation.eligible_machines if machine != current
        ]
        target = rng.choice(alternatives)
        return change_machine(encoding, index, target), {
            "kind": "machine",
            "operation_index": index,
            "from_machine": current,
            "to_machine": target,
        }
    if length < 2:
        return encoding, {"kind": "noop"}
    if rng.random() < 0.5:
        left = rng.randrange(length)
        choices = [index for index in range(length) if encoding.os[index] != encoding.os[left]]
        if choices:
            right = rng.choice(choices)
            return swap_positions(encoding, left, right), {
                "kind": "swap",
                "left": left,
                "right": right,
            }
    source = rng.randrange(length)
    target = rng.randrange(length)
    if source == target:
        target = (target + 1) % length
    return insert_position(encoding, source, target), {
        "kind": "insert",
        "source": source,
        "target": target,
    }
