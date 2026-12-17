"""Local FinRobot valuation adapter. No model-generated or default assumptions."""
from vendor.finrobot.models.financial import DCFInputs, DDMInputs
from vendor.finrobot.operators.dcf import calculate_dcf
from vendor.finrobot.operators.ddm import calculate_ddm
from vendor.finrobot.operators.multiples import calculate_ev
from vendor.finrobot.operators.wacc import calculate_wacc


def evaluate(method, assumptions):
    """Explicit assumptions only; outputs are scenarios, not market forecasts."""
    if method == "dcf":
        model = DCFInputs.model_validate(assumptions)
        if not 1 <= len(model.revenue_growth_rates) <= 10 or model.revenue_base <= 0:
            raise ValueError("Invalid revenue base or projection horizon")
        if any(g <= -1 for g in model.revenue_growth_rates):
            raise ValueError("Invalid revenue growth")
        result = calculate_dcf(model)
    elif method == "ddm":
        result = calculate_ddm(DDMInputs.model_validate(assumptions))
    else:
        raise ValueError("Unknown valuation method")
    return {"status": "success", "method": method, "basis": "explicit_assumptions_scenario",
            "source": "FinRobot V2 deterministic operators", "result": result.model_dump(mode="json")}

