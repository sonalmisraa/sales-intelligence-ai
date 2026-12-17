# Sales Intelligence
A multi-LLM sales and CRM engineering prototype using React, TypeScript, FastAPI, PostgreSQL, Docker, Gemini, GPT-OSS and Qwen via free-tier providers.

## Architecture
Browser → Nginx (password gate) → FastAPI → hybrid FAISS/BM25 retrieval → query routing → individual or parallel LLM inference → synthesis/fallback → response. Native tool calls extract lead fields; deterministic scoring and PostgreSQL persist CRM records and chat history. Follow-ups are internal tasks only.

## Local setup
Create `.env` from `.env.example` for a fresh clone and fill provider keys and model IDs. Run `python3 setup_demo.py`, then `docker compose up -d --build`. Open http://localhost:5173 and sign in using the generated credentials. Keep API accounts on free tiers. Never commit `.env`.

## Baseline evaluation
`benchmarks/baseline.json` records eight fictional catalogue questions and four strategies, 32 attempts, 30 successful keyword checks and two unavailable responses. Mean latency on successful answers: Qwen 307 ms, GPT-OSS 696 ms, Gemini 5335 ms, ensemble 8890 ms. These are pre-hybrid, pre-fallback-update results, not a claim of general accuracy or measured routing speedup. One Gemini HTTP 503 and one unavailable fusion motivated fallback improvements. Keyword checks are not a comprehensive hallucination metric. Import the JSON in the analytics page without additional API calls.

## Security and limitations
Single-owner password gate, process-local POST rate limits, message length bounds, loopback-bound ports and browser origin checks. No multi-tenant access controls; anyone given the demo password can see all demo records and use quota. Use only synthetic customer data. Do not expose plain HTTP over the internet; use HTTPS or a private SSH tunnel. Quotas are not billing caps. Database credentials are development-only, isolated on the Docker network; change them for production. No external meeting or email scheduling. Hybrid ranking scores are not probabilities. Cloud deployment is not yet verified.

## Deployment
On an existing Linux VM with Docker Compose, clone the repository, configure `.env`, run setup and start Compose. Keep ports bound to localhost. For private remote access use `ssh -L 5173:127.0.0.1:5173 user@server`, then open localhost:5173. For a public HTTPS demo, configure a domain pointing to the VM and a host reverse proxy such as Caddy (`your-domain.example { reverse_proxy 127.0.0.1:5173 }` using normal multiline Caddyfile syntax). Restrict inbound ports to SSH/HTTPS and HTTP for certificate issuance. Never publish API keys or demo password in README. Free VM availability is not guaranteed; local Docker and GitHub require no hosting purchase.
