# Clarity — product direction and acceptance

Scope: equities and crypto for the user-facing product. Preserve existing ETF research and legacy portfolio data until a migration is explicitly agreed. No broker execution. Future Lab scope remains open.

## Priorities
- Portfolio: holdings, performance, risk and exposure.
- Impact: monitor news, identify direct and indirect holdings exposure, separate importance, direction and confidence, notify on material events. Explain facts and uncertainty without reassuring by default.
- Historical analogues: select comparable events using only information available at event time; show nearest case and aggregate mean, median, dispersion, sample size, horizon, benchmark and recovery censoring. No numeric forecast if evidence is inadequate. Separate equity sessions and crypto calendar days. Avoid look-ahead and survivorship bias.
- Fear: transparent, timestamped market and asset sentiment proxies (volatility, drawdown, breadth, news sentiment where available); distinguish market fear from personal emotion. Missing data must not be fabricated.
- Asset intelligence: separate equity fundamentals and crypto tokenomics/liquidity; precompute dated analytical profiles.
- Diversification: transparent score and sub-scores for concentration, covariance, sectors, geography, currency and factor risk. Suggestions must follow measured gaps and candidate simulations, not generic sector advice.
- Pre-purchase analyzer: assess standalone potential and risk separately from portfolio fit; compare before/after for specified allocation and funding source, including risk and diversification. No guaranteed returns.
- Research runs in background; one local Qwen3 8B initially, structured evidence packets and validation. Numerical results must come from deterministic/statistical engines. No concurrent large models required. Benchmark before changing model.
- Keep frontend and analytical contracts separate; design remains iterative.

## First local acceptance (not yet executed)
1. Start develop using setup_demo.py setup and doctor; confirm health, DB, token and portfolio persistence.
2. Test existing synthetic risk/simulator and news fixtures; label synthetic data.
3. Set OLLAMA_MODEL=qwen3:8b in backend/.env and restart; Compose already sets host.docker.internal URL. Test actual model, schema, source fidelity and latency; inspect ollama ps. If unreachable diagnose host networking without exposing public API.
4. Connect available licensed equity history, crypto history and news sources individually; verify timestamps, currency, adjusted prices and coverage. Never commit secrets.
5. Test a real historical event and candidate asset only once data are sufficient. Record results and failures. External push delivery and market calibration remain open.

Do not merge main or buy services as part of this phase.
