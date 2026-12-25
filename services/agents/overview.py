from services.agent import tool_get_analytics_insights
from services.agents.base import BaseAgent


class OverviewAgent(BaseAgent):
    name = "overview"
    system_instruction = (
        "Own the read-only Overview dashboard. Summarize only verified results "
        "provided by authorized section agents; never change business records."
    )
    allowed_tools = frozenset({
        "get_dashboard_summary", "get_analytics_summary",
        "get_business_summary", "get_analytics_insights",
    })

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        if tool_name == "get_analytics_insights":
            result = tool_get_analytics_insights(db_conn, vendor_id)
            return result
        sections = params.get("section_results")
        if not isinstance(sections, dict):
            return {"success": False, "error": "Verified section data is required."}

        inventory = sections.get("inventory", {})
        low_stock = sections.get("low_stock", {})
        sales = sections.get("sales", {})
        ledger = sections.get("ledger", {})
        top_products = sections.get("top_products", {})
        udhaar = sections.get("udhaar", {})
        history = sections.get("history", {})
        if not all(section.get("success") for section in (
            inventory, low_stock, sales, ledger, top_products, udhaar, history,
        )):
            return {"success": False, "error": "A section agent could not verify its data."}

        items = inventory.get("items", [])
        low_items = low_stock.get("items", [])
        if tool_name in {"get_dashboard_summary", "get_business_summary"}:
            return {
                "success": True,
                "chat_count": history.get("count", len(history.get("history", []))),
                "stock_count": inventory.get("count", len(items)),
                "sales_total": sales.get("month_total", 0),
                "today_total": sales.get("today_total", 0),
                "month_profit": sales.get("month_profit"),
                "month_profit_records": sales.get("month_profit_records", 0),
                "today_profit": sales.get("today_profit"),
                "recent": history.get("history", [])[:4],
                "low_stock": low_items[:5],
                "total_items": sum(item["quantity"] for item in items),
                "udhaar_outstanding": udhaar.get("total_outstanding", 0),
                "udhaar_customers": len(udhaar.get("customers", [])),
                "top_products": top_products.get("products", []),
            }

        return {
            "success": True,
            "inventory": {
                "total_products": inventory.get("count", len(items)),
                "total_stock": sum(item["quantity"] for item in items),
                "low_stock_count": low_stock.get("count", len(low_items)),
                "stock_value": round(
                    sum(item["quantity"] * item["price"] for item in items), 2
                ),
                "purchase_value": round(
                    sum(
                        item["quantity"] * item["purchase_price"]
                        for item in items if item["purchase_price"] > 0
                    ),
                    2,
                ),
            },
            "sales": {
                "today": round(sales.get("today_total", 0), 2),
                "this_month": round(sales.get("month_total", 0), 2),
                "all_time": round(ledger.get("total", 0), 2),
                "known_cost_profit": ledger.get("profit_total"),
            },
            "udhaar_outstanding": udhaar.get("total_outstanding", 0),
            "top_products": top_products.get("products", []),
        }
