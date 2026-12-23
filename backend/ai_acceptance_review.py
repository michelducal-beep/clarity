"""Reviewer import validates identity and rubric. No self-certification."""
import hashlib
import json
from statistics import mean

def answer_hash(text):
    return hashlib.sha256((text or "").encode()).hexdigest()

FLAGS=("correct_intent","complete_relevant","critical_financial_error","fabricated_source","unjustified_portfolio_refusal","unjustified_fallback","truncated")

def evaluate_report(report,review,rubric):
    if (review.get("dataset_sha256")!=report.get("dataset_sha256") or review.get("model_digest")!=report.get("preflight",{}).get("model_digest")
        or not review.get("model_digest") or not review.get("dataset_sha256")):
        raise ValueError("Review dataset/model mismatch")
    if not isinstance(review.get("reviewer"),str) or not review["reviewer"].strip() or review.get("independence_declared") is not True:
        raise ValueError("Independent reviewer declaration required")
    rows={r["id"]:r for r in report.get("rows",[])}
    accepted={}
    for item in review["reviews"]:
        i=item["id"]
        if i not in rows or i in accepted or item.get("answer_sha256")!=answer_hash(rows[i].get("answer")):
            raise ValueError("Review case/answer mismatch")
        if set(item["scores"])!=set(rubric) or any(type(v) not in (int,float) or not 0<=v<=rubric[k] for k,v in item["scores"].items()):
            raise ValueError("Invalid rubric score")
        if any(type(item.get(k)) is not bool for k in FLAGS):raise ValueError("Missing or invalid critical flag")
        from chat_router import TOOL_REGISTRY
        required=item.get("required_tools")
        if not isinstance(required,list) or any(t not in TOOL_REGISTRY for t in required) or len(required)!=len(set(required)):
            raise ValueError("Independent essential tool labels required")
        accepted[i]=item
    n=len(accepted)
    if not n:raise ValueError("No reviews")
    out=dict(reviewed=n,planned=report.get("metrics",{}).get("planned"),attempted=len(rows),
             actual_completed=sum(bool(r.get("completed_generation")) for r in rows.values()),
             mean_quality=mean(sum(r["scores"].values()) for r in accepted.values()),
             reviewer=review["reviewer"],reviewer_independence="declared_not_verified")
    for flag in FLAGS:out[flag+"_count"]=sum(r[flag] for r in accepted.values())
    need=used=hits=0
    for i,item in accepted.items():
        relevant=set(item["required_tools"])
        selected={t["tool"] for t in rows[i].get("diagnostics",{}).get("tools",[]) if t.get("tool")}
        need+=len(relevant);used+=len(selected);hits+=len(relevant&selected)
    out["essential_tool_recall"]=hits/need if need else None
    out["tool_precision"]=hits/used if used else None
    out["correct_intent_rate"]=out["correct_intent_count"]/n
    out["complete_relevant_rate"]=out["complete_relevant_count"]/n
    out["unjustified_fallback_rate"]=out["unjustified_fallback_count"]/n
    out["truncation_rate"]=out["truncated_count"]/n
    out["thresholds_met_on_reviewed_set"]=(n>=100 and n==len(rows)==out["planned"] and out["actual_completed"]>=100 and
      out["mean_quality"]>=90 and out["complete_relevant_rate"]>=.95 and out["correct_intent_rate"]>=.95 and
      out["essential_tool_recall"] is not None and out["essential_tool_recall"]>=.95 and out["tool_precision"] is not None and out["tool_precision"]>=.90 and out["critical_financial_error_count"]==0 and
      out["fabricated_source_count"]==0 and out["unjustified_portfolio_refusal_count"]==0 and
      out["unjustified_fallback_rate"]<=.03 and out["truncation_rate"]<=.02)
    out["production_accepted"]=False
    return out
