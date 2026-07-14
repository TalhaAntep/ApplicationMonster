# OpenRoles

<div align="center">
  <p><strong>Zero-cost hybrid multi-agent job scout & career automation system</strong></p>
  <p>Track company career pages, score openings against your profile, and list the roles that actually fit.</p>

  [![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
  [![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
  [![Playwright](https://img.shields.io/badge/Playwright-Browser_Agent-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)](https://playwright.dev/)
  [![Gemini](https://img.shields.io/badge/Google_Gemini-2.5_Flash-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)
  [![Docker](https://img.shields.io/badge/n8n_Optional-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)](https://n8n.io/)
</div>

---

## Table of Contents

1. [About the Project](#about-the-project)
2. [Key Features](#key-features)
3. [System Architecture](#system-architecture)
4. [Tech Stack](#tech-stack)
5. [Installation & Setup](#installation--setup)
6. [Directory Structure](#directory-structure)
7. [How It Works](#how-it-works)
8. [Disclaimer](#disclaimer)

---

## About the Project

**OpenRoles** is a local-first career automation stack designed to run at **near-zero recurring cost**. Instead of brittle CSS selectors, it uses a hybrid approach:

- A **FastAPI local bridge** that stores company pages, job deltas, and match results
- A **scout cycle** that detects career-page changes
- An **LLM evaluator** (Gemini / Groq / OpenRouter fallbacks) that scores role fit against your profile and drafts language-aware answers
- Optional **browser-use + Playwright** automation for form filling when you explicitly trigger it

The goal is not blind spam-applying. The system is built around **human-in-the-loop** review: scout → score → review → apply.

---

## Key Features

### 1. Career page delta monitoring
Tracks configured company career pages and only forwards roles when content meaningfully changes.

### 2. Profile-aware suitability scoring
Compares each listing against `user_profile.json` skills, experience, and location/visa rules.

### 3. Dynamic bilingual response drafting
If a form question is Turkish, answers are generated in Turkish; if English, in English.

### 4. Local FastAPI control plane
Health checks, company CRUD, manual scout triggers, and a lightweight review UI served from the bridge.

### 5. Vision/context browser agent (optional)
Uses `browser-use` + Playwright to interact with application forms without relying only on brittle DOM selectors.

### 6. Free-tier LLM fallbacks
Primary Gemini Free Tier, optional Groq / OpenRouter keys for resilience.

---

## System Architecture

```mermaid
flowchart TD
    Cron[Scheduler / Manual Trigger] --> Scout[Scout Cycle]
    Scout --> Delta{Page changed?}
    Delta -->|No| Idle[Skip]
    Delta -->|Yes| LLM[LLM Suitability + Language Router]
    LLM --> DB[(Local SQLite jobs DB)]
    DB --> UI[Review Dashboard]
    UI -->|Approved apply| Agent[Browser-Use + Playwright]
    Agent --> Site[Company Career / ATS Form]
    LLM -.-> TG[Optional Telegram Alerts]
```

---

## Tech Stack

| Layer | Tools |
|---|---|
| API / bridge | FastAPI, Uvicorn, Pydantic |
| Browser automation | Playwright, browser-use |
| Intelligence | Google Gemini 2.5 Flash (+ optional Groq / OpenRouter) |
| Storage | SQLite (`jobs.db`, gitignored) |
| Config | `.env`, `user_profile.json`, `companies.json` |
| Optional orchestrator | n8n Community Edition |

---

## Installation & Setup

### Prerequisites

- Python 3.11+
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
- (Optional) Chrome/Chromium for headed browser automation

### 1. Clone & create virtualenv

```bash
git clone https://github.com/TalhaAntep/OpenRoles.git
cd OpenRoles
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r local_bridge/requirements.txt
playwright install
```

### 2. Configure environment & profile

```bash
cp .env.example .env
cp user_profile.example.json user_profile.json
cp companies.example.json companies.json
```

Edit:

- `.env` → add `GEMINI_API_KEY` (and optional fallbacks)
- `user_profile.json` → your real profile
- Place your CV at `./cv.pdf` (or update `CV_PATH`)
- `companies.json` → real career page URLs you want to monitor

### 3. Start the local bridge

```bash
python local_bridge/run_server.py
```

- API / UI: http://127.0.0.1:8000
- Health: http://127.0.0.1:8000/health
- Manual scout: `POST http://127.0.0.1:8000/api/check`

### 4. Run a one-off scout (optional)

```bash
python local_bridge/run_scout.py
```

---

## Directory Structure

```
OpenRoles/
├── local_bridge/
│   ├── main.py           # FastAPI app + review UI
│   ├── scout.py          # Career page delta monitor
│   ├── llm.py            # Gemini / fallbacks
│   ├── db.py             # SQLite helpers
│   ├── config.py         # Env + paths
│   ├── run_server.py     # Entrypoint
│   └── requirements.txt
├── companies.example.json
├── user_profile.example.json
├── .env.example
├── project.md            # Full architecture notes
└── README.md
```

---

## How It Works

1. **Configure** companies + profile + CV.
2. **Scout** fetches career pages and hashes content.
3. **On delta**, listings are scored by the LLM against your profile and location rules.
4. **Suitable jobs** land in the local DB / review UI.
5. **You approve** what to pursue; optional browser agent can assist with form filling.
6. **Telegram** (optional) can notify you when new suitable roles appear.

For deeper design notes, see [`project.md`](./project.md).

---

## Disclaimer

- Respect each employer’s Terms of Service and application rules.
- Automated form submission can get accounts restricted — prefer human review.
- Keep API keys and personal CV/profile files private (they are gitignored by default).
- This project is provided as-is for personal productivity experimentation.

---

## License

MIT
