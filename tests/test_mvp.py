"""Offline tests with stubbed model decisions and real SQLite tools."""
import json
import sqlite3

import pytest

from backend.tests.fake_model import DemoModel, EDIT_DESCRIPTION, documentary
from agent.model import OpenAIModel
from agent.service import AgentService
from backend.app.db.database import reset_demo_db
from matching.sqlite_tools import MatchingTools, ReadOnlyRepository
from nasaq_contract.validation import validate_match_result


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "demo.sqlite"
    reset_demo_db(str(path))
    return path


def confirmed(service, description):
    project = service.analyze_project({"id": "project", "description_ar": description})
    project["confirmation_status"] = "confirmed"
    for row in project["requirements"]:
        if row["source"] == "explicit" and row["state"] == "proposed":
            row["state"] = "confirmed"
    return project


def validate(result, tools, catalog):
    providers, portfolios = {}, {}
    for row in ReadOnlyRepository(tools.db_path).list_providers():
        provider = tools.inspect_provider(row["id"])
        entries = provider["portfolio"]
        providers[row["id"]] = {"id": row["id"], "service_codes": provider["services"],
                                "portfolio_ids": [entry["id"] for entry in entries],
                                "is_synthetic_demo": True}
        for entry in entries:
            portfolios[entry["id"]] = {**entry, "service_codes": entry["services"],
                                       "is_synthetic_demo": True}
        catalog.update(provider["services"])
    assert validate_match_result(json.loads(json.dumps(result)), service_codes=catalog,
                                 providers=providers, portfolios=portfolios, demo_only=False) == []


def test_sqlite_expansion_and_owned_evidence(database):
    repo = ReadOnlyRepository(str(database))
    project = repo.get_project("P-DOC-001")
    tools = MatchingTools(database)
    assert not tools.search_providers(project, "tag_only")
    candidates = tools.search_providers(project, "portfolio_and_capabilities")
    ranked = tools.rank_candidates(project, [row["provider_id"] for row in candidates])
    assert ranked[0]["provider_id"] == "PROV-003F"
    profile = tools.inspect_provider("PROV-003F")
    assert "PF-003F-01" in ranked[0]["refs_evidence"]
    assert all(row["provider_id"] == profile["id"] for row in profile["portfolio"])
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        repo._rows("DELETE FROM providers")


def test_confirmation_boundary_and_full_scope_no_match(database):
    service = AgentService(DemoModel())
    description = documentary()["description_ar"]
    proposal = service.analyze_project({"id": "project", "description_ar": description})
    assert proposal["confirmation_status"] == "awaiting_confirmation"
    assert proposal["duration_minutes"] == 15
    assert proposal["budget_sar"] == 100000 and proposal["deadline_days"] == 90
    with pytest.raises(ValueError, match="confirmation"):
        service.run_matching(proposal, None, "run")

    class RecordingTools(MatchingTools):
        def search_providers(self, project, search_mode):
            assert {row["code"] for row in project["requirements"]} == {
                "film.cinematography", "film.location_sound", "film.editing",
            }
            return super().search_providers(project, search_mode)

    tools = RecordingTools(database)
    stream = []
    result = service.run_matching(confirmed(service, description), tools, "run", stream.append)
    assert result["run_status"] == "no_suitable_match" and result["recommendations"] == []
    assert [event["sequence"] for event in stream] == list(range(1, len(stream) + 1))
    assert stream == result["agent_events"]
    assert sum(event["event_type"] == "search_revised" for event in stream) == 1
    assert all(event["is_simulated"] and event["timestamp"] is None for event in stream)
    validate(result, tools, set(service.catalog))


def test_initial_hit_no_replan_and_budget_unknown(database):
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE providers SET price_min_sar = ? WHERE id = ?", (2000, "PROV-011C"))
    service = AgentService(DemoModel())
    project = confirmed(service, EDIT_DESCRIPTION)
    project["budget_sar"] = 1
    tools = MatchingTools(database)
    result = service.run_matching(project, tools, "run")
    assert result["run_status"] == "completed"
    assert [event["tool_name"] for event in result["agent_events"] if event["tool_name"]] == [
        "search_providers", "rank_candidates", "inspect_provider",
    ]
    rec, = result["recommendations"]
    assert rec["provider_id"] == "PROV-011C"
    assert rec["target_service_code"] == "film.editing"
    assert rec["evidence_refs"] == ["PF-011C-01"]
    assert rec["constraint_checks"] == dict.fromkeys(("budget", "deadline", "availability"), "unknown") | {
        "city": "met",
    }
    validate(result, tools, set(service.catalog))


def test_weak_narrow_hit_revises_before_recommending(database):
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE providers SET tags_json = ? WHERE id = ?",
                           ('["documentary"]', "PROV-001A"))
    service = AgentService(DemoModel())
    project = confirmed(service, EDIT_DESCRIPTION)
    project["user_delivery_preference"] = "end_to_end"
    # Give the narrow provider a declared service but no supporting portfolio.
    with sqlite3.connect(database) as connection:
        connection.execute("INSERT INTO services_provider VALUES (?,?)", ("PROV-001A", "film.editing"))
    tools = MatchingTools(database)
    result = service.run_matching(project, tools, "run")
    assert result["run_status"] == "completed"
    assert result["recommendations"][0]["provider_id"] == "PROV-003F"
    assert result["recommendations"][0]["target_service_code"] is None
    assert [event["tool_name"] for event in result["agent_events"] if event["tool_name"]] == [
        "search_providers", "rank_candidates", "search_providers", "rank_candidates", "inspect_provider",
    ]
    validate(result, tools, set(service.catalog))


def test_sqlite_tool_failure_is_logged_without_providers(tmp_path):
    service = AgentService(DemoModel())
    project = confirmed(service, EDIT_DESCRIPTION)
    path = tmp_path / "absent.sqlite"
    result = service.run_matching(project, MatchingTools(path), "run")
    assert result["run_status"] == "failed" and not result["recommendations"]
    assert result["agent_events"][-2]["event_type"] == "failed_tool"
    assert not path.exists()


@pytest.mark.parametrize("model_name", ["gpt-4.1-mini", "gpt-6-luna"])
def test_openai_function_call_protocol_with_stubbed_http(database, monkeypatch, model_name):
    model = object.__new__(OpenAIModel)
    model.key, model.model = "test-key", model_name
    calls = []

    class Response:
        def __init__(self, message):
            self.message = message

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return json.dumps({"choices": [{"message": self.message}]})

    def fake_http(request, timeout):
        body = json.loads(request.data)
        calls.append(body)
        if "tools" not in body:
            return Response({"content": json.dumps(DemoModel().analyze(
                {"description_ar": EDIT_DESCRIPTION}, {}))})
        tool = body["tools"][0]["function"]
        args = {key: value["enum"][0] for key, value in tool["parameters"]["properties"].items()}
        return Response({"tool_calls": [{"id": f"call-{len(calls)}", "function": {
            "name": tool["name"], "arguments": json.dumps(args),
        }}]})

    monkeypatch.setattr("agent.model.urlopen", fake_http)
    service = AgentService(model)
    result = service.run_matching(confirmed(service, EDIT_DESCRIPTION), MatchingTools(database), "run")
    assert result["run_status"] == "completed"
    assert len(calls) == 4
    assert all(call["tool_choice"] == "required" for call in calls[1:])
    assert "reasoning_effort" not in calls[0]
    expected_effort = "none" if model_name == "gpt-6-luna" else None
    assert all(call.get("reasoning_effort") == expected_effort for call in calls[1:])
    response_format = calls[0]["response_format"]["json_schema"]
    assert response_format["strict"] is True
    fields = response_format["schema"]["properties"]
    assert "film.editing" in fields["requirements"]["items"]["properties"]["service_code"]["enum"]
    assert fields["deadline_days"]["type"] == ["integer", "null"]
    assert fields["start_in_days"]["type"] == ["integer", "null"]
    assert fields["start_month"]["type"] == ["string", "null"]
    assert fields["project_type_label_ar"]["type"] == ["string", "null"]
    assert len(json.loads(calls[0]["messages"][-1]["content"])["saudi_date"]) == 10
    assert calls[2]["messages"][-1]["tool_call_id"] == "call-2"
    assert json.loads(calls[2]["messages"][-1]["content"])[0]["provider_id"] == "PROV-011C"
    assert calls[3]["messages"][-1]["tool_call_id"] == "call-3"


def test_model_stop_with_unverified_candidate_is_failure(database):
    class StopsBeforeInspection(DemoModel):
        def choose(self, history, options):
            if options[0]["function"]["name"] == "inspect_provider":
                return None
            return super().choose(history, options)

    service = AgentService(StopsBeforeInspection())
    result = service.run_matching(confirmed(service, EDIT_DESCRIPTION),
                                  MatchingTools(database), "early-stop")
    assert result["run_status"] == "failed"
    assert result["recommendations"] == []
    assert result["agent_events"][-1]["status"] == "failed"


@pytest.mark.parametrize("remove_all_evidence", [False, True])
def test_declared_specialist_without_portfolio_is_not_recommended(database, remove_all_evidence):
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM projects_portfolio WHERE provider_id = ?", ("PROV-011C",))
        if remove_all_evidence:
            connection.execute(
                "DELETE FROM projects_portfolio WHERE id IN "
                "(SELECT portfolio_id FROM services_portfolio WHERE service_code = ?)",
                ("film.editing",),
            )

    service = AgentService(DemoModel())
    project = confirmed(service, EDIT_DESCRIPTION)
    result = service.run_matching(project, MatchingTools(database), "missing-portfolio")

    assert any(event["event_type"] == "search_revised" for event in result["agent_events"])
    if remove_all_evidence:
        assert result["run_status"] == "no_suitable_match"
        assert result["recommendations"] == []
    else:
        assert result["run_status"] == "completed"
        recommendation, = result["recommendations"]
        assert recommendation["provider_id"] != "PROV-011C"
        assert recommendation["evidence_refs"]


def test_openai_http_error_reports_safe_code_and_param(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    from agent.model import ModelError

    model = object.__new__(OpenAIModel)
    model.key, model.model = "test-key", "test-model"

    def fake_http(request, timeout):
        body = json.dumps({"error": {"code": "unsupported_parameter",
                                     "param": "parallel_tool_calls",
                                     "message": "private response with test-key"}}).encode()
        raise HTTPError(request.full_url, 400, "Bad Request", {}, BytesIO(body))

    monkeypatch.setattr("agent.model.urlopen", fake_http)
    with pytest.raises(ModelError) as error:
        model._complete([])
    assert str(error.value) == (
        "OpenAI request failed (HTTP 400, code=unsupported_parameter, param=parallel_tool_calls)."
    )


def test_scope_review_replaces_an_unverifiable_quote(monkeypatch):
    model = object.__new__(OpenAIModel)
    responses = []

    def complete(messages, **options):
        responses.append(messages)
        quote = "عبارة غير موجودة" if len(responses) == 1 else "مستقلاً للمونتاج فقط"
        return {"content": json.dumps({"requirements": [{
            "service_code": "film.editing", "source": "explicit", "state": "proposed",
            "note": "مونتير مستقل", "evidence_quote": quote,
        }]})}

    monkeypatch.setattr(model, '_complete', complete)
    result = AgentService(model).analyze_project({'id': 'project', 'description_ar': EDIT_DESCRIPTION})
    assert len(responses) == 2
    assert 'Audit this draft' in responses[1][-1]['content']
    assert result['requirements'][0]['evidence_quote'] == 'مستقلاً للمونتاج فقط'


def test_model_can_start_from_portfolio_and_stop_after_verifying_primary(database):
    class SelectsPortfolioAndStops(DemoModel):
        def choose(self, history, options):
            tools = {option['function']['name']: option['function']['parameters'] for option in options}
            if len(history) == 2:
                assert tools['search_providers']['properties']['search_mode']['enum'] == [
                    'tag_only', 'portfolio_and_capabilities',
                ]
                return 'portfolio', 'search_providers', {'search_mode': 'portfolio_and_capabilities'}
            if 'finish_matching' in tools:
                assert 'inspect_provider' in tools
                return 'stop', 'finish_matching', {}
            return super().choose(history, options)

    service = AgentService(SelectsPortfolioAndStops())
    result = service.run_matching(confirmed(service, EDIT_DESCRIPTION), MatchingTools(database), 'selection')
    assert result['run_status'] == 'completed'
    assert [row['provider_id'] for row in result['recommendations']] == ['PROV-011C']
    calls = [event for event in result['agent_events'] if event['tool_name']]
    assert [event['tool_name'] for event in calls] == ['search_providers', 'rank_candidates',
                                                      'inspect_provider', 'finish_matching']
    assert calls[0]['reason_summary_ar'] == 'بدأ البحث من سجلات الأعمال السابقة.'
    assert not any(event['event_type'] == 'search_revised' for event in calls)


def test_indexed_evidence_recovers_explicit_service_after_quote_rewording():
    class IndexedModel(DemoModel):
        def analyze(self, request, catalog):
            return {'requirements': [{'service_code': 'film.editing', 'source': 'explicit', 'state': 'proposed',
                                      'evidence_quote': 'المطلوب المونتاج فقط', 'evidence_segment': 1}]}

    source = 'التصوير خلص. ما بقي غير ترتيب ومونتاج اللقطات.'
    result = AgentService(IndexedModel()).analyze_project({'id': 'project', 'description_ar': source})
    assert result['requirements'][0]['evidence_quote'] == 'ما بقي غير ترتيب ومونتاج اللقطات.'
    assert result['clarifying_question'] is None


@pytest.mark.parametrize('intent', ['requested', 'closed'])
def test_optional_suggestions_follow_scope_and_preserve_completed_work(monkeypatch, intent):
    model = object.__new__(OpenAIModel)
    calls = []

    def complete(messages, *, response_format):
        name = response_format['json_schema']['name']
        calls.append(name)
        if name == 'optional_project_services':
            items = response_format['json_schema']['schema']['properties']['suggestions']['items']
            assert 'film.cinematography' not in items['properties']['service_code']['enum']
            assert 'film.editing' not in items['properties']['service_code']['enum']
            return {'content': json.dumps({'suggestions': [
                {'service_code': 'film.cinematography', 'note': 'مكرر'},
                {'service_code': 'film.color_grading', 'note': 'لتوحيد ألوان اللقطات المصورة.'},
                {'service_code': 'film.color_grading', 'note': 'مكرر'},
                {'service_code': 'made.up', 'note': 'غير مسجل'},
            ]})}
        requirements = [
            {'service_code': 'film.cinematography', 'source': 'explicit', 'state': 'completed',
             'evidence_quote': 'التصوير خلص'},
            {'service_code': 'film.editing', 'source': 'explicit', 'state': 'proposed',
             'evidence_quote': 'أبي مونتاج'},
        ]
        if intent == 'closed':
            requirements.append({'service_code': 'film.color_grading', 'source': 'inferred',
                                 'state': 'proposed', 'note': 'اقتراح خارج النطاق'})
        return {'content': json.dumps({'suggestion_intent': intent, 'project_type': 'documentary',
                                       'requirements': requirements})}

    monkeypatch.setattr(model, '_complete', complete)
    text = 'التصوير خلص. أبي مونتاج، واقترح تحسينات إذا فيه.' if intent == 'requested' else 'التصوير خلص. أبي مونتاج فقط.'
    result = AgentService(model).analyze_project({'id': 'project', 'description_ar': text})
    states = {r['service_code']: r['state'] for r in result['requirements']}
    assert states['film.cinematography'] == 'completed'
    assert states['film.editing'] == 'proposed'
    inferred = [r for r in result['requirements'] if r['source'] == 'inferred']
    if intent == 'requested':
        assert calls == ['project_analysis', 'project_analysis', 'optional_project_services']
        proposal, = inferred
        assert proposal['service_code'] == 'film.color_grading' and proposal['state'] == 'proposed'
        assert proposal['note'] == 'لتوحيد ألوان اللقطات المصورة.'
    else:
        assert calls == ['project_analysis', 'project_analysis']
        assert inferred == []


def test_single_first_pass_suggestion_is_topped_up_without_duplicates(monkeypatch):
    model = object.__new__(OpenAIModel)
    seen = {}

    def complete(messages, *, response_format):
        name = response_format['json_schema']['name']
        if name == 'optional_project_services':
            enum = response_format['json_schema']['schema']['properties']['suggestions']['items']['properties']['service_code']['enum']
            seen['enum'] = enum
            seen['limit'] = json.loads(messages[1]['content'])['suggestion_limit']
            return {'content': json.dumps({'suggestions': [
                {'service_code': 'film.sound_post', 'note': 'لضبط مستويات الصوت والحوار بعد المونتاج.'},
                {'service_code': 'film.subtitling', 'note': 'لعرض الفيلم لجمهور أوسع.'},
                {'service_code': 'film.music_composition', 'note': 'زائد عن الحد'},
            ]})}
        return {'content': json.dumps({'suggestion_intent': 'open', 'project_type': 'documentary', 'requirements': [
            {'service_code': 'film.editing', 'source': 'explicit', 'state': 'proposed',
             'evidence_quote': 'احتاج الى مونتاج'},
            {'service_code': 'film.color_grading', 'source': 'inferred', 'state': 'proposed',
             'note': 'لتوحيد ألوان اللقطات.'},
        ]})}

    monkeypatch.setattr(model, '_complete', complete)
    result = AgentService(model).analyze_project({'id': 'p', 'description_ar': 'احتاج الى مونتاج لفلم وثائقي'})
    inferred = [r['service_code'] for r in result['requirements'] if r['source'] == 'inferred']
    assert inferred == ['film.color_grading', 'film.sound_post', 'film.subtitling']   # 1 + top-up to 3
    assert seen['limit'] == 2 and 'film.color_grading' not in seen['enum'] and 'film.editing' not in seen['enum']


@pytest.mark.parametrize("value, expected", [
    (None, "https://api.openai.com/v1"),
    ("https://llm.example.org/v1/", "https://llm.example.org/v1"),
    ("http://localhost:8000/v1", "http://localhost:8000/v1"),
    ("http://127.0.0.1:11434/v1", "http://127.0.0.1:11434/v1"),
])
def test_base_url_defaults_to_openai_and_accepts_compatible_servers(monkeypatch, value, expected):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    if value is None:
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    else:
        monkeypatch.setenv("OPENAI_BASE_URL", value)
    assert OpenAIModel().base_url == expected


@pytest.mark.parametrize("value", ["http://llm.example.org/v1", "ftp://localhost/v1", "not a url", "https://"])
def test_base_url_rejects_clear_text_to_remote_hosts_and_malformed_values(monkeypatch, value):
    from agent.model import ModelNotConfigured

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", value)
    with pytest.raises(ModelNotConfigured, match="OPENAI_BASE_URL"):
        OpenAIModel()


def test_requests_go_to_the_configured_base_url(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:8000/v1")
    seen = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, *args):
            return json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode()

    def fake_http(request, timeout):
        seen["url"] = request.full_url
        return Response()

    monkeypatch.setattr("agent.model.urlopen", fake_http)
    OpenAIModel()._complete([])
    assert seen["url"] == "http://localhost:8000/v1/chat/completions"


def test_bad_base_url_is_reported_by_the_api_as_not_configured(monkeypatch):
    from backend.app.main import create_app
    from backend.tests._helpers import new_db
    from fastapi.testclient import TestClient

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://llm.example.org/v1")
    client = TestClient(create_app(db_path=new_db()))
    response = client.post("/api/projects/analyze", json={"description": "نحتاج مونتاج لفيلم وثائقي"})
    assert response.status_code == 503
    body = response.json()["error"]
    assert body["code"] == "agent_not_configured" and "OPENAI_BASE_URL" in body["message"]
    assert "test-key" not in response.text
