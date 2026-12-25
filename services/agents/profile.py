from services.agents.base import BaseAgent


class ProfileAgent(BaseAgent):
    name = "profile"
    system_instruction = "Read or update only the authenticated vendor profile."
    allowed_tools = frozenset({"get_profile", "update_profile"})

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        vendor_id = self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        if tool_name == "get_profile":
            row = db_conn.execute(
                "SELECT id,name,shop,email,language,role,created FROM users WHERE id=?",
                (vendor_id,),
            ).fetchone()
            if not row:
                return {"success": False, "error": "Profile nahi mila."}
            return {"success": True, "profile": dict(row)}
        if tool_name == "update_profile":
            name = str(params.get("name") or "").strip()
            shop = str(params.get("shop") or "").strip()
            language = str(params.get("language") or "").strip()
            if language not in {"hi", "en"}:
                return {"success": False, "error": "Language 'hi' ya 'en' honi chahiye."}
            current = db_conn.execute(
                "SELECT name,shop FROM users WHERE id=?", (vendor_id,)
            ).fetchone()
            if not current:
                return {"success": False, "error": "Profile nahi mila."}
            db_conn.execute(
                "UPDATE users SET name=?,shop=?,language=? WHERE id=?",
                (name or current["name"], shop or current["shop"], language, vendor_id),
            )
            db_conn.commit()
            return {"success": True, "message": "Profile update ho gayi."}
        return {"success": False, "error": "Unsupported profile operation."}
