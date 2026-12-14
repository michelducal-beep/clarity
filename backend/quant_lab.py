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


def project(req, paths=500):
    """Paired paths. Non-overlapping simulated months consist of 21 trading days."""
    rng = np.random.default_rng(req.seed)
    data = np.asarray(req.returns)
    w = np.array([req.weights, req.target])[:, None, :]
    capital = np.array([req.initial, req.initial + req.extra])[:, None, None]
    accounts = np.broadcast_to(
        capital * w * (1 + req.shock), (2, paths, len(req.weights))
    ).copy()
    depleted = np.zeros((2, paths), dtype=bool)
    history = []
    # Carry unfinished blocks across calendar boundaries.
    index = np.zeros(paths, dtype=int)
    fee = (1 - req.fee) ** (1 / 12)
    for m in range(req.months):
        growth = np.ones((paths, len(req.weights)))
        for d in range(21):
            if (m * 21 + d) % req.block == 0:
                index = rng.integers(0, len(data) - req.block + 1, paths)
            growth *= 1 + data[index]
            index += 1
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
            history.append(
                dict(
                    month=m + 1,
                    real=np.quantile(real, [0.1, 0.5, 0.9], axis=1).T.tolist(),
                )
            )
    return dict(
        history=history,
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
