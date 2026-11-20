"""Tool adapters registry. Replace the adapters (not the prompt) at integration."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from typing import Callable

from .schemas import ALLOWED_TOOLS, FORBIDDEN_TOOLS, ToolResult


class ToolRegistry:
    def __init__(self, is_simulated: bool = False, timeout_s: float = 10.0):
        self.is_simulated = is_simulated   # True for stub/mock tools
        self.timeout_s = timeout_s
        self._tools: dict = {}

    def register(self, name: str, fn: Callable[[dict], dict]) -> None:
        if name in FORBIDDEN_TOOLS or name not in ALLOWED_TOOLS:
            raise ValueError(f"tool not allowed: {name}")
        self._tools[name] = fn

    def call(self, name: str, args: dict) -> ToolResult:
        if name in FORBIDDEN_TOOLS or name not in ALLOWED_TOOLS or name not in self._tools:
            return ToolResult(name, False, error="tool_not_allowed")
        start = time.monotonic()
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            data = pool.submit(self._tools[name], args).result(timeout=self.timeout_s)
            ok, err = True, None
        except FutTimeout:
            data, ok, err = None, False, "timeout"
        except Exception as exc:  # safe stop: never crash the run
            data, ok, err = None, False, f"{type(exc).__name__}: {exc}"
        finally:
            pool.shutdown(wait=False)
        return ToolResult(name, ok, data, err, int((time.monotonic() - start) * 1000))
