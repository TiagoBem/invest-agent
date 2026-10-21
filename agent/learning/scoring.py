"""Proper scoring rules (lower loss = better) and per-forecast scoring vs a machine-readable baseline.

Forecast fields used (forecast/2 + optional structured extras):
  scoring_method: brier | log_loss | directional_accuracy | interval_coverage | pinball | crps
  probability / direction (+1/-1) / price_interval [lo, hi] (+ interval_alpha) / quantiles {tau: q} / ensemble [..] / normal {mu, sigma}
  baseline_forecast: same shape as the forecast (e.g. {"probability": 0.5}); if absent the skill is null WITH a reason."""
import math

LOSS_METHODS = ("brier", "log_loss", "directional_accuracy", "interval_coverage", "pinball", "crps")


def brier_loss(p: float, y: bool) -> float:
    _p(p)
    return (p - float(bool(y))) ** 2


def log_loss(p: float, y: bool, eps: float = 1e-12) -> float:
    _p(p)
    q = min(max(p if y else 1 - p, eps), 1.0)
    return -math.log(q)


def interval_score(lo: float, hi: float, y: float, alpha: float) -> float:
    """Gneiting & Raftery (2007) interval score for a central (1-alpha) interval."""
    if hi < lo or not 0 < alpha < 1:
        raise ValueError("need lo <= hi and 0 < alpha < 1")
    s = hi - lo
    if y < lo:
        s += 2 / alpha * (lo - y)
    if y > hi:
        s += 2 / alpha * (y - hi)
    return s


def pinball(q: float, tau: float, y: float) -> float:
    if not 0 < tau < 1:
        raise ValueError("tau in (0,1)")
    return (tau - (y < q)) * (y - q)


def mean_pinball(quantiles: dict, y: float) -> float:
    if not quantiles:
        raise ValueError("no quantiles")
    return sum(pinball(q, float(t), y) for t, q in quantiles.items()) / len(quantiles)


def crps_ensemble(xs: list, y: float) -> float:
    """CRPS of the empirical distribution of xs: E|X-y| - 0.5 E|X-X'|."""
    n = len(xs)
    if n == 0:
        raise ValueError("empty ensemble")
    a = sum(abs(x - y) for x in xs) / n
    b = sum(abs(x1 - x2) for x1 in xs for x2 in xs) / (n * n)
    return a - 0.5 * b


def crps_gaussian(mu: float, sigma: float, y: float) -> float:
    if sigma <= 0:
        raise ValueError("sigma > 0")
    z = (y - mu) / sigma
    pdf = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
    cdf = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return sigma * (z * (2 * cdf - 1) + 2 * pdf - 1 / math.sqrt(math.pi))


def _p(p):
    if p is None or not 0 <= p <= 1:
        raise ValueError(f"probability {p} outside [0,1]")


def loss(method: str, f: dict, y) -> float:
    """Loss of forecast-shaped dict f (forecast or baseline) against outcome y."""
    if method == "brier":
        return brier_loss(f["probability"], y)
    if method == "log_loss":
        return log_loss(f["probability"], y)
    if method == "directional_accuracy":
        if f["direction"] not in (-1, 1):
            raise ValueError("direction must be +1/-1")
        if y == 0:
            raise ValueError("zero realised return is a tie, not scorable")
        return 0.0 if (y > 0) == (f["direction"] > 0) else 1.0
    if method == "interval_coverage":
        lo, hi = f["price_interval"]
        return interval_score(lo, hi, y, f.get("interval_alpha", 0.2))
    if method == "pinball":
        return mean_pinball(f["quantiles"], y)
    if method == "crps":
        if "ensemble" in f:
            return crps_ensemble(f["ensemble"], y)
        return crps_gaussian(f["normal"]["mu"], f["normal"]["sigma"], y)
    raise ValueError(f"unsupported scoring method {method}")


def score_forecast(fc: dict, y) -> dict:
    """Score one forecast and its baseline on the same outcome. Never invents a baseline."""
    m = fc["scoring_method"]
    if m not in LOSS_METHODS:
        return {"score": None, "score_null_reason": f"scoring_method {m} not scorable", "baseline_score": None}
    if m == "directional_accuracy" and y == 0:
        return {"score": None, "score_null_reason": "zero realised return (tie) excluded and counted", "baseline_score": None,
                "tie": True}
    s = loss(m, fc, y)
    out = {"score": s, "loss_direction": "lower_is_better"}
    if m == "interval_coverage":
        lo, hi = fc["price_interval"]
        out["covered"] = lo <= y <= hi
    b = fc.get("baseline_forecast")
    if b:
        out["baseline_score"] = loss(m, b, y)
        out["skill_vs_baseline"] = out["baseline_score"] - s   # >0: forecast better than baseline on this case
    else:
        out["baseline_score"] = None
        out["baseline_score_null_reason"] = "baseline is not machine-readable (no baseline_forecast)"
    return out
