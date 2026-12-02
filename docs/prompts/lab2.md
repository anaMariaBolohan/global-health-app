# Lab 2 — AI Prompts Log

Every prompt used to design, generate, or refine code for Lab 2 is recorded below in chronological order, together with the resulting files, commits, and manual verifications/adjustments.

## Prompt 1 – Raw data extractors (WHO GHO, World Bank, Our World in Data)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Implement Lab 2 step by step for my Malaria in Sub-Saharan Africa project. Start with the raw data extractors (`etl/extract_who.py`, `etl/extract_worldbank.py`, `etl/extract_owid.py`) that cache responses under `data/raw/who/`, `data/raw/worldbank/`, and `data/raw/owid/`, validate response envelopes (`WhoApiError`, `WorldBankApiError`, `OwidApiError`), return `(path, url)`, and provide `*_for_year()` variants."
- Result: Created `etl/extract_who.py`, `etl/extract_worldbank.py`, `etl/extract_owid.py`, and initialized `docs/prompts/lab2.md` (commit: `Lab 2: raw data extractors (WHO, World Bank, OWID)`).
- Your changes: Added exponential-backoff retry handling for intermittent WHO GHO 503 responses and switched World Bank pagination from `per_page=20000` to `per_page=1000` after observing a read timeout on `SH.MLR.INCD.P3` during live endpoint testing.
