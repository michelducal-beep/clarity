# Research API

Run from backend: `pip install -r requirements.txt` then `uvicorn main:app --reload`.
POST /risk accepts long-only normalized weights and aligned daily decimal returns (rows dates, columns assets). Caller must align dates, currencies and corporate actions. Sample covariance baseline only; not yet connected to frontend or providers. No authentication; local research only.
