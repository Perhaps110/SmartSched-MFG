"""Deterministic chromosome move operators shared by local-search algorithms."""

from __future__ import annotations

import random
from typing import Any

from ..models import Instance, Objective
from .encoding import Encoding, FastEvaluator, flatten_operations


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


def _op_to_os_positions(encoding: Encoding, evaluator: FastEvaluator) -> list[int]:
    """Map each global operation index to its exact index in ``encoding.os``."""
    n_ops = evaluator.num_operations
    pos = [0] * n_ops
    occ = [0] * evaluator.num_jobs
    job_ops = evaluator.job_ops
    for os_idx, job_idx in enumerate(encoding.os):
        g_idx = job_ops[job_idx][occ[job_idx]]
        pos[g_idx] = os_idx
        occ[job_idx] += 1
    return pos


def extract_critical_path(
    evaluator: FastEvaluator,
    encoding: Encoding,
    objective: Objective = Objective.MAKESPAN,
    *,
    active: bool = True,
) -> tuple[list[int], list[list[int]], float]:
    """Trace a tight predecessor chain from an objective-selected terminal job.

    Under machine calendars the chain stops at a waiting gap. This traces a
    critical suffix for makespan. For additive objectives the choice of one
    terminal job is a neighbourhood heuristic, not a sensitivity certificate.

    Returns ``(critical_ops, blocks, objective_value)``, where ``critical_ops``
    is ordered from start to terminal operation and ``blocks`` groups consecutive
    critical operations processed on the same machine.
    """
    layout = evaluator.decode_detailed(encoding, active=active)
    obj_val = layout.objective_value(objective)
    if evaluator.num_operations == 0:
        return [], [], obj_val

    # Choose terminal job & its last operation based on objective
    best_job = 0
    best_score = -1.0
    for j_idx, ops in enumerate(evaluator.job_ops):
        if not ops:
            continue
        comp = layout.job_completions[j_idx]
        if objective == Objective.MAKESPAN:
            score = float(comp)
        elif objective == Objective.TOTAL_COMPLETION:
            score = float(comp)
        else:
            due = evaluator.job_due[j_idx]
            tardy = max(0, comp - due) if due is not None else 0
            prio = evaluator.job_priority[j_idx] if objective == Objective.WEIGHTED_TARDINESS else 1
            score = float(tardy * prio)
        if score > best_score:
            best_score = score
            best_job = j_idx

    if best_score <= 0 and objective in (Objective.TOTAL_TARDINESS, Objective.WEIGHTED_TARDINESS):
        # Fallback to makespan terminal if all jobs are on time
        best_job = max(
            range(evaluator.num_jobs),
            key=lambda j: layout.job_completions[j],
        )

    # Build machine predecessor lookup
    mach_pred: list[int] = [-1] * evaluator.num_operations
    for seq in layout.machine_sequences:
        for prev_op, curr_op in zip(seq, seq[1:]):
            mach_pred[curr_op] = prev_op

    # Trace backwards along tightest predecessor
    curr = evaluator.job_ops[best_job][-1]
    visited: set[int] = set()
    path_rev: list[int] = []
    starts = layout.starts
    ends = layout.ends
    op_job = evaluator.op_job
    op_seq = evaluator.op_seq_in_job
    job_ops = evaluator.job_ops
    setup_mat = evaluator.setup_matrix
    op_fam = evaluator.op_family
    has_setup = evaluator.has_setup

    while curr != -1 and curr not in visited:
        visited.add(curr)
        path_rev.append(curr)
        j_idx = op_job[curr]
        s_idx = op_seq[curr]
        j_pred = job_ops[j_idx][s_idx - 1] if s_idx > 0 else -1
        m_pred = mach_pred[curr]

        j_ready = ends[j_pred] if j_pred != -1 else evaluator.job_release[j_idx]
        if m_pred != -1:
            gap = setup_mat[op_fam[m_pred]][op_fam[curr]] if has_setup else 0
            m_ready = ends[m_pred] + gap
        else:
            m_idx = layout.machine_indices[curr]
            gap = setup_mat[evaluator.machine_init_family[m_idx]][op_fam[curr]] if has_setup else 0
            m_ready = evaluator.machine_avail_from[m_idx] + gap

        curr_start = starts[curr]
        # 停机、释放或设备日历造成等待时，松弛的前驱不属于这条紧链。
        if m_pred != -1 and m_ready == curr_start:
            curr = m_pred
        elif j_pred != -1 and j_ready == curr_start:
            curr = j_pred
        else:
            break

    critical_ops = list(reversed(path_rev))
    blocks: list[list[int]] = []
    for op in critical_ops:
        if not blocks or mach_pred[op] != blocks[-1][-1]:
            blocks.append([op])
        else:
            blocks[-1].append(op)
    return critical_ops, blocks, obj_val


def critical_neighbors(
    evaluator: FastEvaluator,
    encoding: Encoding,
    objective: Objective = Objective.MAKESPAN,
    *,
    max_moves: int = 120,
    active: bool = True,
) -> list[tuple[Encoding, tuple[Any, ...], tuple[Any, ...], str]]:
    """Generate N5/N6-inspired OS edits and FJSP reassignment moves.

    OS labels denote successive job occurrences. Insertion decoding may
    repair their machine order, so these moves are not the exact graph
    neighbourhoods of the classical job-shop literature.
    """
    critical_ops, blocks, _ = extract_critical_path(
        evaluator, encoding, objective, active=active
    )
    if not critical_ops:
        return []

    op_pos = _op_to_os_positions(encoding, evaluator)
    seen: set[Encoding] = {encoding}
    candidates: list[tuple[Encoding, tuple[Any, ...], tuple[Any, ...], str]] = []

    def _add_swap(u: int, v: int) -> None:
        if len(candidates) >= max_moves:
            return
        pu, pv = op_pos[u], op_pos[v]
        if pu == pv or encoding.os[pu] == encoding.os[pv]:
            return
        cand = swap_positions(encoding, pu, pv)
        if cand in seen:
            return
        seen.add(cand)
        key = ("cswap", min(u, v), max(u, v))
        candidates.append((cand, key, key, f"critical swap {u}<->{v}"))

    def _add_insert(src_op: int, dst_op: int) -> None:
        if len(candidates) >= max_moves:
            return
        ps, pd = op_pos[src_op], op_pos[dst_op]
        if ps == pd:
            return
        cand = insert_position(encoding, ps, pd)
        if cand in seen:
            return
        seen.add(cand)
        key = ("cins", src_op, dst_op)
        rev = ("cins", dst_op, src_op)
        candidates.append((cand, key, rev, f"critical insert {src_op}->{dst_op}"))

    num_blocks = len(blocks)
    for b_idx, block in enumerate(blocks):
        k = len(block)
        if k < 2:
            continue
        # N5 boundary swaps
        if b_idx > 0 or num_blocks == 1:
            _add_swap(block[0], block[1])
        if b_idx < num_blocks - 1 or num_blocks == 1:
            if k > 2 or b_idx == 0:
                _add_swap(block[-2], block[-1])
        # N6 block-internal shifts toward block boundaries
        if k >= 3:
            for inner in block[1:-1]:
                _add_insert(inner, block[0])
                _add_insert(inner, block[-1])
            _add_insert(block[-1], block[0])
            _add_insert(block[0], block[-1])

    # FJSP: reassign flexible operations on the critical path (and near-critical if needed)
    for op in critical_ops:
        if len(candidates) >= max_moves:
            break
        elig = evaluator.op_eligible[op]
        if len(elig) <= 1:
            continue
        curr_m = encoding.machines[op]
        for m_idx in elig:
            m_id = evaluator.machine_ids[m_idx]
            if m_id == curr_m:
                continue
            cand = change_machine(encoding, op, m_id)
            if cand in seen:
                continue
            seen.add(cand)
            key = ("machine", op, m_id)
            rev = ("machine", op, curr_m)
            candidates.append((cand, key, rev, f"critical op {op}: {curr_m}->{m_id}"))
            if len(candidates) >= max_moves:
                break

    return candidates


def guided_random_neighbor(
    evaluator: FastEvaluator,
    encoding: Encoding,
    rng: random.Random,
    objective: Objective = Objective.MAKESPAN,
    *,
    critical_probability: float = 0.65,
    machine_probability: float = 0.25,
) -> tuple[Encoding, dict[str, Any]]:
    """Sample a critical-path move with probability ``critical_probability``, else random."""
    if rng.random() < critical_probability:
        cands = critical_neighbors(evaluator, encoding, objective, max_moves=60)
        if cands:
            chosen, key, _, desc = rng.choice(cands)
            return chosen, {"kind": "critical", "key": key, "description": desc}
    return random_neighbor(
        evaluator.instance, encoding, rng, machine_probability=machine_probability
    )
