from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import math
import re
import sqlite3

from services.agent import (
    tool_get_daily_sales,
    tool_get_sales_summary,
    tool_get_top_selling_products,
)
from services.agents.base import BaseAgent


_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?"
_CURRENCY = r"(?:₹|rs\.?|rupees?|rupayein|rupaye|rupay|rupiya|रुपये|रुपए|रुपया|रुपयों)"
_CURRENCY_AMOUNT = re.compile(
    rf"(?:{_CURRENCY}\s*(?P<leading>{_NUMBER})|"
    rf"(?P<trailing>{_NUMBER})\s*{_CURRENCY})",
    re.IGNORECASE,
)
_SALE_WORD = re.compile(
    r"\b(?:sales?|bikri|bech(?:a|i|e)?)\b|बिक्री|सेल", re.IGNORECASE
)
_SALE_ACTION = re.compile(
    r"\b(?:record|add|update|save|enter|log|hui|hua|huyi|thi|the|"
    r"becha|bechi|beche|sold|ki|hai)\b|हुई|हुआ|थी|था|की|है|दर्ज|जोड़",
    re.IGNORECASE,
)
_NUMBER_TOKEN = re.compile(r"(?<![\w.])[0-9०-९][0-9०-९,]*(?:\.[0-9०-९]+)?(?![\w.])")
_QUANTITY_PATTERNS = (
    re.compile(
        r"\b(?P<quantity>\d{1,6})\s+(?P<item>[A-Za-z][\w-]*)\s+"
        r"(?:ke|ki|ka)\s+(?:packets?|pieces?|units?|items?|bottles?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?P<quantity>\d{1,6})\s+(?:packets?|pieces?|units?|items?|"
        r"bottles?)\s+(?:of\s+)?(?P<item>[A-Za-z][\w-]*)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?P<quantity>\d{1,6})\s*(?:pcs?|packets?|pieces?|units?|"
        r"items?|bottles?)\b",
        re.IGNORECASE,
    ),
)


class SalesAgent(BaseAgent):
    name = "sales"
    system_instruction = "Manage sales records only; never modify udhaar or inventory directly."
    allowed_tools = frozenset({
        "record_sale", "get_daily_sales", "get_sales_summary",
        "get_top_selling_products", "get_sales_ledger", "record_manual_sale",
    })
    MUTATING = frozenset({"record_sale", "record_manual_sale"})

    @staticmethod
    def recognize_sale_request(message: str) -> dict | None:
        """Parse clear sale-recording statements without depending on the LLM."""
        if not isinstance(message, str) or not _SALE_WORD.search(message):
            return None
        if not _SALE_ACTION.search(message):
            return None
        if re.search(
            r"\b(?:how|what|kya|kaise|kitna|kitni)\b|क्या|कैसे|कितना|कितनी|\?",
            message,
            re.I,
        ):
            return None

        quantity = None
        item_name = None
        quantity_spans = []
        for pattern in _QUANTITY_PATTERNS:
            match = pattern.search(message)
            if match:
                quantity = int(match.group("quantity"))
                item_name = match.groupdict().get("item")
                quantity_spans.append(match.span("quantity"))
                break

        date_match = re.search(
            r"\b(?P<date>[0-9०-९]{4}-[0-9०-९]{2}-[0-9०-९]{2}|"
            r"[0-9०-९]{1,2}[/-][0-9०-९]{1,2}[/-][0-9०-९]{4})\b",
            message,
        )
        sold_date = date.today()
        if date_match:
            digit_map = str.maketrans("०१२३४५६७८९", "0123456789")
            date_value = date_match.group("date").translate(digit_map)
            try:
                if "-" in date_value and len(date_value.split("-")[0]) == 4:
                    sold_date = date.fromisoformat(date_value)
                else:
                    sold_date = datetime.strptime(
                        date_value.replace("-", "/"), "%d/%m/%Y"
                    ).date()
            except ValueError:
                return {
                    "needs_clarification": True,
                    "clarification_question": "Sale ki date DD/MM/YYYY format mein bataiye.",
                }

        currency_matches = list(_CURRENCY_AMOUNT.finditer(message))
        amount_texts = [
            match.group("leading") or match.group("trailing")
            for match in currency_matches
        ]
        if len(amount_texts) > 1:
            return {
                "needs_clarification": True,
                "clarification_question": "Sale ka total amount bataiye.",
            }
        if amount_texts:
            amount_text = amount_texts[0]
        else:
            searchable = message
            if date_match:
                start, end = date_match.span()
                searchable = searchable[:start] + (" " * (end - start)) + searchable[end:]
            candidates = [
                match.group()
                for match in _NUMBER_TOKEN.finditer(searchable)
                if not any(
                    start <= match.start() < end
                    for start, end in quantity_spans
                )
            ]
            amount_text = candidates[0] if len(candidates) == 1 else None

        if not amount_text:
            return {
                "needs_clarification": True,
                "clarification_question": "Sale ka amount kitna tha?",
            }
        try:
            digit_map = str.maketrans("०१२३४५६७८९", "0123456789")
            amount_decimal = Decimal(
                amount_text.translate(digit_map).replace(",", "")
            )
            amount = float(amount_decimal)
        except (InvalidOperation, ValueError, OverflowError):
            amount = 0
        if not math.isfinite(amount) or amount <= 0:
            return {
                "needs_clarification": True,
                "clarification_question": "Sale ka valid positive amount bataiye.",
            }

        if item_name is None:
            item_match = re.search(
                r"\b(?:sale|bikri)\s+(?:of|for)\s+([A-Za-z][\w-]*)\b",
                message,
                re.IGNORECASE,
            )
            item_name = item_match.group(1) if item_match else None
        customer_match = re.search(
            r"\b(?:customer|grahak)(?:\s+name)?\s+"
            r"([A-Za-z][\w-]*(?:\s+[A-Za-z][\w-]*)?)\b",
            message,
            re.IGNORECASE,
        )
        details = []
        if item_name:
            details.append(str(item_name).strip())
        if quantity is not None:
            details.append(f"quantity {quantity}")
        if customer_match:
            details.append(f"customer {customer_match.group(1).strip()}")
        description = "Sale" + (": " + ", ".join(details) if details else "")
        return {
            "params": {
                "description": description,
                "amount": amount,
                "item_name": item_name,
                "quantity": quantity,
                "customer_name": (
                    customer_match.group(1).strip() if customer_match else None
                ),
                "sold_on": sold_date.isoformat(),
            }
        }

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        vendor_id = self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        if tool_name == "record_sale":
            if params.get("_inventory_validated") is not True:
                return {"success": False, "error": "Sale must be coordinated with Inventory Agent."}
            item = str(params.get("item_name") or "").strip()
            try:
                quantity_value = params.get("quantity")
                if isinstance(quantity_value, bool) or not float(quantity_value).is_integer():
                    return {"success": False, "error": "Sold quantity positive whole number honi chahiye."}
                qty = int(quantity_value)
                price_value = params.get("price_per_unit")
                if price_value is None:
                    price_value = params.get("price")
                price = float(price_value)
            except (TypeError, ValueError):
                return {"success": False, "error": "Quantity aur price valid numbers hone chahiye."}
            cost_value = params.get("cost_per_unit")
            try:
                cost = float(cost_value) if cost_value is not None else None
            except (TypeError, ValueError):
                return {"success": False, "error": "Purchase cost valid number hona chahiye."}
            if cost is not None and (
                not math.isfinite(cost) or cost < 0
            ):
                return {"success": False, "error": "Purchase cost valid non-negative number hona chahiye."}
            if cost == 0:
                cost = None
            if not item:
                return {"success": False, "error": "Kaunsa item becha? Product ka naam bataiye."}
            if isinstance(quantity_value, bool) or qty <= 0:
                return {"success": False, "error": "Sold quantity positive whole number honi chahiye."}
            if not math.isfinite(price) or price <= 0:
                return {"success": False, "error": "Selling price positive valid number honi chahiye."}
            try:
                total = round(qty * price, 2)
            except OverflowError:
                return {"success": False, "error": "Sale total is outside the supported range."}
            if not math.isfinite(total):
                return {"success": False, "error": "Sale total is outside the supported range."}
            now = datetime.now().isoformat(timespec="seconds")
            description = f"{item} x{qty} @ ₹{price:.2f}"
            item_id = params.get("item_id")
            cursor = db_conn.execute(
                "INSERT INTO sales(user_id,item_id,item_name,quantity,price_per_unit,"
                "cost_per_unit,description,amount,sold_on) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (vendor_id, item_id, item, qty, price, cost, description, total, now),
            )
            saved = db_conn.execute(
                "SELECT id,amount FROM sales WHERE id=? AND user_id=?",
                (cursor.lastrowid, vendor_id),
            ).fetchone()
            if not saved or round(saved["amount"], 2) != total:
                return {"success": False, "error": "Sale save verify nahi hui."}
            return {
                "success": True, "sale_id": cursor.lastrowid,
                "message": f"Sale record ho gayi: {description}. Total: ₹{total:.2f}.",
                "total_amount": total, "item": item, "quantity_sold": qty,
                "price_per_unit": price,
            }
        if tool_name == "get_daily_sales":
            return tool_get_daily_sales(db_conn, vendor_id)
        if tool_name == "get_sales_summary":
            return tool_get_sales_summary(db_conn, vendor_id)
        if tool_name == "get_top_selling_products":
            return tool_get_top_selling_products(db_conn, vendor_id)
        if tool_name == "get_sales_ledger":
            rows = db_conn.execute(
                "SELECT * FROM sales WHERE user_id=? ORDER BY id DESC LIMIT 100",
                (vendor_id,),
            ).fetchall()
            total = db_conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=?",
                (vendor_id,),
            ).fetchone()[0]
            profit = db_conn.execute(
                "SELECT COUNT(*),COALESCE(SUM(amount-cost_per_unit*quantity),0) "
                "FROM sales WHERE user_id=? AND cost_per_unit IS NOT NULL "
                "AND quantity IS NOT NULL",
                (vendor_id,),
            ).fetchone()
            return {"success": True, "rows": rows, "total": total,
                    "today": tool_get_daily_sales(db_conn, vendor_id)["total"],
                    "profit_total": round(profit[1], 2) if profit[0] else None}
        if tool_name == "record_manual_sale":
            description = str(params.get("description") or "").strip()
            item_name = str(params.get("item_name") or "").strip() or None
            customer_name = str(params.get("customer_name") or "").strip() or None
            quantity = params.get("quantity")
            try:
                if isinstance(params.get("amount"), bool):
                    raise ValueError
                amount = float(params.get("amount"))
            except (TypeError, ValueError, OverflowError):
                return {"success": False, "error": "Sale amount valid number hona chahiye."}
            if quantity is not None:
                try:
                    if isinstance(quantity, bool) or not float(quantity).is_integer():
                        raise ValueError
                    quantity = int(quantity)
                except (TypeError, ValueError, OverflowError):
                    return {"success": False, "error": "Quantity positive whole number honi chahiye."}
            if quantity is not None and quantity <= 0:
                return {"success": False, "error": "Quantity positive whole number honi chahiye."}
            if not math.isfinite(amount) or amount <= 0:
                return {"success": False, "error": "Sale amount positive valid number hona chahiye."}
            amount = round(amount, 2)
            item_id = params.get("item_id")
            if item_id is not None and (
                isinstance(item_id, bool) or not isinstance(item_id, int) or item_id <= 0
            ):
                return {"success": False, "error": "Valid inventory item zaroori hai."}
            try:
                unit_price = (
                    float(params.get("price_per_unit"))
                    if params.get("price_per_unit") is not None
                    else amount / quantity if quantity else 0
                )
                cost = (
                    float(params.get("cost_per_unit"))
                    if params.get("cost_per_unit") is not None else None
                )
            except (TypeError, ValueError, OverflowError):
                return {"success": False, "error": "Per-unit prices valid numbers hone chahiye."}
            if (not math.isfinite(unit_price) or unit_price < 0
                    or (cost is not None and (not math.isfinite(cost) or cost < 0))):
                return {"success": False, "error": "Per-unit prices valid non-negative numbers hone chahiye."}
            if cost == 0:
                cost = None
            if not description:
                description = "Sale" + (
                    f": {item_name}" if item_name else ""
                )
                if quantity is not None:
                    description += f", quantity {quantity}"
            elif item_name and item_name.lower() not in description.lower():
                description = f"{description}; item: {item_name}"
            if quantity is not None and str(quantity) not in description:
                description = f"{description}; quantity: {quantity}"
            if customer_name and customer_name.lower() not in description.lower():
                description = f"{description}; customer: {customer_name}"
            sold_on = params.get("sold_on")
            if sold_on:
                try:
                    sold_on = date.fromisoformat(str(sold_on)).isoformat()
                except ValueError:
                    return {"success": False, "error": "Sale ki date valid nahi hai."}
                sold_on = f"{sold_on}T{datetime.now().strftime('%H:%M:%S')}"
            else:
                sold_on = datetime.now().isoformat(timespec="seconds")

            idempotency_key = params.get("_idempotency_key")
            if idempotency_key:
                existing = db_conn.execute(
                    "SELECT s.id,s.amount FROM sale_operation_receipts r "
                    "JOIN sales s ON s.id=r.sale_id AND s.user_id=r.user_id "
                    "WHERE r.operation_id=? AND r.user_id=?",
                    (idempotency_key, vendor_id),
                ).fetchone()
                if existing:
                    return {
                        "success": True,
                        "sale_id": existing["id"],
                        "total_amount": round(existing["amount"], 2),
                        "message": f"Sale pehle hi record ho chuki hai: ₹{existing['amount']:.2f}.",
                        "already_recorded": True,
                    }

            try:
                cursor = db_conn.execute(
                    "INSERT INTO sales(user_id,item_id,item_name,quantity,price_per_unit,"
                    "cost_per_unit,description,amount,sold_on) VALUES(?,?,?,?,?,?,?,?,?)",
                    (vendor_id, item_id, item_name, quantity, unit_price, cost,
                     description, amount, sold_on),
                )
                sale_id = cursor.lastrowid
                if idempotency_key:
                    db_conn.execute(
                        "INSERT INTO sale_operation_receipts"
                        "(operation_id,user_id,sale_id,created) VALUES(?,?,?,?)",
                        (idempotency_key, vendor_id, sale_id, sold_on),
                    )
                saved = db_conn.execute(
                    "SELECT id,amount FROM sales WHERE id=? AND user_id=?",
                    (sale_id, vendor_id),
                ).fetchone()
                if not saved or round(saved["amount"], 2) != amount:
                    raise sqlite3.IntegrityError("Sale save verification failed.")
            except sqlite3.Error:
                raise
            return {
                "success": True,
                "sale_id": sale_id,
                "total_amount": amount,
                "message": f"Sale record ho gayi: ₹{amount:.2f}.",
            }
        return {"success": False, "error": "Unsupported sales operation."}
