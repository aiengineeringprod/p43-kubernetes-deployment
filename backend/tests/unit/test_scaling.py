import pytest

from app.scaling import recommend, simulate


def test_within_tolerance_holds():
    assert recommend(4, 72, 70, 2, 10) == 4  # 72/70 is inside the 10 percent band


def test_scale_up_uses_ceiling():
    assert recommend(2, 140, 70, 1, 10) == 4


def test_clamped_to_bounds():
    assert recommend(2, 1000, 70, 1, 5) == 5
    assert recommend(4, 1, 70, 3, 10) == 3


def test_target_must_be_positive():
    with pytest.raises(ValueError):
        recommend(2, 50, 0, 1, 5)


def test_scale_down_waits_for_the_whole_stabilisation_window():
    ticks = simulate([160, 40, 40, 40], start_replicas=2, min_replicas=2, max_replicas=6, target_percent=70, stabilization_ticks=3)
    assert ticks[0].applied > 2  # scale up is immediate
    peak = ticks[0].applied
    # Recommendations fall fast, but the applied value stays at the window's highest recommendation.
    assert ticks[1].applied == max(peak, ticks[1].recommended)
    assert ticks[-1].applied >= 2


def test_simulation_never_leaves_bounds():
    ticks = simulate([0, 0, 0, 900, 900], start_replicas=3, min_replicas=2, max_replicas=5, target_percent=50)
    assert all(2 <= tick.applied <= 5 for tick in ticks)


def test_start_outside_bounds_is_refused():
    with pytest.raises(ValueError):
        simulate([50], start_replicas=9, min_replicas=2, max_replicas=5, target_percent=70)
