from __future__ import annotations

import random

import pytest

from smartsched.exceptions import EncodingError
from smartsched.models import Objective
from smartsched.scheduling.encoding import (
    Encoding,
    best_dispatch_encoding,
    decode,
    dispatch_encoding,
    find_start,
    flatten_operations,
    random_encoding,
    validate_encoding,
)
from smartsched.validator import validate_schedule


def test_dispatch_rules_are_feasible_and_deterministic(case2) -> None:
    for rule in ("FCFS", "SPT", "LPT", "EDD", "MWKR"):
        first = dispatch_encoding(case2, rule)
        second = dispatch_encoding(case2, rule)
        assert first == second
        assert validate_schedule(case2, decode(case2, first)).is_feasible


def test_case1_dispatch_and_best_start(case1) -> None:
    assert decode(case1, dispatch_encoding(case1, "MWKR")).makespan == 10
    encoding, value = best_dispatch_encoding(case1, Objective.MAKESPAN)
    assert value == 10
    assert validate_schedule(case1, decode(case1, encoding)).is_feasible


def test_encoding_rejects_corruption(case1) -> None:
    valid = dispatch_encoding(case1, "MWKR")
    with pytest.raises(EncodingError):
        validate_encoding(case1, Encoding(valid.os[:-1], valid.machines))
    bad_counts = list(valid.os)
    bad_counts[0], bad_counts[1] = bad_counts[1], bad_counts[0]
    with pytest.raises(EncodingError):
        validate_encoding(
            case1,
            Encoding(tuple([0] * 9), valid.machines),
        )
    bad_machines = list(valid.machines)
    bad_machines[0] = "NOT_A_MACHINE"
    with pytest.raises(EncodingError):
        validate_encoding(case1, Encoding(valid.os, tuple(bad_machines)))


def test_decode_respects_availability_and_setup(case2) -> None:
    rng = random.Random(4)
    for _ in range(15):
        encoding = random_encoding(case2, rng)
        schedule = decode(case2, encoding)
        assert validate_schedule(case2, schedule).is_feasible


def test_random_encoding_is_seed_reproducible(case2) -> None:
    assert random_encoding(case2, random.Random(7)) == random_encoding(
        case2, random.Random(7)
    )


def test_find_start_skips_unavailable_windows() -> None:
    assert find_start(2, 3, [(5, 7)]) == 2
    assert find_start(4, 3, [(5, 7)]) == 7
    assert find_start(6, 2, [(0, 2), (5, 8)]) == 8
    assert find_start(7, 1, [(5, 8)]) == 8


def test_canonical_flattening(case1) -> None:
    operations = flatten_operations(case1)
    assert len(operations) == 9
    assert operations[0].id == "J1-00"
    assert operations[-1].id == "J3-02"
