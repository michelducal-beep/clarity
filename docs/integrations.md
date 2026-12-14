# Integration checklist

Local research only. Never commit credentials or expose the unauthenticated API publicly.

1. Copy backend/.env.example to backend/.env. Fill EODHD_API_KEY and MARKETAUX_API_KEY when licensed.
2. Install Docker and Ollama on your computer. Pull a model appropriate for your hardware; set OLLAMA_MODEL to its exact name. For Docker set OLLAMA_URL=http://host.docker.internal:11434 and ensure the host service is reachable only from trusted local networks.
3. Run docker compose up --build. API documentation: http://localhost:8000/docs. PostgreSQL schema initializes on first database creation. Database persistence adapters are not yet implemented.
4. Twelve Data and CoinGecko are reserved configuration slots; no adapter yet.
5. For risk endpoints supply aligned daily decimal returns in one currency, adjusted for corporate actions. No automatic alignment yet.
6. Frontend API wiring, authentication, deployment, historical event archive, graph population and license verification remain pending.
7. Never use historical analogues as calibrated probabilities without walk-forward validation.
