from services.agents.base import BaseAgent
from services.rag import build_context
from collections.abc import Callable
import json


class AiSaathiAgent(BaseAgent):
    name = "ai_saathi"
    system_instruction = (
        "Handle general vendor conversations and RAG guidance in Hindi, Hinglish "
        "or English. Section operations must be routed by the Central Orchestrator "
        "to the owning section agent."
    )
    allowed_tools = frozenset({
        "conversation", "knowledge_query", "get_chat_history",
    })

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        vendor_id = self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        if tool_name == "get_chat_history":
            rows = db_conn.execute(
                "SELECT * FROM chats WHERE user_id=? AND agent_name=? "
                "ORDER BY id DESC LIMIT 25",
                (vendor_id, "ai_saathi"),
            ).fetchall()
            history = []
            for row in reversed(rows):
                entry = dict(row)
                try:
                    references = json.loads(entry.get("sources") or "[]")
                except json.JSONDecodeError:
                    references = []
                entry["sources"] = (
                    references if isinstance(references, list) else []
                )
                history.append(entry)
            return {"success": True, "history": history}
        return {"success": True, "read_only": True}

    def answer_knowledge(self, message: str, user_name: str, shop_name: str,
                         language: str, ask_llm_fn) -> dict:
        context, sources = build_context(message, top_k=4)
        lang = "simple Hindi/Hinglish" if language == "hi" else "plain English"
        knowledge = context or (
            "No directly relevant passage found in local knowledge base. "
            "Do not claim retrieved evidence. Give only safe general guidance."
        )
        prompt = (
            f"You are VyaparMitra AI. Reply in {lang}. Be concise and practical. "
            f"Role instructions: {self.system_instruction}\n"
            f"User: {user_name}; business: {shop_name}. "
            "Use RETRIEVED KNOWLEDGE as primary factual grounding. "
            "Never invent scheme rules or guarantee eligibility. "
            "Add [Source: Document Title] for factual points. "
            "Never request passwords, OTP, PIN or bank credentials.\n\n"
            f"RETRIEVED KNOWLEDGE:\n{knowledge}\n\nUSER QUESTION:\n{message}"
        )
        answer = ask_llm_fn(prompt)
        if not isinstance(answer, str) or not isinstance(sources, list):
            raise ValueError("AI Saathi returned an invalid response.")
        return {"answer": answer, "sources": sources}

    def handle_message(self, db_conn, vendor_id: int, message: str,
                       route_request: Callable[[], dict]) -> dict:
        self.run(db_conn, vendor_id, "conversation", {})
        result = route_request()
        if not isinstance(result, dict) or not isinstance(result.get("answer"), str):
            raise ValueError("Central Orchestrator returned an invalid AI Saathi response.")
        return result
