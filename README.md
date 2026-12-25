# VyaparMitra AI 4.0

VyaparMitra AI is a Flask-based business companion for Indian vendors. It uses IBM watsonx.ai with Meta Llama 3.3 70B, SQLite and local BM25 RAG.

## Six Dashboard Agents

The application has exactly six section agents. Each has a dedicated module, role instruction and enforced tool allowlist under `services/agents/`.

| Dashboard section | Page / chat endpoint | Agent module | Responsibility |
|---|---|---|---|
| Overview | `/dashboard` · `/api/agents/overview/chat` | `overview.py` | Read-only dashboard totals, authorized sales/inventory/udhaar summaries and insights |
| AI Saathi | `/assistant` · `/api/agents/ai_saathi/chat` | `ai_saathi.py` | Vendor conversation, Hindi/Hinglish/English guidance and BM25/RAG; section operations are routed by the orchestrator |
| Inventory | `/inventory` · `/api/agents/inventory/chat` | `inventory.py` | Inventory reads, adds, edits, deletes, stock and low-stock checks |
| Sales Ledger | `/sales` · `/api/agents/sales/chat` | `sales.py` | Manual and conversational sales recording, ledger and sales totals |
| Udhaar | `/udhaar` · `/api/agents/udhaar/chat` | `udhaar.py` | Credit customers, balances, repayments, transaction history and audit |
| Profile | `/profile` · `/api/agents/profile/chat` | `profile.py` | Authenticated vendor profile and supported preferences |

`services/orchestrator.py` is the central router and cross-agent coordinator. Its registry contains exactly these six agents; it sends section operations only to the owning agent and combines verified results for cross-section requests. All use the single IBM watsonx.ai client in `services/watsonx.py` (Meta Llama 3.3 70B). No additional model integrations are created.

Each dashboard page displays its own section agent panel. The authenticated `/api/agents/<agent_name>/chat` endpoint locks non-conversational requests to that agent's allowlist; AI Saathi can still delegate through the orchestrator. Chat history is stored and displayed per agent. `/api/chat` remains available for compatibility. Microphone and speech playback use browser Web Speech APIs where supported; voice input requires HTTPS or localhost and falls back to editable text.

The Sales Agent recognizes clear English, Hindi and Hinglish sale amounts, previews the amount for confirmation, and records the confirmed entry in the authenticated vendor's sales ledger. Item, quantity and customer details are optional; confirmation retries are idempotent.

The existing authorized, parameterized SQLite operations in `services/agent.py` are lower-level business services, not an additional AI agent or dispatcher.

## Security and Operations

- Authentication and authorization remain in Flask.
- New accounts are created only after email OTP verification. Delivery uses configured SMTP; without SMTP credentials the application explicitly blocks registration rather than claiming an email was sent.
- OTPs are random, hashed before storage, expire after a configurable short interval, have attempt and resend limits, and are rate-limited per client IP.
- SQLite queries filter business data by authenticated vendor ID.
- Mutating routes and agent operations use input validation.
- Record-sale, inventory-delete and udhaar operations require explicit confirmation.
- Database operations are transactional where supported and rollback on failure.
- Important operations are written to the activity/audit records.
- API keys remain server-side in `.env`.
- Frontend script does not contain credentials or private configuration.

## Image Upload

General-purpose image upload remains available for preview and storage. Granite Vision and Replicate are not active components, and no automatic image understanding is claimed. If an image is submitted, the application reports that image understanding is unavailable and continues with text-only chat.

## Setup

Before deploying schema updates, stop the application and back up
`instance/vyaparmitra.db`. The OTP changes add only pending-registration and
rate-limit tables; existing vendor and business records are retained.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
py app.py
```

Open `http://127.0.0.1:5000`.

## Environment

```env
WATSONX_API_KEY=your-ibm-cloud-api-key
WATSONX_PROJECT_ID=your-watsonx-project-id
WATSONX_URL=https://au-syd.ml.cloud.ibm.com
WATSONX_MODEL_ID=meta-llama/llama-3-3-70b-instruct
FLASK_SECRET_KEY=replace-with-a-long-random-secret-string
FLASK_DEBUG=false
PORT=5000

# Required to enable email OTP registration
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM_EMAIL=accounts@example.com
SMTP_USE_SSL=false

# Optional OTP policy
OTP_TTL_SECONDS=300
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
OTP_IP_MAX_REQUESTS=5
OTP_IP_WINDOW_SECONDS=3600
```

`SMTP_USE_SSL=false` uses STARTTLS (normally port 587); set it to `true` for implicit TLS (normally port 465). Set `FLASK_SECRET_KEY` to a unique random value of at least 32 characters; OTP configuration rejects the development fallback and example placeholder. Do not commit credentials. Email delivery has not been verified until valid provider settings are added to `.env`.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest tests/test_app.py -q
```

Tests cover existing Flask functionality, visible section panels, section-specific endpoint routing, OTP registration controls, agent tool execution, voice-control wiring, vendor isolation and permission boundaries. Only report a test pass after executing the suite.

## Main Features

- Vendor login and registration
- Email-verified vendor registration (SMTP configuration required)
- Inventory and stock management
- Sales ledger and totals
- Udhaar customer and repayment management
- Dashboard analytics
- Profile management
- Hindi, Hinglish and English chat
- Browser microphone input and response playback where supported
- Local BM25 RAG
- Server-side upload storage
