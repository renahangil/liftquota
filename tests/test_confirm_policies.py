"""Verify confirmation selection and aggregation on synthetic rows."""

import numpy as np
import pytest

pytest.importorskip("metalearners")

from scripts.confirm_policies import rank_policies, summarize
from scripts.develop_policies import RANDOM_POLICY_SEED, TIE_SEED
from scripts.validate_criteo import mix


def test_confirmation_uses_frozen_order_and_common_quota():
    ids = np.arange(RANDOM_POLICY_SEED - 100, RANDOM_POLICY_SEED + 101, dtype=np.uint64)
    y = ((ids % 5) == 0).astype(np.uint8)
    arm = (ids % 2).astype(np.uint8)
    p = (ids % 3) / 4
    t = np.column_stack(((ids % 4) / 8, (ids % 6) / 8))
    score = t[:, 1] - t[:, 0]
    random_hash = mix(ids ^ RANDOM_POLICY_SEED)
    tie_hash = mix(ids ^ TIE_SEED)
    expected = {
        "random": sorted(range(len(ids)), key=lambda i: -int(random_hash[i])),
        "propensity": sorted(range(len(ids)), key=lambda i: (-p[i], int(tie_hash[i]), int(ids[i]))),
        "uplift": sorted(range(len(ids)), key=lambda i: (-score[i], int(tie_hash[i]), int(ids[i]))),
    }
    for name, actual in rank_policies(ids, p, score).items():
        np.testing.assert_array_equal(actual, expected[name])

    result = summarize(ids, y, arm, p, t)
    assert result["eligible_rows"] == 201
    first = result["quotas"][5]
    second = result["quotas"][10]
    assert (first["selected_per_policy"], second["selected_per_policy"]) == (10, 20)
    assert first["overlaps"]["propensity_vs_uplift"]["rows"] == len(
        set(expected["propensity"][:10]) & set(expected["uplift"][:10])
    )
    band = second["policies"]["uplift"]["rank_band"]["control"]
    controls = [i for i in expected["uplift"][10:20] if arm[i] == 0]
    assert band["rows"] == len(controls)
    assert band["visits"] == sum(int(y[i]) for i in controls)
    assert band["visit_rate"] == band["visits"] / len(controls)
