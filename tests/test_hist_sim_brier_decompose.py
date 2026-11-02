from scripts.historical_sim.brier_decompose import murphy


def test_murphy_identity():
    ps = [0.2, 0.4, 0.6, 0.8, 0.5, 0.55, 0.45, 0.7]
    ys = [0, 0, 1, 1, 1, 0, 0, 1]
    m = murphy(ps, ys)
    # identity holds up to within-bin variance; with distinct bins it is exact
    assert abs(m["brier"] - (m["rel"] - m["res"] + m["unc"])) < 0.02


def test_flat_has_no_resolution():
    m = murphy([0.5] * 10, [1, 0] * 5)
    assert m["res"] == 0 and abs(m["brier"] - 0.25) < 1e-12 and m["sharpness"] == 0
