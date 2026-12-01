"""The allocation rule as a pure function: no database, fully deterministic."""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.services.matching import Candidate, order_candidates, plan_allocations

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
RS = 100  # paise per rupee


def candidate(name: str, available: int, *, cap: int = 10**12, joined: int | None = None,
              created: int = 0) -> Candidate:
    return Candidate(
        investor_profile_id=uuid.uuid5(uuid.NAMESPACE_DNS, name),
        available_paise=available * RS,
        cap_remaining_paise=cap * RS if cap < 10**12 else cap,
        joined_loan_at=T0 + timedelta(minutes=joined) if joined is not None else None,
        profile_created_at=T0 + timedelta(days=created),
    )


def amounts(plan, *names) -> list[int]:
    by_id = {p.investor_profile_id: p.amount_paise // RS for p in plan}
    return [by_id.get(uuid.uuid5(uuid.NAMESPACE_DNS, n), 0) for n in names]


def test_example_from_the_project_brief():
    """Rs 1,00,000 requested; A has 40,000, B 35,000, C 50,000 and they joined in that order."""
    plan = plan_allocations(
        1_00_000 * RS,
        [candidate("A", 40_000, joined=1), candidate("B", 35_000, joined=2), candidate("C", 50_000, joined=3)],
    )
    assert amounts(plan, "A", "B", "C") == [40_000, 35_000, 25_000]
    assert sum(p.amount_paise for p in plan) == 1_00_000 * RS


def test_automatic_investors_are_ordered_by_available_capital():
    plan = plan_allocations(
        1_00_000 * RS, [candidate("A", 40_000), candidate("B", 35_000), candidate("C", 50_000)]
    )
    assert [p.amount_paise // RS for p in plan] == [50_000, 40_000, 10_000]
    assert amounts(plan, "A", "B", "C") == [40_000, 10_000, 50_000]


def test_investors_who_joined_the_loan_go_before_automatic_ones():
    plan = plan_allocations(
        30_000 * RS, [candidate("big", 90_000), candidate("joined", 20_000, joined=5)]
    )
    assert amounts(plan, "joined", "big") == [20_000, 10_000]


def test_ties_are_broken_by_profile_age_then_id():
    older, newer = candidate("older", 10_000, created=0), candidate("newer", 10_000, created=3)
    assert [c.investor_profile_id for c in order_candidates([newer, older])] == [
        older.investor_profile_id, newer.investor_profile_id]
    twin_a, twin_b = candidate("twin-a", 10_000), candidate("twin-b", 10_000)
    expected = sorted([twin_a, twin_b], key=lambda c: str(c.investor_profile_id))
    assert order_candidates([twin_b, twin_a]) == expected


def test_insufficient_capital_gives_partial_funding():
    plan = plan_allocations(1_00_000 * RS, [candidate("A", 20_000), candidate("B", 15_000)])
    assert sum(p.amount_paise for p in plan) == 35_000 * RS


def test_per_loan_cap_is_respected():
    plan = plan_allocations(
        1_00_000 * RS, [candidate("A", 90_000, cap=25_000), candidate("B", 90_000, cap=30_000)]
    )
    assert amounts(plan, "A", "B") == [25_000, 30_000]


def test_investors_with_nothing_to_give_are_skipped():
    plan = plan_allocations(
        10_000 * RS, [candidate("empty", 0), candidate("capped", 50_000, cap=0), candidate("ok", 5_000)]
    )
    assert amounts(plan, "empty", "capped", "ok") == [0, 0, 5_000]
    assert len(plan) == 1


def test_nothing_is_planned_for_a_fully_funded_loan_or_without_candidates():
    assert plan_allocations(0, [candidate("A", 50_000)]) == []
    assert plan_allocations(10_000 * RS, []) == []
    with pytest.raises(ValueError):
        plan_allocations(-1, [])


def test_plan_never_overfunds_and_is_independent_of_input_order():
    rng = random.Random(7)
    for _ in range(200):
        pool = [
            candidate(f"inv{i}", rng.randrange(0, 80_000), cap=rng.choice([10**12, rng.randrange(0, 50_000)]),
                      joined=rng.choice([None, rng.randrange(0, 50)]), created=rng.randrange(0, 5))
            for i in range(rng.randrange(0, 9))
        ]
        need = rng.randrange(0, 2_00_000) * RS
        plan = plan_allocations(need, pool)
        total = sum(p.amount_paise for p in plan)
        capacity = sum(min(c.available_paise, c.cap_remaining_paise) for c in pool)
        assert total == min(need, capacity)                      # greedy fills as much as exists
        assert all(p.amount_paise > 0 for p in plan)
        assert len({p.investor_profile_id for p in plan}) == len(plan)   # nobody is used twice
        for p in plan:
            c = next(c for c in pool if c.investor_profile_id == p.investor_profile_id)
            assert p.amount_paise <= min(c.available_paise, c.cap_remaining_paise)
        shuffled = pool[:]
        rng.shuffle(shuffled)
        assert plan_allocations(need, shuffled) == plan          # deterministic
