from agent.runtime import AgentRuntime
from agent.schemas import RunLimits
from agent.stub_tools import build_stub_registry

TEXT = "أريد فيلماً وثائقياً عن التراث العمراني في الرياض، السيناريو جاهز، وأريد شركة تتولى العمل"


def run(scenario, text=TEXT, limits=None, **kw):
    rt = AgentRuntime(build_stub_registry(scenario), limits=limits or RunLimits())
    result = rt.run(text, **kw)
    tools = [e.tool_name for e in result.events if e.event_type in ("tool_call", "failed_tool")]
    return result, tools
