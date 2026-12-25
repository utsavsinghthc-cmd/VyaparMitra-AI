from __future__ import annotations

from datetime import datetime
import json
import re
import sqlite3
import uuid

from services.agents.inventory import InventoryAgent
from services.agents.sales import SalesAgent
from services.agents.udhaar import UdhaarAgent
from services.agents.overview import OverviewAgent
from services.agents.ai_saathi import AiSaathiAgent
from services.agents.profile import ProfileAgent


TOOL_DESCRIPTIONS = {
    "get_inventory": "List authenticated vendor inventory.",
    "get_low_stock": "List products with low stock.",
    "get_product_details": "Read one inventory product.",
    "add_product": "Add an inventory product.",
    "update_stock": "Update inventory quantity.",
    "delete_product": "Delete an inventory product.",
    "record_sale": "Record a sale through the Sales Agent.",
    "get_daily_sales": "Read today's sales.",
    "get_sales_summary": "Read sales totals.",
    "get_top_selling_products": "Read top-selling products.",
    "get_sales_ledger": "Read the sales ledger.",
    "record_manual_sale": "Record a sale with a description and total amount.",
    "get_business_summary": "Read-only Overview business summary.",
    "get_analytics_insights": "Read-only Overview insights.",
    "get_dashboard_summary": "Read-only dashboard totals.",
    "get_analytics_summary": "Read-only dashboard analytics.",
    "add_credit_entry": "Record udhaar through the Udhaar Agent.",
    "get_customer_credit": "Read a customer's udhaar balance.",
    "get_all_credit_customers": "Read all customer balances.",
    "get_outstanding_balances": "Read outstanding balances.",
    "record_credit_payment": "Record a repayment through Udhaar Agent.",
    "get_credit_history": "Read customer payment history.",
    "get_total_outstanding": "Read total outstanding.",
    "get_daily_credit_summary": "Read today's credit activity.",
    "get_overdue_credits": "Read overdue credit accounts.",
    "search_credit_customer": "Search authenticated vendor's credit customers.",
    "generate_credit_report": "Read a credit summary report.",
    "knowledge_query": "Answer general vendor questions using BM25/RAG.",
    "get_profile": "Read the authenticated vendor profile.",
    "update_profile": "Update authenticated vendor preferences.",
}


def _extract_json(text: str) -> dict:
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        result = json.loads(match.group())
    except json.JSONDecodeError:
        return {}
    return result if isinstance(result, dict) else {}


def _build_classifier_prompt(message: str, user_name: str, shop_name: str) -> str:
    tools = "\n".join(f"- {name}: {description}"
                      for name, description in TOOL_DESCRIPTIONS.items())
    return f"""You are the routing classifier for VyaparMitra AI's central orchestrator.
Authenticated vendor: {user_name}; shop: {shop_name}.

Route section-specific operations only to the matching section agent:
Overview, AI Saathi, Inventory, Sales, Udhaar, or Profile.
Do not execute tools. Return only JSON containing tool, params,
needs_clarification, and clarification_question.
Authorized operation names:
{tools}

Parameter fields: item_name, quantity, price, price_per_unit,
purchase_price, customer_name,
amount, mobile, description, due_date, payment_date, notes, name, shop, language.
Use knowledge_query for general guidance and scheme questions. Ask for clarification
when a required field is missing. Never infer facts or fabricate database results.
User message: {message}"""


def _compose_tool_response_prompt(tool_name: str, params: dict,
                                  result: dict, user_name: str, language: str,
                                  system_instruction: str) -> str:
    return f"""You are VyaparMitra AI. Reply in {language} and be concise.
The user {user_name} requested {tool_name}.
Section agent instructions: {system_instruction}
Verified section-agent result: {json.dumps(result, ensure_ascii=False, default=str)}
Compose a response using only that result. Do not invent amounts, records or success.
If success is false, explain the returned error. Respond only with the final message."""


TOOL_AGENTS = {
    "get_inventory": "inventory", "get_low_stock": "inventory",
    "get_product_details": "inventory", "add_product": "inventory",
    "update_stock": "inventory", "delete_product": "inventory",
    "record_sale": "sales", "get_daily_sales": "sales",
    "get_sales_summary": "sales", "get_top_selling_products": "sales",
    "get_sales_ledger": "sales", "record_manual_sale": "sales",
    "get_business_summary": "overview", "get_analytics_insights": "overview",
    "get_dashboard_summary": "overview", "get_analytics_summary": "overview",
    "add_credit_entry": "udhaar", "get_customer_credit": "udhaar",
    "get_all_credit_customers": "udhaar", "get_outstanding_balances": "udhaar",
    "record_credit_payment": "udhaar", "get_credit_history": "udhaar",
    "get_total_outstanding": "udhaar", "get_daily_credit_summary": "udhaar",
    "get_overdue_credits": "udhaar", "search_credit_customer": "udhaar",
    "generate_credit_report": "udhaar",
    "knowledge_query": "ai_saathi",
    "get_profile": "profile", "update_profile": "profile",
}


class AgentOrchestrator:
    def __init__(self):
        self.agents = {
            "overview": OverviewAgent(),
            "ai_saathi": AiSaathiAgent(),
            "inventory": InventoryAgent(),
            "sales": SalesAgent(),
            "udhaar": UdhaarAgent(),
            "profile": ProfileAgent(),
        }

    def get_overview_summary(self, db_conn, vendor_id: int,
                             tool_name: str = "get_dashboard_summary") -> dict:
        sections = {
            "inventory": self.agents["inventory"].run(
                db_conn, vendor_id, "get_inventory", {}
            ),
            "low_stock": self.agents["inventory"].run(
                db_conn, vendor_id, "get_low_stock", {}
            ),
            "sales": self.agents["sales"].run(
                db_conn, vendor_id, "get_sales_summary", {}
            ),
            "ledger": self.agents["sales"].run(
                db_conn, vendor_id, "get_sales_ledger", {}
            ),
            "top_products": self.agents["sales"].run(
                db_conn, vendor_id, "get_top_selling_products", {}
            ),
            "udhaar": self.agents["udhaar"].run(
                db_conn, vendor_id, "get_udhaar_section", {}
            ),
            "history": self.agents["ai_saathi"].run(
                db_conn, vendor_id, "get_chat_history", {}
            ),
        }
        return self.agents["overview"].run(
            db_conn, vendor_id, tool_name, {"section_results": sections}
        )

    def classify(self, message: str, user_name: str, shop_name: str,
                 ask_llm_fn) -> dict:
        lower = message.lower()
        if any(word in lower for word in ("mera profile", "my profile",
                                           "account details", "account preference")):
            return {"tool": "get_profile", "params": {}, "needs_clarification": False}

        prompt = _build_classifier_prompt(message, user_name, shop_name)
        try:
            raw = ask_llm_fn(prompt)
            result = _extract_json(raw)
        except Exception:
            result = {}

        tool_name = result.get("tool")
        if tool_name not in TOOL_AGENTS:
            tool_name = "knowledge_query"
        return {
            "tool": tool_name,
            "params": result.get("params") or {},
            "needs_clarification": bool(result.get("needs_clarification")),
            "clarification_question": result.get("clarification_question"),
        }

    def needs_confirmation(self, tool_name: str) -> bool:
        return tool_name in {
            "delete_product", "record_sale", "record_manual_sale",
            "add_credit_entry", "record_credit_payment",
        }

    def _confirmation_response(self, agent_name: str, tool_name: str,
                               params: dict) -> dict:
        pending = {
            "tool": tool_name,
            "params": params,
            "agent": agent_name,
        }
        answer = (
            "This operation changes your business records. "
            "Please confirm or cancel."
        )
        if agent_name == "sales" and tool_name == "record_manual_sale":
            pending["operation_id"] = uuid.uuid4().hex
            try:
                amount = float(params.get("amount"))
                amount_text = f"{amount:,.2f}".rstrip("0").rstrip(".")
                answer = f"₹{amount_text} ki sale record karni hai?"
            except (TypeError, ValueError, OverflowError):
                answer = "Sale record karne se pehle amount confirm karein."
        return {
            "answer": answer,
            "tool_used": None,
            "tool_result": None,
            "needs_confirmation": True,
            "pending_operation": pending,
            "active_agents": [agent_name],
        }

    def execute_for_agent(self, agent_name: str, message: str, user_id: int,
                          user_name: str, shop_name: str, language: str,
                          db_conn, ask_llm_fn) -> dict:
        if agent_name not in self.agents:
            return {"answer": "Unknown section agent.", "tool_used": None}
        if agent_name == "ai_saathi":
            return self.execute(
                message, user_id, user_name, shop_name, language,
                db_conn, ask_llm_fn,
            )

        agent = self.agents[agent_name]
        agent.validate_vendor(user_id)
        allowed_tools = sorted(
            tool_name for tool_name, owner in TOOL_AGENTS.items()
            if owner == agent_name and tool_name in agent.allowed_tools
        )
        if agent_name == "sales":
            recognized = agent.recognize_sale_request(message)
            if recognized:
                if recognized.get("needs_clarification"):
                    return {
                        "answer": recognized["clarification_question"],
                        "tool_used": None,
                        "needs_clarification": True,
                        "active_agents": [agent_name],
                    }
                if "record_manual_sale" not in allowed_tools:
                    return {
                        "answer": "Sales Agent cannot record this sale.",
                        "tool_used": None,
                        "active_agents": [agent_name],
                    }
                return self._confirmation_response(
                    agent_name, "record_manual_sale", recognized["params"]
                )
        prompt = (
            f"You are a routing classifier exclusively for the {agent_name} "
            f"section agent. Role instructions: {agent.system_instruction}\n"
            f"Authenticated vendor: {user_name}; shop: {shop_name}.\n"
            f"Allowed operations: {json.dumps(allowed_tools)}\n"
            "Choose only an allowed operation. If more details are required, "
            "set needs_clarification true and ask a concise question. Do not "
            "execute operations or invent database facts. Return only JSON with "
            "tool, params, needs_clarification, and clarification_question.\n"
            f"Vendor request: {message}"
        )
        try:
            classification = _extract_json(ask_llm_fn(prompt))
        except Exception:
            classification = {}

        if classification.get("needs_clarification"):
            return {
                "answer": str(classification.get("clarification_question")
                              or "Please provide the missing details."),
                "tool_used": None,
                "active_agents": [agent_name],
            }

        tool_name = classification.get("tool")
        params = classification.get("params")
        if (tool_name not in allowed_tools or TOOL_AGENTS.get(tool_name) != agent_name
                or not isinstance(params, dict)):
            return {
                "answer": (
                    "I couldn't securely match that request to an operation "
                    f"supported by the {agent_name.replace('_', ' ').title()} Agent. "
                    "Please rephrase it or use the section's form."
                ),
                "tool_used": None,
                "active_agents": [agent_name],
            }

        if self.needs_confirmation(tool_name):
            return self._confirmation_response(agent_name, tool_name, params)

        return self._execute_one(
            db_conn, user_id, user_name, language, ask_llm_fn,
            agent_name, tool_name, params,
        )

    def _audit(self, db_conn, vendor_id: int, event: str) -> None:
        db_conn.execute(
            "INSERT INTO activity(user_id,event,created) VALUES(?,?,?)",
            (vendor_id, event, datetime.now().isoformat(timespec="seconds")),
        )
        db_conn.commit()

    def execute(self, message: str, user_id: int, user_name: str,
                shop_name: str, language: str, db_conn,
                ask_llm_fn) -> dict:
        return self.agents["ai_saathi"].handle_message(
            db_conn, user_id, message,
            lambda: self._route_message(
                message, user_id, user_name, shop_name,
                language, db_conn, ask_llm_fn,
            ),
        )

    def _route_message(self, message: str, user_id: int, user_name: str,
                       shop_name: str, language: str, db_conn,
                       ask_llm_fn) -> dict:
        lower = message.lower()
        if ("aaj" in lower or "today" in lower) and any(
            word in lower for word in ("sale", "sales", "bikri")
        ) and any(word in lower for word in ("low stock", "kam bache", "kam stock", "inventory")):
            sales_result = self.agents["sales"].run(
                db_conn, user_id, "get_daily_sales", {}
            )
            low_result = self.agents["inventory"].run(
                db_conn, user_id, "get_low_stock", {}
            )
            lang = "simple Hindi/Hinglish" if language == "hi" else "plain English"
            prompt = (
                f"You are VyaparMitra AI. Reply in {lang}. "
                f"Sales Agent: {self.agents['sales'].system_instruction}\n"
                f"Inventory Agent: {self.agents['inventory'].system_instruction}\n"
                "Combine only the verified database results below. "
                "Do not invent numbers.\n\n"
                f"Sales Agent result: {json.dumps(sales_result, ensure_ascii=False)}\n"
                f"Inventory Agent result: {json.dumps(low_result, ensure_ascii=False)}"
            )
            try:
                answer = ask_llm_fn(prompt)
            except Exception:
                answer = (
                    f"Sales: {json.dumps(sales_result, ensure_ascii=False)}\n"
                    f"Low stock: {json.dumps(low_result, ensure_ascii=False)}"
                )
            return {
                "answer": answer,
                "tool_used": "cross_agent:sales+inventory",
                "tool_result": {
                    "sales": sales_result,
                    "low_stock": low_result,
                },
                "needs_clarification": False,
                "active_agents": ["ai_saathi", "sales", "inventory"],
            }

        classification = self.classify(message, user_name, shop_name, ask_llm_fn)
        tool_name = classification["tool"]
        params = classification["params"]

        if classification["needs_clarification"]:
            return {
                "answer": classification.get("clarification_question")
                          or "Please required details bataiye.",
                "tool_used": None,
                "tool_result": None,
                "needs_clarification": True,
                "active_agents": [],
            }

        if tool_name == "knowledge_query":
            response = {}
            try:
                self.agents["ai_saathi"].run(
                    db_conn, user_id, "knowledge_query", {}
                )
                response = self.agents["ai_saathi"].answer_knowledge(
                    message, user_name, shop_name, language, ask_llm_fn
                )
                answer = response["answer"]
            except Exception as exc:
                answer = f"AI service se response nahi aaya: {exc}"
            return {
                "answer": answer,
                "tool_used": "knowledge_query",
                "tool_result": {"sources": response.get("sources", [])},
                "needs_clarification": False,
                "active_agents": ["ai_saathi"],
            }

        agent_name = TOOL_AGENTS[tool_name]
        agent = self.agents[agent_name]

        if self.needs_confirmation(tool_name):
            response = self._confirmation_response(agent_name, tool_name, params)
            response["active_agents"] = ["ai_saathi", agent_name]
            return response

        return self._execute_one(
            db_conn, user_id, user_name, language, ask_llm_fn,
            agent_name, tool_name, params,
        )

    def execute_confirmed(self, pending: dict, user_id: int,
                          user_name: str, language: str, db_conn,
                          ask_llm_fn) -> dict:
        agent_name = pending.get("agent")
        tool_name = pending.get("tool")
        params = pending.get("params") or {}
        if agent_name not in self.agents or tool_name not in TOOL_AGENTS:
            return {"answer": "Pending operation valid nahi hai.", "tool_used": None,
                    "tool_result": None, "active_agents": []}
        if TOOL_AGENTS[tool_name] != agent_name:
            return {"answer": "Pending operation permission validation fail hui.",
                    "tool_used": None, "tool_result": None, "active_agents": []}
        if (
            agent_name == "sales"
            and tool_name == "record_manual_sale"
            and isinstance(pending.get("operation_id"), str)
        ):
            params = dict(params)
            params["_idempotency_key"] = pending["operation_id"]
        return self._execute_one(
            db_conn, user_id, user_name, language, ask_llm_fn,
            agent_name, tool_name, params,
        )

    def _execute_one(self, db_conn, user_id: int, user_name: str,
                     language: str, ask_llm_fn, agent_name: str,
                     tool_name: str, params: dict) -> dict:
        agent = self.agents[agent_name]
        if agent_name == "sales" and tool_name == "record_sale":
            result = self._record_sale_with_inventory(
                db_conn, user_id, params
            )
        elif (
            agent_name == "sales"
            and tool_name == "record_manual_sale"
            and params.get("item_name")
            and params.get("quantity") is not None
        ):
            result = self._record_manual_sale_with_inventory(
                db_conn, user_id, params
            )
        elif agent_name == "overview":
            result = self.get_overview_summary(db_conn, user_id, tool_name)
        else:
            result = agent.run(db_conn, user_id, tool_name, params)

        if (result.get("success") and agent_name != "sales"
                and tool_name in getattr(agent, "MUTATING", frozenset())):
            self._audit(db_conn, user_id, f"Agent {agent_name}: {tool_name}")
        elif result.get("success") and agent_name == "profile":
            self._audit(db_conn, user_id, "Agent profile: profile operation")

        if agent_name == "sales" and tool_name in {
            "record_sale", "record_manual_sale",
        }:
            answer = (
                result.get("message") if result.get("success")
                else result.get("error")
            )
        else:
            lang = "simple Hindi/Hinglish" if language == "hi" else "plain English"
            prompt = _compose_tool_response_prompt(
                tool_name, params, result, user_name, lang,
                agent.system_instruction,
            )
            try:
                answer = ask_llm_fn(prompt)
            except Exception:
                answer = (
                    result.get("message") if result.get("success")
                    else result.get("error")
                )

        return {
            "answer": answer,
            "tool_used": tool_name,
            "tool_result": result,
            "needs_clarification": False,
            "active_agents": [agent_name],
        }

    def _record_manual_sale_with_inventory(self, db_conn, user_id: int,
                                           params: dict) -> dict:
        item = str(params.get("item_name") or "").strip()
        operation_id = params.get("_idempotency_key")
        if isinstance(operation_id, str) and operation_id:
            existing = db_conn.execute(
                "SELECT s.id,s.amount FROM sale_operation_receipts r "
                "JOIN sales s ON s.id=r.sale_id AND s.user_id=r.user_id "
                "WHERE r.operation_id=? AND r.user_id=?",
                (operation_id, user_id),
            ).fetchone()
            if existing:
                stock = self.agents["inventory"].run(
                    db_conn, user_id, "find_inventory_for_sale",
                    {"item_name": item},
                )
                product = stock.get("item") if stock.get("success") else None
                return {
                    "success": True,
                    "sale_id": existing["id"],
                    "total_amount": round(existing["amount"], 2),
                    "already_recorded": True,
                    "message": f"Sale pehle hi record ho chuki hai: ₹{existing['amount']:.2f}.",
                    "remaining_stock": product["quantity"] if product else None,
                }
        quantity_value = params.get("quantity")
        if isinstance(quantity_value, bool):
            return {"success": False, "error": "Sold quantity must be a positive whole number."}
        try:
            quantity = int(quantity_value)
            if float(quantity_value) != quantity:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            return {"success": False, "error": "Valid sold quantity zaroori hai."}
        if not item or quantity <= 0:
            return {"success": False, "error": "Product aur positive quantity zaroori hain."}

        inventory_result = self.agents["inventory"].run(
            db_conn, user_id, "find_inventory_for_sale",
            {"item_name": item},
        )
        if not inventory_result.get("success"):
            return inventory_result
        product = inventory_result.get("item")
        if product and product["quantity"] < quantity:
            return {
                "success": False,
                "error": f"Sirf {product['quantity']} {product['item']} available hai, "
                         f"lekin aap {quantity} sell karna chahte hain.",
            }

        db_conn.execute("SAVEPOINT manual_sale_with_inventory")
        try:
            sale_params = dict(params)
            sale_params.pop("item_id", None)
            if product:
                sale_params.update({
                    "item_id": product["id"],
                    "item_name": product["item"],
                    "cost_per_unit": product["purchase_price"],
                })
            result = self.agents["sales"].run(
                db_conn, user_id, "record_manual_sale", sale_params
            )
            if not result.get("success"):
                db_conn.execute("ROLLBACK TO manual_sale_with_inventory")
                db_conn.execute("RELEASE manual_sale_with_inventory")
                return result
            if product and not result.get("already_recorded"):
                stock_result = self.agents["inventory"].run(
                    db_conn, user_id, "deduct_stock_for_sale",
                    {"item_id": product["id"], "quantity": quantity,
                     "sale_id": result["sale_id"]},
                )
                if not stock_result.get("success"):
                    db_conn.execute("ROLLBACK TO manual_sale_with_inventory")
                    db_conn.execute("RELEASE manual_sale_with_inventory")
                    return stock_result
                result["remaining_stock"] = stock_result["remaining_stock"]
            elif product:
                result["remaining_stock"] = product["quantity"]
            else:
                result["warning"] = (
                    f"'{item}' inventory mein nahi hai; stock deduction nahi hua."
                )
            db_conn.execute(
                "INSERT INTO activity(user_id,event,created) VALUES(?,?,?)",
                (user_id, "Agent sales: record_manual_sale",
                 datetime.now().isoformat(timespec="seconds")),
            )
            db_conn.execute("RELEASE manual_sale_with_inventory")
            return result
        except sqlite3.Error:
            db_conn.execute("ROLLBACK TO manual_sale_with_inventory")
            db_conn.execute("RELEASE manual_sale_with_inventory")
            raise

    def _record_sale_with_inventory(self, db_conn, user_id: int,
                                    params: dict) -> dict:
        item = str(params.get("item_name") or "").strip()
        quantity_value = params.get("quantity")
        if isinstance(quantity_value, bool):
            return {"success": False, "error": "Sold quantity must be a positive whole number."}
        try:
            quantity = int(quantity_value)
        except (TypeError, ValueError):
            return {"success": False, "error": "Valid sold quantity zaroori hai."}
        if not item or quantity <= 0:
            return {"success": False, "error": "Product aur positive quantity zaroori hain."}

        inventory_result = self.agents["inventory"].run(
            db_conn, user_id, "find_inventory_for_sale",
            {"item_name": item},
        )
        if not inventory_result.get("success"):
            return inventory_result
        product = inventory_result.get("item")
        if product and product["quantity"] < quantity:
            return {
                "success": False,
                "error": f"Sirf {product['quantity']} {product['item']} available hai, "
                         f"lekin aap {quantity} sell karna chahte hain.",
            }

        db_conn.execute("SAVEPOINT sale_with_inventory")
        try:
            sale_params = dict(params)
            sale_params.pop("item_id", None)
            sale_params["_inventory_validated"] = True
            if product:
                sale_params["item_id"] = product["id"]
                sale_params["item_name"] = product["item"]
                sale_params["cost_per_unit"] = product["purchase_price"]
            result = self.agents["sales"].run(
                db_conn, user_id, "record_sale", sale_params
            )
            if not result.get("success"):
                db_conn.execute("ROLLBACK TO sale_with_inventory")
                db_conn.execute("RELEASE sale_with_inventory")
                return result
            if product:
                stock_result = self.agents["inventory"].run(
                    db_conn, user_id, "deduct_stock_for_sale",
                    {"item_id": product["id"], "quantity": quantity,
                     "sale_id": result["sale_id"]},
                )
                if not stock_result.get("success"):
                    db_conn.execute("ROLLBACK TO sale_with_inventory")
                    db_conn.execute("RELEASE sale_with_inventory")
                    return stock_result
                result["remaining_stock"] = stock_result["remaining_stock"]
            else:
                result["warning"] = f"'{item}' inventory mein nahi hai; stock deduction nahi hua."
            db_conn.execute(
                "INSERT INTO activity(user_id,event,created) VALUES(?,?,?)",
                (user_id, "Agent sales: record_sale",
                 datetime.now().isoformat(timespec="seconds")),
            )
            db_conn.execute("RELEASE sale_with_inventory")
            return result
        except sqlite3.Error:
            db_conn.execute("ROLLBACK TO sale_with_inventory")
            db_conn.execute("RELEASE sale_with_inventory")
            raise
