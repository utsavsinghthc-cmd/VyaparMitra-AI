# VyaparMitra AI

A business workspace for Indian street vendors and small businesses, designed and developed by **Utsav Singh** with **Rising Code Brain**.

VyaparMitra AI keeps inventory, sales, customer credit and practical guidance in one Flask application. It retains the existing SQLite business data, local BM25 retrieval, six purpose-specific agents and optional IBM watsonx.ai / Meta Llama 3.3 70B integration.

> IBM watsonx.ai and Meta Llama are technology attributions only. VyaparMitra AI is not an official IBM product and is not endorsed by IBM.

## Product preview

The public landing page includes an interactive, non-live workspace preview and a summary of all six agents. It does not contain customer data.

![VyaparMitra AI landing page](docs/screenshots/landing-page.png)

## Six dedicated agents

| Agent | Workspace | What it does |
|---|---|---|
| Overview Agent | `/dashboard` | Read-only sales, stock and udhaar summaries based on the signed-in vendor's records. |
| AI Saathi Agent | `/assistant` | Hindi, Hinglish and English conversation, local BM25/RAG guidance and source references. |
| Inventory Agent | `/inventory` | Vendor-scoped product search and management, low-stock checks and inventory valuation. |
| Sales Ledger Agent | `/sales` | Daily/monthly sales ledger, confirmed conversational entries, supported stock deductions and CSV export. |
| Udhaar Agent | `/udhaar` | Customer credit, partial repayments, pending balances and payment reminders. |
| Profile Agent | `/profile` | Authenticated vendor and business details, language preferences and account settings. |

Each agent has a dedicated workspace and an explicit tool allowlist. The centralized orchestrator routes section-specific work to its owning agent; the model cannot issue SQL. Write operations are validated server-side, vendor-scoped, and require confirmation where supported. Results are reported only after the backend completes the operation.

## Architecture

```text
Browser (responsive Flask templates + vanilla JavaScript)
  ├── Public landing page and six authenticated agent workspaces
  ├── Flask routes: auth, CSRF, validation, analytics, exports
  └── Central agent orchestrator
        ├── Overview / AI Saathi / Inventory
        ├── Sales Ledger / Udhaar / Profile
        ├── Parameterized SQLite services (vendor-scoped)
        └── Optional IBM watsonx.ai client (Meta Llama 3.3 70B)

Local knowledge base → BM25 retrieval → AI Saathi source references
SQLite → vendor, inventory, sales, udhaar, chats and audit records
```

The watsonx.ai client is configured server-side only. If its credentials are absent or the service is unavailable, the application must not claim that a model response or action succeeded. Browser speech uses native Web Speech APIs where available. Image upload supports preview/storage; no image-understanding capability is claimed.

## Features

- INR formatting, Indian date presentation and Hindi/Hinglish-friendly interactions.
- Database-backed business summaries and responsive seven-day sales chart.
- Inventory purchase cost and profit estimates only where cost data is known.
- Transactional itemized sales stock updates, retry protection and CSV export.
- Credit balances, repayment tracking and user-triggered reminder copy.
- Light/dark themes, collapsible desktop navigation and mobile bottom navigation.
- OTP-verified registration when SMTP delivery is configured.
- Source references displayed with AI Saathi knowledge-base responses.
- Health endpoint at `/health`.

## Screenshots

The landing page preview is illustrative only; its sample cards do not show live business records. Authenticated workspace screenshots should only be added using synthetic test data.

## Requirements

- Python 3.11 or newer
- SQLite (included with standard Python builds)
- IBM watsonx.ai credentials only if model-backed responses are desired
- SMTP credentials only if email OTP registration is desired

## Local setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set FLASK_SECRET_KEY to a unique random value.
python app.py
```

Open `http://127.0.0.1:5000`. Registration requires working SMTP settings; without them the app explicitly prevents claiming that an OTP was sent. For local testing, use the test suite's temporary test accounts rather than real vendor records.

## Environment variables

Copy [.env.example](.env.example); never commit `.env` or paste credentials into client-side code.

| Variable | Required | Purpose |
|---|---:|---|
| `FLASK_SECRET_KEY` | Production | Unique random secret of at least 32 characters. |
| `APP_ENV` | Production | Set to `production` to enforce production secret validation and secure cookie defaults. |
| `SESSION_COOKIE_SECURE` | HTTPS deployments | Defaults to true in production; set false only for local HTTP development. |
| `WATSONX_API_KEY` | Optional | Server-side IBM Cloud API key. |
| `WATSONX_PROJECT_ID` | Optional | watsonx.ai project ID. |
| `WATSONX_URL` | Optional | watsonx.ai service URL. |
| `WATSONX_MODEL_ID` | Optional | Defaults to `meta-llama/llama-3-3-70b-instruct`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Registration | SMTP provider details for verified account registration. |
| `SMTP_USE_SSL` | Optional | `false` uses STARTTLS; `true` uses implicit TLS. |
| `DATABASE_PATH` | Persistent deploys | Absolute path for SQLite DB on a durable volume or persistent user directory. |
| `UPLOADS_DIR` | Persistent deploys | Absolute path for user uploads; keep outside the public source tree. |
| `BACKUP_DIR` | Persistent deploys | Absolute path for database backups on durable storage. |
| `LOG_FILE` | Optional | Log destination; standard output is also enabled. |
| `PORT` | Host-dependent | Listening port provided by the WSGI host. |

OTP policy can be adjusted with `OTP_TTL_SECONDS`, `OTP_RESEND_COOLDOWN_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_IP_MAX_REQUESTS` and `OTP_IP_WINDOW_SECONDS`. Login form attempts are capped per client IP with `LOGIN_IP_MAX_ATTEMPTS` and `LOGIN_IP_WINDOW_SECONDS`; the limit is shared across workers through SQLite and returns HTTP 429 with `Retry-After`. Keep defaults unless there is a specific security-reviewed need.

## Production WSGI deployment

`wsgi.py` exposes `app`, `requirements.txt` includes Gunicorn, and the `Procfile` supplies a production command:

```text
gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 120 wsgi:app
```

Set `APP_ENV=production`, `FLASK_SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, and SMTP/IBM settings as needed in the host's secret manager. Set `DATABASE_PATH`, `UPLOADS_DIR`, `BACKUP_DIR` and `LOG_FILE` to paths on storage that survives application restarts and redeployments. Back up the database before applying schema upgrades.

**SQLite persistence is a host capability, not a setting.** Do not use an ephemeral container filesystem for the database or uploads. A free-tier Python host may offer persistent home-directory files, but check its current plan, sleeping/uptime limits, outbound HTTPS policy to the configured IBM endpoint, SMTP policy and data-retention terms before deployment. If the selected host does not provide durable writable storage, choose a host plan with a persistent disk or migrate to a supported managed persistent database before using real vendor data. This repository does not claim that an unverified free tier is production-ready.

Check `/health` after deployment. It tests database access and reports configuration status without returning credentials. Register no real vendors and do not upload real business data until the host's persistence, backups, SMTP delivery, outbound watsonx access, HTTPS and recovery procedures have been verified.

## GitHub Pages landing page

The static site source is in [`docs/`](docs/). The Pages workflow publishes it independently; GitHub Pages does not run Flask. Once the Flask app is hosted on HTTPS, configure the repository variable `WORKSPACE_URL` to its origin (for example `https://app.example.com`) and rerun **Publish landing page**. The static site's login, registration and Launch Workspace links then point to that backend. Without the variable, links clearly report that the secure workspace URL is not configured.

## Tests and CI

Run the application suite:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_app.py -q
```

GitHub Actions runs the same suite on pushes to `main` and pull requests. Tests use isolated temporary SQLite databases and fake model responses; they do not call IBM or SMTP services.

The tests cover authentication/OTP controls, CSRF, agent routing and tool boundaries, vendor isolation, inventory and sales workflows, stock deduction and rollback, udhaar, profile, source references, analytics, CSV safety and health behavior. Browser speech availability and third-party hosting behavior require separate manual verification.

## Data and security notes

- Back up `instance/vyaparmitra.db` before running schema migrations on an existing installation. Migrations are additive; retain the backup until the updated app is verified.
- The default `.gitignore` excludes environment files, private DBs, uploads, logs, backups and Python environments. `.env.example` contains placeholders only.
- Do not deploy real vendor records to GitHub Pages or a public demo.
- Never share vendor account data, passwords, OTPs, API credentials or private database files.
- The health endpoint does not expose API keys. Do not enable Flask debug mode in production.
