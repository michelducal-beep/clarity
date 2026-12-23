import numpy as np
from scipy.stats import rankdata
from sklearn.covariance import LedoitWolf


def validated_panel(weights, returns):
    """Common long-only simple-return validation; no synthetic missing values."""
    w = np.asarray(weights, dtype=float)
    r = np.asarray(returns, dtype=float)
    if (
        w.ndim != 1
        or not len(w)
        or r.ndim != 2
        or r.shape[1] != len(w)
        or len(r) < 30
        or not np.isfinite(r).all()
        or (r <= -1).any()
        or not np.isfinite(w).all()
        or (w < 0).any()
        or not np.isclose(w.sum(), 1, atol=1e-8, rtol=0)
    ):
        raise ValueError("Invalid aligned returns or weights")
    return w, r


def historical_tail(returns, confidence=.95):
    """Empirical signed loss VaR (nearest rank) and exact tail-mass ES.

    Scores are descriptive fractions per observation, not guarantees. A
    gain-only sample can have negative signed-loss VaR/ES.
    """
    p = np.asarray(returns, dtype=float)
    if p.ndim != 1 or not len(p) or not np.isfinite(p).all() or (p <= -1).any() or not 0 < confidence < 1:
        raise ValueError("Invalid loss sample")
    loss = np.sort(-p)[::-1]
    mass = len(loss) * (1 - confidence)
    # Avoid a fictitious extra observation at a mathematically integer mass.
    nearest = round(mass)
    if nearest >= 1 and abs(mass-nearest) <= 1e-10:
        mass = float(nearest)
    whole = int(mass)
    remainder = mass - whole
    count = int(np.ceil(mass))
    es = (loss[:whole].sum() + (remainder * loss[whole] if remainder else 0)) / mass
    return dict(var=float(loss[count-1]), es=float(es), tail_count=count, tail_mass=float(mass),
                confidence=confidence, observations=len(loss), unit="fraction", horizon="one_observation",
                method="historical_exact_tail_mass_v2")


def analyze(weights, returns, *, annualization=252):
    w, r = validated_panel(weights, returns)
    if type(annualization) is not int or annualization not in (252, 365):
        raise ValueError("Explicit observation calendar required")
    cov = LedoitWolf().fit(r).covariance_ * annualization
    if not np.isfinite(cov).all():
        raise ValueError("Nonfinite covariance")
    vol = float(np.sqrt(max(w @ cov @ w, 0)))
    sd = np.sqrt(np.diag(cov))

    def corr(x):
        c = np.atleast_2d(np.cov(x, rowvar=False))
        d = np.sqrt(np.diag(c))
        return [
            [
                float(np.clip(c[i, j] / (d[i] * d[j]), -1, 1))
                if d[i] * d[j] > 0
                else None
                for j in range(len(w))
            ]
            for i in range(len(w))
        ]

    return dict(
        downside=float(np.sqrt(annualization * np.mean(np.minimum(r @ w, 0) ** 2))),
        volatility=vol,
        risk_contribution=(w * (cov @ w) / vol).tolist() if vol else None,
        diversification_ratio=float(w @ sd / vol) if vol else None,
        effective_positions=float(1 / (w @ w)),
        pearson=corr(r),
        spearman=corr(rankdata(r, axis=0)),
        rolling={str(n): corr(r[-n:]) for n in (30, 90, 252) if len(r) >= n},
        observations=len(r),
        method=f"Ledoit-Wolf; annualization {annualization}",
        annualization=annualization,
    )


def simulate(weights, returns, new_returns, allocation):
    if not 0 <= allocation <= 1:
        raise ValueError("Invalid allocation")
    r = np.asarray(returns)
    n = np.asarray(new_returns)
    if (
        n.ndim != 1
        or len(n) != len(r)
        or not np.isfinite(n).all()
        or (n < -1).any()
        or (n > 100).any()
    ):
        raise ValueError("Align dates first")
    before = analyze(weights, r)
    if allocation == 0:
        return {"before": before, "after": before}
    return {
        "before": before,
        "after": analyze(
            np.r_[np.asarray(weights) * (1 - allocation), allocation],
            np.column_stack([r, n]),
        ),
    }


def bootstrap(weights, returns, initial, days=252, paths=1000, block=20, seed=42):
    analyze(weights, returns)
    if (
        days * paths > 2000000
        or not 0 < initial <= 1e12
        or not 1 <= days <= 2520
        or not 1 <= paths <= 5000
        or not 1 <= block <= len(returns)
    ):
        raise ValueError("Invalid simulation bounds")
    p = np.asarray(returns) @ np.asarray(weights)
    if (p <= -1).any():
        raise ValueError("Invalid simple returns")
    rng = np.random.default_rng(seed)
    starts = rng.integers(
        0, len(p) - block + 1, size=(paths, (days + block - 1) // block)
    )
    sample = p[starts[:, :, None] + np.arange(block)].reshape(paths, -1)[:, :days]
    logs = np.cumsum(np.log1p(sample), axis=1)
    if np.max(logs) > 670:
        raise ValueError("Simulation overflow")
    values = initial * np.exp(logs)
    return {
        "days": days,
        "quantiles": np.quantile(values, [0.1, 0.5, 0.9], axis=0).tolist(),
        "terminal_loss_fraction": float(np.mean(values[:, -1] < initial)),
        "method": "historical block bootstrap; not a forecast",
    }


def covariance_models(r):
    from sklearn.covariance import OAS

    centered = r - r.mean(axis=0)
    weights = 0.94 ** np.arange(len(r) - 1, -1, -1)
    weights /= weights.sum()
    return {
        "sample": centered.T @ centered / (len(r) - 1),
        "LW": LedoitWolf().fit(r).covariance_,
        "OAS": OAS().fit(r).covariance_,
        "EWMA": (r.T * weights) @ r,
    }


def diagnostics(weights, returns, benchmark=None, *, annualization=252):
    """Compare covariance estimates without fitting on the terminal window."""
    from scipy.cluster.hierarchy import linkage
    from scipy.spatial.distance import squareform

    r = np.asarray(returns, float)
    w = np.asarray(weights, float)
    baseline = analyze(w, r, annualization=annualization)
    p = r @ w
    b = np.asarray(benchmark, float) if benchmark is not None else r[:, 0]
    if b.shape != p.shape or not np.isfinite(b).all() or (b <= -1).any():
        raise ValueError("Invalid benchmark")
    split = int(0.8 * len(p))
    realized = float(p[split:].std(ddof=1) * np.sqrt(annualization))
    estimates = {
        k: float(np.sqrt(max(w @ c @ w, 0) * annualization))
        for k, c in covariance_models(r[:split]).items()
    }
    cov = covariance_models(r)
    eig, U = np.linalg.eigh(cov["sample"])
    eig = eig.clip(min=0)
    bets = eig * (U.T @ w) ** 2
    # Merge degenerate eigenspaces: their basis is arbitrary.
    grouped = []
    for i, val in enumerate(eig):
        if i and np.isclose(val, eig[i - 1], rtol=1e-8, atol=1e-18):
            grouped[-1] += bets[i]
        else:
            grouped.append(bets[i])
    effective = (
        float(sum(grouped) ** 2 / np.dot(grouped, grouped))
        if sum(grouped) > 1e-18
        else None
    )
    growth = np.r_[0, np.cumsum(np.log1p(p))]
    dd = np.expm1(growth - np.maximum.accumulate(growth))
    loss = historical_tail(p)
    tail = r[b < 0]
    corr = np.array(baseline["pearson"], float)
    tree = None
    if len(w) > 1 and np.isfinite(corr).all():
        dist = np.sqrt(np.clip((1 - corr) / 2, 0, 1))
        tree = linkage(squareform(dist, checks=False), method="average").tolist()
    ratio = p[-21:].std() / p.std() if p.std() > 1e-12 else None
    return dict(
        volatility=baseline["volatility"],
        contributions=baseline["risk_contribution"],
        effective=effective,
        variance_shares=(eig[::-1] / eig.sum()).tolist() if eig.sum() > 1e-18 else None,
        clusters=tree,
        downside_corr=analyze(w, tail, annualization=annualization)["pearson"] if len(tail) >= 30 else None,
        tail_days=len(tail),
        beta=float(np.cov(p, b)[0, 1] / b.var(ddof=1)) if b.std() > 1e-12 else None,
        drawdown=float(dd.min()),
        var=loss["var"],
        es=loss["es"],
        loss_method=loss,
        benchmark_basis="supplied_reference" if benchmark is not None else "first_asset_proxy_not_market_benchmark",
        annualization=annualization,
        realized=realized,
        estimates=estimates,
        train=split,
        regime=float(ratio) if ratio is not None else None,
        worst=float(p.min()),
        worst_index=int(p.argmin()),
    )
