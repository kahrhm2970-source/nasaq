"""Usage: python -m agent.run_demo [T04|T09|EMPTY|FAIL_SEARCH]"""
import json
import sys

from .runtime import AgentRuntime
from .stub_tools import build_stub_registry

TEXT = "أريد فيلماً وثائقياً عن التراث العمراني في الرياض، السيناريو جاهز، وأريد شركة تتولى العمل"

if __name__ == "__main__":
    scenario = sys.argv[1] if len(sys.argv) > 1 else "T04"
    rt = AgentRuntime(build_stub_registry(scenario), log_dir="agent/runs")
    result = rt.run(TEXT)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
