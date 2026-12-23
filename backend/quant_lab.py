"""Small bounded research requests; pure computation and no server secrets."""

from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
import numpy as np
from quant import diagnostics

router = APIRouter(prefix="/lab")
Return = Annotated[float, Field(gt=-1, le=10)]
Weight = Annotated[float, Field(ge=0, le=1)]
Vector = Annotated[list[Weight], Field(min_length=1, max_length=50)]


class Sample(BaseModel, extra="forbid"):
    weights: Vector
    returns: list[Annotated[list[Return], Field(min_length=1, max_length=50)]] = Field(
        min_length=60, max_length=5000
    )
    benchmark: list[Return] | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def check(self):
        if abs(sum(self.weights) - 1) > 1e-8 or any(
            len(row) != len(self.weights) for row in self.returns
        ):
            raise ValueError("Align series and weights")
        if self.benchmark is not None and len(self.benchmark) != len(self.returns):
            raise ValueError("Align benchmark")
        return self


@router.post("/risk")
def risk(req: Sample):
    return diagnostics(req.weights, req.returns, req.benchmark)


class Plan(Sample):
    target: Vector
    initial: float = Field(gt=0, le=1e15)
    extra: float = Field(default=0, ge=0, le=1e12)
    flow: float = Field(default=0, ge=-1e9, le=1e9)
    months: int = Field(default=12, ge=1, le=360)
    block: int = Field(default=20, ge=1, le=60)
    inflation: float = Field(default=0.03, ge=-0.2, le=1)
    fee: float = Field(default=0, ge=0, le=0.2)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    rebalance: Literal[0, 1, 3, 12] = 1
    shock: float = Field(default=0, ge=-0.95, le=0)

    @model_validator(mode="after")
    def target_valid(self):
        if (
            len(self.target) != len(self.weights)
            or abs(sum(self.target) - 1) > 1e-8
            or len(self.target) * self.months > 3000
        ):
            raise ValueError("Check scenario size")
        return self


def block_path_indices(size, paths, days, block, seed):
    """Common historical block stream for every instrument and paired case."""
    if not 1<=block<=size or not 1<=days<=7560 or not 1<=paths<=10000:
        raise ValueError("Invalid bootstrap bounds")
    rng=np.random.default_rng(seed)
    index=np.zeros(paths,dtype=int)
    for day in range(days):
        if day%block==0:
            index=rng.integers(0,size-block+1,paths)
        yield index
        index=index+1


def event_project(weights, returns, initial, shocks, *, horizon=5, paths=5000, block=5, seed=42):
    """Paired buy-and-hold paths; vector is an explicit one-time shock.
    No shock estimate inferred from headlines or ordinary volatility.
    """
    w=np.asarray(weights,dtype=float)
    r=np.asarray(returns,dtype=float)
    delta=np.asarray(shocks,dtype=float)
    if (w.ndim!=1 or not 1<=len(w)<=50 or delta.shape!=w.shape or r.ndim!=2
        or r.shape[1]!=len(w) or not 60<=len(r)<=5000
        or not all(np.isfinite(x).all() for x in (w,r,delta))
        or (w<0).any() or abs(w.sum()-1)>1e-8 or (r<=-1).any() or (r>10).any()
        or (delta<=-1).any() or (delta>1).any() or not np.isfinite(initial) or not 0<initial<=1e15
        or horizon not in (1,5,20) or not 1000<=paths<=10000):
        raise ValueError("Invalid event simulation inputs")
    growth=np.ones((paths,len(w)))
    for index in block_path_indices(len(r),paths,horizon,min(block,horizon),seed):
        growth*=1+r[index]
    baseline=growth*w
    conditional=baseline*(1+delta)
    b=baseline.sum(axis=1)-1
    c=conditional.sum(axis=1)-1
    diff=c-b
    if not all(np.isfinite(x).all() for x in (b,c,diff)):
        raise ValueError("Simulation overflow")
    def summary(values):
        q=np.quantile(values,[.1,.5,.9])
        return dict(percentiles=dict(zip(("p10","p50","p90"),q.tolist())),
                    usd_changes=dict(zip(("p10","p50","p90"),(q*initial).tolist())),
                    mean=float(values.mean()),mean_usd=float(values.mean()*initial),
                    loss_fraction=float(np.mean(values < 0)))
    edges=np.histogram_bin_edges(np.concatenate((b,c)),bins=16)
    histogram=dict(edges=edges.tolist(),baseline=np.histogram(b,bins=edges)[0].tolist(),
                   conditional=np.histogram(c,bins=edges)[0].tolist())
    asset_returns=[dict(baseline=summary(sample-1)["percentiles"],
                        conditional=summary(sample*(1+shock)-1)["percentiles"])
                   for sample,shock in zip(growth.T,delta)]
    split=abs(np.quantile(c[:paths//2],[.1,.5,.9])-np.quantile(c[paths//2:],[.1,.5,.9]))
    return dict(status="hypothetical_conditional",methodology="paired_common_block_buyhold_v1",
                horizons=horizon,paths=paths,block=min(block,horizon),seed=seed,initial_usd=initial,
                baseline=summary(b),conditional=summary(c),paired_difference=summary(diff),
                histogram=histogram,asset_returns=asset_returns,
                contributions=dict(baseline=(baseline-w).mean(axis=0).tolist(),
                                   conditional=(conditional-w).mean(axis=0).tolist(),
                                   paired_difference=(conditional-baseline).mean(axis=0).tolist()),
                convergence=dict(split_half_abs_percentile_difference=split.tolist(),max_abs=float(split.max())),
                assumptions=["One-time user-specified multiplicative shock before first sampled session",
                             "Same sampled returns for both scenarios, buy and hold, no fees/taxes/flows",
                             "No shock on unspecified instruments; they still follow market paths",
                             "Conditional on assumptions, not a forecast or causal estimate"],
                calibration="not_event_calibrated")


def project(req, paths=500):
    """Paired paths. Non-overlapping simulated months consist of 21 trading days."""
    data = np.asarray(req.returns)
    w = np.array([req.weights, req.target])[:, None, :]
    capital = np.array([req.initial, req.initial + req.extra])[:, None, None]
    accounts = np.broadcast_to(
        capital * w * (1 + req.shock), (2, paths, len(req.weights))
    ).copy()
    depleted = np.zeros((2, paths), dtype=bool)
    history = []
    # Carry unfinished blocks across calendar boundaries.
    indices=block_path_indices(len(data),paths,21*req.months,req.block,req.seed)
    fee = (1 - req.fee) ** (1 / 12)
    for m in range(req.months):
        growth = np.ones((paths, len(req.weights)))
        for d in range(21):
            index=next(indices)
            growth *= 1 + data[index]
        accounts *= growth * fee
        if not np.isfinite(accounts).all() or accounts.max() > 1e150:
            raise ValueError("Excessive returns")
        value = accounts.sum(axis=2, keepdims=True)
        if req.flow >= 0:
            accounts += req.flow * w
        else:
            depleted |= (value[:, :, 0] + req.flow) <= 0
            accounts *= np.maximum(value + req.flow, 0) / np.maximum(value, 1e-300)
        total = accounts.sum(axis=2)
        if req.rebalance and (m + 1) % req.rebalance == 0:
            accounts = total[:, :, None] * w
        if (m + 1) % 12 == 0 or m + 1 == req.months:
            real = total / (1 + req.inflation) ** ((m + 1) / 12)
            quantiles=np.quantile(real,[.05,.1,.5,.9,.95],axis=1).T
            history.append(
                dict(
                    month=m + 1,
                    real=quantiles[:,1:4].tolist(),
                    real_extended=quantiles.tolist(),
                )
            )
    return dict(
        history=history,
        extended_quantiles=["p05","p10","p50","p90","p95"],
        paths=paths,
        depleted=depleted.sum(axis=1).tolist(),
        seed=req.seed,
    )


@router.post("/future")
def future(req: Plan):
    try:
        return project(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class RiskValidation(Sample):
    window: int = Field(default=120, ge=60, le=2000)
    confidence: Literal[.95,.99] = .95


class OptimizationValidation(Sample):
    window: int = Field(default=120, ge=60, le=2000)
    horizon: int = Field(default=21, ge=5, le=63)
    annualization: Literal[252,365] = 252
    min_weight: float = Field(default=0,ge=0,le=1)
    max_weight: float = Field(default=1,ge=0,le=1)
    max_turnover: float | None = Field(default=None,ge=0,le=1)
    cost_bps: float | None = Field(default=None,ge=0,le=1000)


@router.post("/risk-validation")
def risk_validation(req: RiskValidation):
    from quant_validation import risk_backtest
    return risk_backtest(req.weights,req.returns,window=req.window,confidence=req.confidence)


@router.post("/optimization-validation")
def optimization_validation(req: OptimizationValidation):
    from quant_validation import optimization_backtest
    try:
        return optimization_backtest(req.weights,req.returns,window=req.window,horizon=req.horizon,
            annualization=req.annualization,min_weight=req.min_weight,max_weight=req.max_weight,
            max_turnover=req.max_turnover,cost_bps=req.cost_bps)
    except ValueError as exc:
        raise HTTPException(422,str(exc))


class ValuationScenario(BaseModel, extra="forbid"):
    method: Literal["dcf","ddm","reverse_dcf"]
    assumptions: dict


@router.post("/valuation-scenario")
def valuation_scenario(req: ValuationScenario):
    from finrobot_valuation import evaluate
    try:
        return evaluate(req.method,req.assumptions)
    except (ValueError,TypeError,ArithmeticError) as exc:
        raise HTTPException(422,str(exc))


class SimulationValidation(Sample):
    window: int = Field(default=120,ge=60,le=2000)
    horizon: Literal[1,5,20] = 20
    paths: int = Field(default=1000,ge=1000,le=5000)
    block: int = Field(default=5,ge=1,le=20)
    seed: int = Field(default=42,ge=0,le=2**32-1)


@router.post("/simulation-validation")
def simulation_validation(req: SimulationValidation):
    from quant_validation import simulation_backtest
    return simulation_backtest(req.weights,req.returns,window=req.window,horizon=req.horizon,
                               paths=req.paths,block=req.block,seed=req.seed)


Factor = Annotated[float, Field(ge=-10000,le=10000,allow_inf_nan=False)]


class FactorStress(BaseModel,extra="forbid"):
    weights: Vector
    factors: list[Annotated[str,Field(min_length=1,max_length=80)]] = Field(min_length=1,max_length=20)
    units: list[Annotated[str,Field(min_length=1,max_length=40)]] = Field(min_length=1,max_length=20)
    exposures: list[Annotated[list[Factor],Field(min_length=1,max_length=20)]] = Field(min_length=1,max_length=50)
    bounds: list[tuple[Factor,Factor]] = Field(min_length=1,max_length=20)
    constraint_matrix: list[Annotated[list[Factor],Field(min_length=1,max_length=20)]] | None = Field(default=None,min_length=1,max_length=40)
    constraint_limits: list[Factor] | None = Field(default=None,min_length=1,max_length=40)
    assumption_note: str = Field(min_length=15,max_length=1000)

    @model_validator(mode="after")
    def check_factors(self):
        n=len(self.factors)
        if (len(set(self.factors))!=n or len(self.units)!=n or len(self.exposures)!=len(self.weights)
            or len(self.bounds)!=n or any(len(row)!=n for row in self.exposures)
            or abs(sum(self.weights)-1)>1e-8 or any(lo>hi for lo,hi in self.bounds)
            or (self.constraint_matrix is None)!=(self.constraint_limits is None)):
            raise ValueError("Align explicit factors, assets, units and bounds")
        if self.constraint_matrix is not None and (len(self.constraint_matrix)!=len(self.constraint_limits) or
                any(len(row)!=n for row in self.constraint_matrix)):
            raise ValueError("Align factor constraints")
        return self

    def constraints(self):
        return None if self.constraint_matrix is None else (self.constraint_matrix,self.constraint_limits)


class ShockStress(FactorStress):
    shocks: list[Factor] = Field(min_length=1,max_length=20)


class ReverseStress(FactorStress):
    scales: list[Annotated[float,Field(ge=1e-6,le=10000,allow_inf_nan=False)]] = Field(min_length=1,max_length=20)
    target_loss: float = Field(gt=0,lt=1,allow_inf_nan=False)


@router.post("/stress-scenario")
def stress_scenario(req: ShockStress):
    from quant_validation import stress_scenario as solve
    try:
        return dict(solve(req.weights,req.exposures,req.shocks,bounds=req.bounds,constraints=req.constraints()),
                    factors=req.factors,units=req.units,assumption_note=req.assumption_note)
    except ValueError as exc:
        raise HTTPException(422,str(exc))


@router.post("/reverse-stress")
def reverse_stress(req: ReverseStress):
    from quant_validation import reverse_stress as solve
    try:
        return dict(solve(req.weights,req.exposures,req.bounds,req.scales,req.target_loss,constraints=req.constraints()),
                    factors=req.factors,units=req.units,assumption_note=req.assumption_note)
    except ValueError as exc:
        raise HTTPException(422,str(exc))
