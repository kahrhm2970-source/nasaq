from agent.analyzer import Analysis
from agent.runtime import AgentRuntime
from agent.schemas import Requirement
from matching.agent_adapters import build_registry
from ._helpers import fresh_repo

TEXT = "أريد فيلماً وثائقياً عن التراث العمراني في الرياض، السيناريو جاهز، وأريد شركة تتولى العمل"


class ExhibitionAnalyzer:
    """KeywordAnalyzer only knows film services; exhibitions need their own analyzer."""
    def analyze(self, text):
        return Analysis([Requirement("exhibition.design", "explicit", "completed"),
                         Requirement("exhibition.production", "explicit", "proposed"),
                         Requirement("exhibition.lighting", "explicit", "proposed"),
                         Requirement("exhibition.installation", "explicit", "proposed")], "level_project")


def test_rule_based_agent_replans_with_real_engine():
    repo = fresh_repo()
    res = AgentRuntime(build_registry(repo)).run(TEXT, project_id="P-DOC-001")
    tools = [e.tool_name for e in res.events if e.event_type == "tool_call"]
    assert tools.count("providers_search") == 2              # tag search was empty -> portfolio search
    assert res.status == "completed"
    assert res.recommendations[0].role == "primary" and res.recommendations[0].provider_id == "PROV-003F"
    assert res.recommendations[1].provider_id == "PROV-007J" and res.recommendations[1].role == "alternative"
    assert all(e.is_simulated and e.timestamp is None for e in res.events)
    assert res.recommendations[0].availability == "unknown" and res.recommendations[0].price == "unknown"


def test_agent_exhibition_does_not_promote_lighting_only():
    repo = fresh_repo()
    res = AgentRuntime(build_registry(repo), analyzer=ExhibitionAnalyzer()).run("معرض", project_id="P-EXH-001")
    prim = [r for r in res.recommendations if r.role == "primary"]
    assert res.status == "completed" and prim and prim[0].provider_id == "PROV-005B"
    assert all(r.provider_id != "PROV-003E" or r.role == "alternative" for r in res.recommendations)


def test_registries_keep_their_own_provider_data():
    from matching.repository import InMemoryRepository

    original = InMemoryRepository.from_json()
    empty = InMemoryRepository.from_json()
    empty.data["providers"].clear()
    empty = InMemoryRepository(empty.data)
    first = build_registry(original)
    second = build_registry(empty)
    args = {"provider_id": "PROV-003F"}
    assert first.call("provider_inspect", args).ok
    assert not second.call("provider_inspect", args).ok
