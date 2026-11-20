"""Usage: python -m matching.run_demo   (agent + real matching engine, real events)"""
import json

from agent.runtime import AgentRuntime
from .agent_adapters import build_registry

TEXT = "أريد فيلماً وثائقياً عن التراث العمراني في الرياض، السيناريو جاهز، وأريد شركة تتولى العمل"

if __name__ == "__main__":
    rt = AgentRuntime(build_registry(), log_dir="agent/runs")
    res = rt.run(TEXT, project_id="P-DOC-001")
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
