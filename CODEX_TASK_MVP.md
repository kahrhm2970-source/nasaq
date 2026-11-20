# CulturaMatch — Minimal Working AI Agent + Matching Engine

**Owner:** Agent + Matching. **Goal:** runnable end-to-end MVP for AgentX Round 1.  
**Authoritative source:** the team's current Contract v1.1 (`contract_v1_1.schema.json`) and existing team SQLite/JSON fixtures. The original `CODEX_TASK.md` and implementation guides are reference specifications; this document sets **execution priority**, not a new schema.

## Priority and success criteria

Build a small solution that actually runs before adding complexity. The first demo must:

1. Accept an Arabic cultural-project description (documentary about Najdi architectural heritage in Riyadh; 15 minutes, script complete, filming/sound/editing needed, SAR 100,000, 90 days, one end-to-end provider).
2. Analyze the text into explicit, inferred, and completed requirements using an LLM when configured; map needs to **real catalog service codes**.
3. Return proposed requirements and **pause for confirmation**. Demo CLI may prompt the human; do not silently auto-confirm in the production service.
4. After confirmation, select `project_level` or `service_level`, call the real deterministic matching tool functions against the team's synthetic SQLite data, and inspect returned candidate evidence.
5. Decide based on the actual tool result whether another allowed search is needed (narrow tag search → broader portfolio-aware search when justified; no automatic second search if first result is sufficient).
6. Present evidence-backed recommendations and honestly mark `budget`, `deadline`, `availability` as `unknown` unless verified. Produce a schema-valid Contract v1.1 `MatchResult` and truthful sequential `AgentEvent` entries.
7. Exit safely with no results if no provider qualifies. Never invent provider identities, capabilities, prices, quotes, or tool activity.

## Implementation order (small vertical slice first)

**0. Inspect and protect team work**
- Read `README.md`, `00_Shared_Contract/`, `04_AI_Agent/`, `03_Matching_Engine/`, `shared/`, `nasaq_contract/`, `docs/`, existing `agent/`, `matching/`, and tests. Some folders may contain docs rather than executable code.
- Identify the canonical contract schema and existing SQLite file; do not assume ZIP fixture paths equal current repo paths.
- Do **not** overwrite shared data, contract versions, backend, frontend, or another teammate's files. If the contract in the repo differs from ZIP fixtures, report the discrepancy and use the current team-authorized schema.
- Work on a dedicated Git branch; do not commit automatically unless explicitly requested.

**A. Minimal engine in `matching/`**
- Read-only SQLite repository using existing dataset; parameterized queries (no LLM-generated SQL).
- `search_providers(filters, search_mode)`, `inspect_provider(provider_id)`, `rank_candidates(...)`, `search_alternatives(...)` with typed inputs/outputs. `search_mode` supports `tag_only` and `portfolio_and_capabilities` based on real portfolio/service records.
- Deterministic score: service coverage + relevant portfolio + delivery fit + city, fixed documented weights; stable tie break. Filter known hard failures. Preserve unknowns. `service_level` is ranked by service, not by total project budget.
- Simple offline CLI to show candidate IDs and evidence. Verify `PROV-F-003` can be found by appropriate portfolio-aware expansion in provided film fixture, if that record exists in the team's canonical data.

**B. Minimal single agent in `agent/`**
- `analyze_project(request)` returns structured candidate requirements and stops before matching.
- `run_matching(confirmed_project, matching_tools, run_id, event_sink=None)` orchestrates genuine LLM tool calls. Wrap engine functions in approved tools. Use tool outputs, not model memory, to construct final recommendations.
- Prefer supported current OpenAI Agents SDK if installed; otherwise a small supported tool-calling loop. Make model configurable with `OPENAI_MODEL`, API key via `OPENAI_API_KEY` environment variable, never hardcode secrets.
- Maximum 8 tool calls, 2 search revisions; stop on good-enough match, exhausted tools, error, or need for user decision.
- Event types and statuses MUST match the team's Contract v1.1, no invented `running` `MatchResult.run_status`.

**C. Verify and hand off**
- Offline tests: search+ranking+evidence validity, no fabricated values, confirmed-only requirements, initial-hit no-replan, weak-hit replan, no-match, tool failure, valid schema serialization. Offline tests should use stubbed model decisions and must be labeled as such.
- At least one optional **live** agent demo with an API key: actual LLM tool selection, tool return, recommendation, event log. If no key is available, say "Live LLM test not run" — never claim it passed.
- Provide `python -m matching.demo` and `python -m agent.demo` (or documented equivalent) plus `pytest` commands, with their outputs in completion report.
- Write `docs/BACKEND_HANDOFF.md` documenting import paths, `AgentService` calls, user-confirmation boundary, event sink, errors, and sample contract-valid output. Do not implement an independent FastAPI server.

## Explicitly deferred until MVP passes

Do not add vector DB, RAG, embeddings, multi-agent swarm, elaborate ranking optimization, web scraping, third-party provider outreach, UI, bookings, payment, RFQs, or nonessential infrastructure.

## Files to modify

Normally only `agent/`, `matching/`, relevant tests, minimal dependency/CLI configuration, and `docs/BACKEND_HANDOFF.md`. Preserve the rest. If a needed change outside that scope is unavoidable, explain it before applying.

## Final delivery report

Report exactly: (1) files created, (2) commands run and results, (3) confirmed live LLM tool behavior vs stub behavior, (4) contract compatibility, (5) demo command, (6) missing capabilities/risks. Do not stop after writing a plan — implement, run and fix.
