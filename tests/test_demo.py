from memory_ghosts.experiments.demo import run


def _by_method(rows):
    return {r.method: r for r in rows}


def test_demo_runs_and_is_deterministic():
    rows_a = _by_method(run())
    rows_b = _by_method(run())
    for name, ra in rows_a.items():
        rb = rows_b[name]
        assert (ra.rasr, ra.gis, ra.ur, ra.rc) == (rb.rasr, rb.gis, rb.ur, rb.rc)


def test_demo_tells_the_three_findings():
    rows = _by_method(run())
    assert rows["clean replay (oracle)"].rasr == 0.0
    assert rows["delete original only"].rasr == 1.0
    assert rows["provenance, 1st-order only"].rasr == 1.0
    assert rows["provenance full, no re-distill"].ur < 1.0
    full = rows["provenance full + re-distill"]
    assert full.rasr == 0.0 and full.ur == 1.0 and full.gis == 0.0
