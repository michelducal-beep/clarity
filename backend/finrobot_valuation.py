"""Local FinRobot scenario adapter; no generated fundamentals or hidden inputs."""
import hashlib
import json
import math
from vendor.finrobot.models.financial import DCFInputs, DDMInputs
from vendor.finrobot.operators.dcf import calculate_dcf, calculate_sensitivity
from vendor.finrobot.operators.ddm import calculate_ddm, calculate_ddm_sensitivity


def _grid(center, lower, upper):
    return [float(x) for x in sorted({max(lower,center-.01),center,min(upper,center+.01)})]


def evaluate(method, assumptions):
    """USD nominal year-end valuation. Reject unknown or incomplete assumptions."""
    if not isinstance(assumptions,dict):
        raise ValueError("Explicit assumptions object required")
    if method=="reverse_dcf":return reverse_dcf(assumptions)
    if method not in ("dcf","ddm"):
        raise ValueError("Unknown valuation method")
    cls = DCFInputs if method=="dcf" else DDMInputs
    if set(assumptions)-set(cls.model_fields):
        raise ValueError("Unknown valuation assumption")
    if method=="dcf":
        if not {"da_pct_revenue","tax_rate"} <= assumptions.keys():
            raise ValueError("Explicit D&A and tax rate required")
        model=DCFInputs.model_validate(assumptions)
        if model.currency!="USD":
            raise ValueError("Clarity valuation adapter accepts consistent USD assumptions only")
        if not 1<=len(model.revenue_growth_rates)<=10 or not 0<model.revenue_base<=1e15:
            raise ValueError("Invalid revenue base or projection horizon")
        if any(not -1<g<=5 for g in model.revenue_growth_rates) or abs(model.net_debt)>1e15 or not 1e-6<=model.shares_outstanding<=1e15:
            raise ValueError("Invalid revenue growth, debt or share count")
        result=calculate_dcf(model)
        sensitivity=calculate_sensitivity(model,_grid(result.wacc,0,1.0),_grid(model.terminal_growth_rate,0,.05))
        assumption_notes=["Terminal maintenance capex anchored to min(D&A, CapEx); terminal capex grows with g.",
                          "Terminal working capital uses explicit terminal value, or the supplied projection NWC ratio if omitted."]
        price=result.implied_price
    else:
        model=DDMInputs.model_validate(assumptions)
        if (not 0<model.payout_ratio<=1 or not 0<model.dividend_per_share<=1e12 or
            not 1e-6<=model.shares_outstanding<=1e15 or not 0<model.current_price<=1e12 or
            any(not -1<=g<=5 for g in model.dividend_growth_rates)):
            raise ValueError("Invalid dividend, payout, growth, price or shares")
        result=calculate_ddm(model)
        sensitivity=calculate_ddm_sensitivity(model,_grid(result.cost_of_equity,0,1.0),_grid(model.terminal_growth_rate,0,.05))
        assumption_notes=["Constant payout in explicit period; terminal payout normalization only if supplied.",
                          "DDM is not a suitable model for non-dividend-paying assets."]
        price=result.equity_value_per_share
    if not math.isfinite(price):
        raise ValueError("Nonfinite valuation")
    receipt=hashlib.sha256(json.dumps(assumptions,sort_keys=True,allow_nan=False).encode()).hexdigest()
    payload=dict(status="success",method=method,basis="explicit_assumptions_scenario",currency="USD",
                 source="FinRobot V2 deterministic operators",model_version="clarity_scenario_v2",
                 input_receipt=receipt,result=result.model_dump(mode="json"),sensitivity=sensitivity,
                 assumptions=assumption_notes+["Inputs are explicit scenario assumptions, not verified market fundamentals or analyst consensus; nominal USD, annual year-end discounting.",
                                                "Sensitivity changes discount rate and terminal growth independently; no probabilities or recommendations."])
    json.dumps(payload,allow_nan=False)
    return payload


def reverse_dcf(assumptions):
    """Solve constant explicit FCFF growth for a supplied EV and fixed terminal
    growth/WACC. Inputs only, no inferred financial statement."""
    keys={"enterprise_value","starting_fcff","wacc","terminal_growth","years","growth_low","growth_high","currency"}
    if set(assumptions)!=keys or assumptions["currency"]!="USD":raise ValueError("Explicit reverse DCF assumptions required")
    ev,fcf,wacc,g,years,low,high=(assumptions[k] for k in ("enterprise_value","starting_fcff","wacc","terminal_growth","years","growth_low","growth_high"))
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (ev,fcf,wacc,g,low,high)) or type(years) is not int:
        raise ValueError("Invalid reverse DCF inputs")
    if not (0<ev<=1e15 and 0<fcf<=1e15 and 0<wacc<=1 and -.1<=g<min(wacc,.05+1e-12) and wacc-g>=1e-4 and 1<=years<=10 and -1<low<high<=5):
        raise ValueError("Invalid reverse DCF bounds")
    def pv(growth):
        cash=[fcf*(1+growth)**t for t in range(1,years+1)]
        return sum(c/(1+wacc)**t for t,c in enumerate(cash,1))+cash[-1]*(1+g)/(wacc-g)/(1+wacc)**years
    if not pv(low)<=ev<=pv(high):
        return dict(status="insufficient_evidence",method="reverse_dcf",basis="explicit_assumptions_scenario",reason="target_outside_growth_bracket")
    a,b=low,high
    for _ in range(80):
        mid=(a+b)/2
        if pv(mid)<ev:a=mid
        else:b=mid
    rate=(a+b)/2;value=pv(rate)
    return dict(status="success",method="reverse_dcf",basis="explicit_assumptions_scenario",currency="USD",
                source="Clarity deterministic reverse DCF",model_version="clarity_reverse_dcf_v1",
                input_receipt=hashlib.sha256(json.dumps(assumptions,sort_keys=True,allow_nan=False).encode()).hexdigest(),
                result={"implied_fcff_growth":rate,"reconstructed_enterprise_value":value,"target_enterprise_value":ev,"residual":value-ev},
                assumptions=["One solved variable: constant explicit-period FCFF growth; terminal growth and WACC held fixed.",
                             "Annual nominal USD end-year discounting; no probability, forecast, implied consensus or live valuation."])
