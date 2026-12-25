from __future__ import annotations

from typing import Any, Iterable


class AgentPermissionError(ValueError):
    pass


class AgentOutputError(ValueError):
    pass


class BaseAgent:
    name: str
    system_instruction: str
    allowed_tools: Iterable[str]

    def __init__(self):
        self.allowed_tools = frozenset(self.allowed_tools)

    def validate_vendor(self, vendor_id: Any) -> int:
        if isinstance(vendor_id, bool) or not isinstance(vendor_id, int) or vendor_id <= 0:
            raise AgentPermissionError("Valid vendor authentication is required.")
        return vendor_id

    def validate_tool(self, tool_name: str) -> None:
        if tool_name not in self.allowed_tools:
            raise AgentPermissionError(
                f"{self.name} cannot execute tool '{tool_name}'."
            )

    def run(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        if not isinstance(params, dict):
            raise AgentPermissionError("Agent input parameters must be an object.")
        result = self.execute(db_conn, vendor_id, tool_name, params)
        if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
            raise AgentOutputError(f"{self.name} returned an invalid result.")
        if result["success"] is False and not any(
            isinstance(result.get(field), str) and result[field]
            for field in ("error", "message")
        ):
            raise AgentOutputError(f"{self.name} returned an invalid error result.")
        return result

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        raise NotImplementedError
