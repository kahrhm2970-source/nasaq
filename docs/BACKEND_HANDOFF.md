> **وثيقة تاريخية** — تصف مرحلة سابقة للتعديلات المؤرخة 2026-12-07 وقد لا تطابق الكود الحالي. المرجع الحالي: [README.md](../README.md) و[docs/ARCHITECTURE.md](ARCHITECTURE.md).

# Matching and agent MVP handoff

## Run locally

From the repository root with Python 3.10 or newer:

```sh
python -m matching.demo
python -m agent.demo --offline
python -m agent.demo --offline --scope editing
python -m pip install -r requirements.txt pytest httpx
python -m pytest -q
```

Type `y` after reviewing the proposal to approve its explicit open requirements and proposed delivery preference. The documentary has a completed script, three explicit open services and three inferred proposals. The CLI leaves the inferred proposals pending. The editing example exercises the complete recommendation path and returns `PROV-011C`, backed by `PF-011C-01`.

Set `OPENAI_API_KEY` in the environment and run `python -m agent.demo --scope editing` for a live test. Omit `--scope editing` for the full Arabic documentary. `OPENAI_MODEL` defaults to `gpt-4.1-mini`. The live integration uses Chat Completions function calling and passes SQLite tool results back in tool messages. [OpenAI function calling guide](https://developers.openai.com/api/docs/guides/function-calling)

Both demo commands accept `--db PATH`. They also use `CULTURAMATCH_DB` if set, or an existing `backend/demo_culturamatch.sqlite`. With none of those, the CLI initializes a temporary database using the checked-in fixture and backend importer. The engine opens existing SQLite files read-only.

## Service calls and confirmation

```python
from agent.service import AgentService
from matching.sqlite_tools import MatchingTools

service = AgentService()
proposal = service.analyze_project({"id": project_id, "description_ar": description})

# Persist and show the proposal. In a later request, load the user's saved decision.
result = service.run_matching(
    confirmed_project,
    MatchingTools(db_path),
    run_id,
    event_sink=save_event,
)
```

The backend owns confirmation and persistence. Store the user's approved requirement states and delivery preference before setting `confirmation_status` to `confirmed`. Pass the saved project with its analyzed context, id, and requirements. Each requirement has a `service_code`, `source`, `state` and optional `note`. Only `confirmed` services reach retrieval and ranking. Resolve any clarifying question or `unsure` preference before starting a run. `end_to_end` routes to `project_level` and `specialists` routes to `service_level`.

`event_sink` receives each JSON-compatible event dict synchronously. The result includes the same event sequence, starting at 1. For a database-backed sink, create the run record before calling `run_matching` and use `(run_id, sequence)` as the event key. A sink exception propagates to its caller. Offline model decisions have `is_simulated: true` and null timestamps even though SQLite tools execute.

Catch input `ValueError` for invalid analysis requests or missing decisions and `agent.model.ModelError` for analysis or API configuration failures. Matching tool or model failures return `run_status: failed` with an empty recommendation list and any events recorded before the failure. Missing confirmed services or project type produces `needs_input`. The agent permits at most eight tool calls and one revision from the narrow search to portfolio-aware retrieval.

The engine reuses the repository's fixed ranking policies. For documentary work, service coverage, relevant portfolio, integrated delivery and city contribute 35%, 30%, 25% and 10%, respectively. The exhibition policy uses 40%, 25%, 25% and 10%. Service-level ranking drops delivery and renormalizes the weights, evaluates each confirmed service independently, and omits the total project budget from its checks. Provider ID and target service code break ties. A published minimum price above the project budget can rule out a provider, and a minimum within budget leaves the actual scope cost unknown.

## Contract and data

This checkout has the Contract v1.1 PDF and `nasaq_contract.validation.validate_match_result`. The shared JSON Schema and shared data bundle are absent. Output follows the PDF field names, and the offline tests check serialized results, event ordering and evidence ownership with the repository's semantic validator. Run full JSON Schema validation when the shared bundle is available. The SQLite adapter expects the checked-in backend table layout.

The checked-in film fixture calls the heritage provider `PROV-003F`. The engine can find it through portfolio expansion. The fixture's broad `production.film` code provides no individual cinematography or location-sound evidence, so the full documentary currently returns `no_suitable_match`. Exact old fixture aliases for editing, scripting and exhibition design are normalized to the PDF catalog codes. Provider type remains null when the SQLite row has no such field.

Example offline editing result in the PDF-derived shape:

```json
{
  "contract_version": "1.1",
  "project_id": "demo-editing",
  "run_id": "example",
  "run_status": "completed",
  "matching_mode": "service_level",
  "is_synthetic_demo": true,
  "requirements": [
    {
      "service_code": "film.editing",
      "source": "explicit",
      "state": "confirmed",
      "note": ""
    }
  ],
  "agent_events": [
    {
      "run_id": "example",
      "sequence": 1,
      "event_type": "plan",
      "tool_name": null,
      "summary_ar": "بدء المطابقة للخدمات المعتمدة.",
      "reason_summary_ar": "تم اعتماد نطاق المشروع ونموذج التنفيذ.",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    },
    {
      "run_id": "example",
      "sequence": 2,
      "event_type": "tool_call",
      "tool_name": "search_providers",
      "summary_ar": "اكتمل تنفيذ search_providers. عدد السجلات: 1.",
      "reason_summary_ar": "",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    },
    {
      "run_id": "example",
      "sequence": 3,
      "event_type": "tool_call",
      "tool_name": "rank_candidates",
      "summary_ar": "اكتمل تنفيذ rank_candidates. عدد السجلات: 1.",
      "reason_summary_ar": "",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    },
    {
      "run_id": "example",
      "sequence": 4,
      "event_type": "evaluate",
      "tool_name": null,
      "summary_ar": "عدد نتائج الترتيب المؤهلة: 1.",
      "reason_summary_ar": "",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    },
    {
      "run_id": "example",
      "sequence": 5,
      "event_type": "tool_call",
      "tool_name": "inspect_provider",
      "summary_ar": "اكتمل تنفيذ inspect_provider. عدد السجلات: 1.",
      "reason_summary_ar": "",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    },
    {
      "run_id": "example",
      "sequence": 6,
      "event_type": "finish",
      "tool_name": null,
      "summary_ar": "اكتملت المطابقة بناءً على الأدلة المتاحة.",
      "reason_summary_ar": "",
      "status": "completed",
      "is_simulated": true,
      "timestamp": null
    }
  ],
  "recommendations": [
    {
      "provider_id": "PROV-011C",
      "provider_name": "مونتير وثائقي 011C (تجريبي)",
      "provider_type": null,
      "base_city": "Riyadh",
      "recommendation_type": "primary",
      "target_service_code": "film.editing",
      "covered_service_codes": [
        "film.editing"
      ],
      "gap_service_codes": [],
      "technical_fit_score": 100.0,
      "reasons": [
        "يقدّم الخدمة film.editing حسب ملف الجهة",
        "عمل سابق PF-011C-01 من نوع documentary يغطي: film.editing",
        "مقرها في Riyadh حسب السجل"
      ],
      "tradeoffs": [
        "budget: unknown — السعر غير مثبت (قد يتطلب عرضاً مخصصاً)",
        "availability: unknown — لا يوجد تاريخ توفر مؤكد",
        "deadline: unknown — مدة التنفيذ غير مثبتة"
      ],
      "constraint_checks": {
        "budget": "unknown",
        "availability": "unknown",
        "city": "met",
        "deadline": "unknown"
      },
      "evidence_refs": [
        "PF-011C-01"
      ]
    }
  ],
  "stop_reason_ar": "اكتملت المطابقة بناءً على الأدلة المتاحة."
}
```

## FastAPI integration

Set `OPENAI_API_KEY` before starting the server, then run
`python -m uvicorn backend.app.main:app`. Optionally set `OPENAI_MODEL`.
The server uses `AgentService` to analyze project descriptions and perform
matching with the configured SQLite database. When the key is absent, FastAPI
uses the existing keyword-based demo. Its rules drive real SQLite tools, and
its API events and results are marked `is_simulated: true` to distinguish
those decisions from live model decisions. Existing projects whose service codes
are outside the new catalog also use that previous matching flow.

1. POST `/api/projects/analyze` with `{"description": "..."}`.
2. PUT `/api/projects/{project_id}/requirements` with the reviewed
   `requirements` and `mode_matching` (`level_project` or `level_service`).
   If analysis needs clarification, resolve it before confirmation and supply
   the chosen mode and, when missing, `project_type`.
3. POST `/api/projects/{project_id}/match`.
4. GET `/api/matching-runs/{run_id}` for the persisted result and events.

FastAPI validates the agent output with the PDF-derived semantic checker and
maps it to the existing HTTP field names and SQLite service-code aliases.
HTTP technical fit scores remain on a 0–1 scale. Simulated event timestamps
are returned as null. Missing proposed service codes are registered using
the reference catalog labels so users can confirm those needs even when no
provider covers them. This adds catalog entries only and leaves provider
and evidence records untouched.

A model that stops while matching steps are still available returns
`failed`, so an uninspected candidate does not produce a no-match result.
