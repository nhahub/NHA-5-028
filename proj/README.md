# Banking Assistant

A conversational AI banking assistant built with Python, Streamlit, Databricks SQL and (optionally) OpenAI.

Anyone can chat about general banking topics without logging in. Personal information (accounts,
transactions, spending, risk score) is only shown after the customer authenticates, and every
personal-data query is tied to the logged-in customer on the backend.

## Features

- Natural-language chat with conversation memory and follow-up questions
- Public banking questions answered without login
- Inline login card that appears only when private data is requested; the original question is
  answered automatically after login
- Accounts (20 per page, working Previous/Next, total pages and total count)
- Transactions (latest, by category, by date range) and per-currency spending totals
- Customer profile and risk score cards
- Honest limitations: no account balance is shown, because the data model has no reliable balance field
- Works without an OpenAI key (rule-based fallback), with identical security rules

## Architecture

```
proj/
├── app.py                 Streamlit entrypoint (thin)
├── config.py              Table names, timeouts, limits, env vars
├── database.py            Databricks OAuth connection + fetch_all() helper
├── exceptions.py          Domain errors with user-safe messages
├── auth/
│   ├── session.py         AuthSession (read-only customer_id, idle + absolute timeout)
│   └── service.py         PBKDF2 verification, lockout, uniform failure behaviour
├── banking/
│   ├── models.py          Typed results (Page, Account, Transaction, ...)
│   ├── service.py         Business logic; every function requires an AuthSession
│   └── categories.py      Friendly transaction kinds -> real database values
├── ai/
│   ├── tools.py           Allow-listed tools (none accept a customer argument)
│   ├── orchestrator.py    OpenAI tool-calling loop, falls back on any failure
│   ├── fallback.py        Rule-based mode (no API key / API down)
│   └── prompts.py         System prompt
├── ui/                    styles, state, sidebar, chat, login, components
├── scripts/inspect_schema.py   Read-only schema and data inspector
├── tests/                 61 unit tests (mocked database and AI client)
├── legacy_app.py          The original app, kept for reference
└── create_demo_credentials.py, complete_demo_credentials.py, check_customers.py
```

Data flow: `UI -> ChatAssistant -> tools -> banking.service -> database`.

## Security model

- The AI never chooses a customer. Tools have no customer parameter; the customer ID comes only
  from the server-side `AuthSession`. Unexpected arguments (including any customer ID) are rejected.
- `banking.service` has no public function with a `customer_id` parameter (enforced by a test).
  Every query filters on the session's customer ID.
- No arbitrary SQL. All values are passed as query parameters.
- Passwords are PBKDF2-HMAC-SHA256 with per-user salts and are compared in constant time.
  The app stores no plaintext passwords and logs none.
- Login lockout: 5 failures locks that customer ID for 5 minutes.
  This is in memory, so it resets when the app restarts.
- Sessions expire after 15 minutes idle or 8 hours total. Logout or expiry deletes every chat
  held during a login.
- All database text shown in HTML is escaped.

## Installation

Requirements: Python 3.10+, a Databricks SQL Warehouse, and the existing demo tables.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

## Environment variables (`.env`)

| Variable | Required | Purpose |
|---|---|---|
| `DATABRICKS_SERVER_HOSTNAME` | yes | Workspace hostname |
| `DATABRICKS_HTTP_PATH` | yes | SQL Warehouse HTTP path |
| `OPENAI_API_KEY` | no | Enables full AI mode. Without it the app uses the fallback. |
| `OPENAI_MODEL` | no | Default `gpt-4o-mini` |
| `SESSION_IDLE_TIMEOUT` | no | Seconds, default 900 |
| `SESSION_MAX_AGE` | no | Seconds, default 28800 |
| `MAX_FAILED_LOGINS` | no | Default 5 |
| `LOCKOUT_SECONDS` | no | Default 300 |

Never commit `.env` or `demo_credentials.csv` (both are in `.gitignore`).

## Databricks configuration

- Authentication: OAuth (`databricks-oauth`), unchanged. A browser login may appear on first connect.
- Catalog `banking_sys_depi`; schema `gold` (dimension and fact tables); schema `default`
  (`demo_customer_credentials`).
- To inspect the live schema and data distributions (read-only):
  `python -m scripts.inspect_schema`

## OpenAI configuration

Add `OPENAI_API_KEY=...` to `.env` and restart. The sidebar then shows "AI mode: on".
In AI mode, results for the logged-in customer are sent to OpenAI so it can explain them.
In basic mode nothing leaves your environment.

## Running

```
streamlit run app.py
```

## Testing

```
python -m unittest discover -s . -p "test_*.py" -t .
```

Unit tests use a mocked database and a fake AI client, so they need no network. They cover
authentication, lockout, session expiry, ownership enforcement, pagination, filters, tool
security, AI fallback behaviour, logout cleanup and HTML escaping. The interface itself is
checked with the manual checklist (login, wrong password, pagination, logout, lockout,
connection failure).

## Known limitations

- Chat history is kept per browser session only and is lost on refresh.
- No balances: there is no reliable balance or opening-balance field.
- The risk score is shown as stored; its direction (higher = better or worse) is not documented in the data.
- Do not re-run the credential scripts: they are for one-time setup and the credentials already exist.
- `demo_credentials.csv` holds plaintext demo passwords. Keep it out of shared or deployed environments.
