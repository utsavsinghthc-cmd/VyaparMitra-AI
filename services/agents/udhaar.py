from services.agent import (
    tool_add_credit_entry,
    tool_get_customer_credit,
    tool_get_all_credit_customers,
    tool_get_outstanding_balances,
    tool_record_credit_payment,
    tool_get_credit_history,
    tool_get_total_outstanding,
    tool_get_daily_credit_summary,
    tool_get_overdue_credits,
    tool_search_credit_customer,
    tool_generate_credit_report,
)
from services.agents.base import BaseAgent
from datetime import date, datetime
import json
import math


class UdhaarAgent(BaseAgent):
    name = "udhaar"
    system_instruction = "Manage vendor-scoped udhaar records only; never modify inventory or sales."
    allowed_tools = frozenset({
        "add_credit_entry", "get_customer_credit", "get_all_credit_customers",
        "get_outstanding_balances", "record_credit_payment", "get_credit_history",
        "get_total_outstanding", "get_daily_credit_summary", "get_overdue_credits",
        "search_credit_customer", "generate_credit_report",
        "get_udhaar_section", "get_customer_detail", "record_repayment_for_customer",
        "void_transaction", "edit_transaction", "search_customer",
    })
    MUTATING = frozenset({
        "add_credit_entry", "record_credit_payment",
        "record_repayment_for_customer", "void_transaction", "edit_transaction",
    })

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        vendor_id = self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        customer = str(params.get("customer_name") or "").strip()
        if isinstance(params.get("amount"), bool):
            amount = None
        else:
            amount = params.get("amount")
        try:
            amount = float(amount) if amount is not None else None
        except (TypeError, ValueError):
            amount = None
        if amount is not None and not math.isfinite(amount):
            amount = None

        if tool_name == "add_credit_entry":
            if not customer or amount is None:
                return {"success": False, "error": "Customer aur udhaar amount zaroori hain."}
            return tool_add_credit_entry(
                db_conn, vendor_id, customer, amount,
                params.get("description"), params.get("mobile"),
                params.get("due_date"), params.get("notes"),
                params.get("transaction_date"), params.get("quantity"),
            )
        if tool_name == "record_credit_payment":
            if not customer or amount is None:
                return {"success": False, "error": "Customer aur payment amount zaroori hain."}
            return tool_record_credit_payment(
                db_conn, vendor_id, customer, amount,
                payment_date=params.get("payment_date"), notes=params.get("notes"),
            )
        if tool_name == "get_customer_credit":
            return tool_get_customer_credit(db_conn, vendor_id, customer)
        if tool_name == "get_all_credit_customers":
            return tool_get_all_credit_customers(db_conn, vendor_id)
        if tool_name == "get_outstanding_balances":
            return tool_get_outstanding_balances(db_conn, vendor_id)
        if tool_name == "get_credit_history":
            return tool_get_credit_history(db_conn, vendor_id, customer)
        if tool_name == "get_total_outstanding":
            return tool_get_total_outstanding(db_conn, vendor_id)
        if tool_name == "get_daily_credit_summary":
            return tool_get_daily_credit_summary(db_conn, vendor_id)
        if tool_name == "get_overdue_credits":
            return tool_get_overdue_credits(db_conn, vendor_id)
        if tool_name == "search_credit_customer":
            return tool_search_credit_customer(db_conn, vendor_id, customer)
        if tool_name == "generate_credit_report":
            return tool_generate_credit_report(db_conn, vendor_id)
        if tool_name == "get_udhaar_section":
            customers = db_conn.execute("""
                SELECT cc.id,cc.customer_name,cc.mobile,cc.created_at,
                    COALESCE(SUM(CASE WHEN ct.transaction_type='CREDIT' AND ct.is_void=0
                        THEN ct.amount ELSE 0 END),0) AS total_credited,
                    COALESCE(SUM(CASE WHEN ct.transaction_type='REPAYMENT' AND ct.is_void=0
                        THEN ct.amount ELSE 0 END),0) AS total_repaid,
                    MAX(ct.transaction_date) AS last_txn_date
                FROM credit_customers cc
                LEFT JOIN credit_transactions ct ON ct.customer_id=cc.id
                    AND ct.vendor_id=cc.vendor_id
                WHERE cc.vendor_id=? GROUP BY cc.id ORDER BY cc.customer_name
            """, (vendor_id,)).fetchall()
            customer_rows = []
            for row in customers:
                data = dict(row)
                data["outstanding"] = round(data["total_credited"] - data["total_repaid"], 2)
                data["status"] = "settled" if data["outstanding"] <= 0 else "pending"
                customer_rows.append(data)
            total_outstanding = db_conn.execute("""
                SELECT COALESCE(
                    SUM(CASE WHEN transaction_type='CREDIT' AND is_void=0 THEN amount ELSE 0 END) -
                    SUM(CASE WHEN transaction_type='REPAYMENT' AND is_void=0 THEN amount ELSE 0 END) -
                    SUM(CASE WHEN transaction_type='ADJUSTMENT' AND is_void=0 THEN amount ELSE 0 END) -
                    SUM(CASE WHEN transaction_type='REVERSAL' AND is_void=0 THEN amount ELSE 0 END),0)
                FROM credit_transactions WHERE vendor_id=?
            """, (vendor_id,)).fetchone()[0]
            today = date.today().isoformat()
            today_credited = db_conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM credit_transactions "
                "WHERE vendor_id=? AND transaction_type='CREDIT' AND is_void=0 AND transaction_date LIKE ?",
                (vendor_id, today + "%"),
            ).fetchone()[0]
            today_repaid = db_conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM credit_transactions "
                "WHERE vendor_id=? AND transaction_type='REPAYMENT' AND is_void=0 AND transaction_date LIKE ?",
                (vendor_id, today + "%"),
            ).fetchone()[0]
            overdue_count = db_conn.execute(
                "SELECT COUNT(DISTINCT customer_id) FROM credit_transactions "
                "WHERE vendor_id=? AND transaction_type='CREDIT' AND is_void=0 "
                "AND due_date IS NOT NULL AND due_date<?",
                (vendor_id, today),
            ).fetchone()[0]
            total_credited = db_conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM credit_transactions "
                "WHERE vendor_id=? AND transaction_type='CREDIT' AND is_void=0",
                (vendor_id,),
            ).fetchone()[0]
            total_repaid = db_conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM credit_transactions "
                "WHERE vendor_id=? AND transaction_type='REPAYMENT' AND is_void=0",
                (vendor_id,),
            ).fetchone()[0]
            return {
                "success": True, "customers": customer_rows,
                "total_outstanding": round(total_outstanding, 2),
                "total_credited": round(total_credited, 2),
                "total_repaid": round(total_repaid, 2),
                "customers_pending": sum(c["outstanding"] > 0 for c in customer_rows),
                "today_credited": round(today_credited, 2),
                "today_repaid": round(today_repaid, 2),
                "overdue_count": overdue_count,
            }
        if tool_name == "get_customer_detail":
            customer_id = params.get("customer_id")
            if not isinstance(customer_id, int):
                return {"success": False, "error": "Valid customer ID zaroori hai."}
            customer = db_conn.execute(
                "SELECT * FROM credit_customers WHERE id=? AND vendor_id=?",
                (customer_id, vendor_id),
            ).fetchone()
            if not customer:
                return {"success": False, "error": "Customer nahi mila."}
            transactions = db_conn.execute(
                "SELECT * FROM credit_transactions WHERE customer_id=? AND vendor_id=? "
                "ORDER BY transaction_date DESC,id DESC",
                (customer_id, vendor_id),
            ).fetchall()
            balance = 0.0
            for txn in transactions:
                if txn["is_void"]:
                    continue
                balance += txn["amount"] if txn["transaction_type"] == "CREDIT" else -txn["amount"]
            return {
                "success": True, "customer": customer,
                "transactions": transactions, "outstanding": round(balance, 2),
                "total_credit": sum(
                    t["amount"] for t in transactions
                    if t["transaction_type"] == "CREDIT" and not t["is_void"]
                ),
                "total_repaid": sum(
                    t["amount"] for t in transactions
                    if t["transaction_type"] == "REPAYMENT" and not t["is_void"]
                ),
            }
        if tool_name == "record_repayment_for_customer":
            customer_id = params.get("customer_id")
            if not isinstance(customer_id, int) or amount is None or amount <= 0:
                return {"success": False, "error": "Customer aur valid positive amount zaroori hain."}
            customer_row = db_conn.execute(
                "SELECT id,customer_name FROM credit_customers WHERE id=? AND vendor_id=?",
                (customer_id, vendor_id),
            ).fetchone()
            if not customer_row:
                return {"success": False, "error": "Customer nahi mila."}
            transactions = db_conn.execute(
                "SELECT transaction_type,amount FROM credit_transactions "
                "WHERE customer_id=? AND vendor_id=? AND is_void=0",
                (customer_id, vendor_id),
            ).fetchall()
            outstanding = sum(
                row["amount"] if row["transaction_type"] == "CREDIT" else -row["amount"]
                for row in transactions
            )
            amount = round(amount, 2)
            if outstanding <= 0 or amount > outstanding + 0.001:
                return {"success": False,
                        "error": f"Payment amount outstanding ₹{outstanding:.2f} se zyada nahi ho sakta."}
            try:
                now = datetime.now().isoformat(timespec="seconds")
                cursor = db_conn.execute(
                    "INSERT INTO credit_transactions(vendor_id,customer_id,transaction_type,amount,"
                    "description,transaction_date,notes,created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (vendor_id, customer_id, "REPAYMENT", amount,
                     f"Repayment from {customer_row['customer_name']}",
                     params.get("payment_date") or date.today().isoformat(),
                     params.get("notes"), now),
                )
                txn_id = cursor.lastrowid
                db_conn.execute(
                    "INSERT INTO credit_audit_log(vendor_id,transaction_id,action,previous_value,"
                    "new_value,created_at) VALUES(?,?,?,?,?,?)",
                    (vendor_id, txn_id, "REPAYMENT_ADDED", json.dumps({"outstanding": outstanding}),
                     json.dumps({"amount": amount}),
                     datetime.now().isoformat(timespec="seconds")),
                )
                db_conn.commit()
                verify = db_conn.execute(
                    "SELECT id FROM credit_transactions WHERE id=? AND vendor_id=?",
                    (txn_id, vendor_id),
                ).fetchone()
                if not verify:
                    db_conn.rollback()
                    return {"success": False, "error": "Repayment save verify nahi hui."}
                return {"success": True, "message":
                        f"{customer_row['customer_name']} ne ₹{amount:.2f} diye.",
                        "customer_name": customer_row["customer_name"],
                        "amount_paid": amount,
                        "remaining_outstanding": round(outstanding - amount, 2)}
            except Exception:
                db_conn.rollback()
                raise
        if tool_name == "void_transaction":
            txn_id = params.get("transaction_id")
            txn = db_conn.execute(
                "SELECT * FROM credit_transactions WHERE id=? AND vendor_id=?",
                (txn_id, vendor_id),
            ).fetchone()
            if not txn or txn["is_void"]:
                return {"success": False, "error": "Active transaction nahi mila."}
            try:
                db_conn.execute(
                    "UPDATE credit_transactions SET is_void=1 WHERE id=? AND vendor_id=?",
                    (txn_id, vendor_id),
                )
                db_conn.execute(
                    "INSERT INTO credit_audit_log(vendor_id,transaction_id,action,previous_value,"
                    "new_value,created_at) VALUES(?,?,?,?,?,?)",
                    (vendor_id, txn_id, "TRANSACTION_VOIDED",
                     json.dumps({"type": txn["transaction_type"], "amount": txn["amount"]}),
                     json.dumps({"is_void": 1}), datetime.now().isoformat(timespec="seconds")),
                )
                db_conn.commit()
                return {"success": True, "customer_id": txn["customer_id"]}
            except Exception:
                db_conn.rollback()
                raise
        if tool_name == "edit_transaction":
            txn_id = params.get("transaction_id")
            txn = db_conn.execute(
                "SELECT * FROM credit_transactions WHERE id=? AND vendor_id=? AND is_void=0",
                (txn_id, vendor_id),
            ).fetchone()
            if not txn:
                return {"success": False, "error": "Active transaction nahi mila."}
            description = str(params.get("description") or "").strip() or None
            notes = str(params.get("notes") or "").strip() or None
            due_date = str(params.get("due_date") or "").strip() or None
            try:
                db_conn.execute(
                    "UPDATE credit_transactions SET description=?,notes=?,due_date=? "
                    "WHERE id=? AND vendor_id=? AND is_void=0",
                    (description, notes, due_date, txn_id, vendor_id),
                )
                db_conn.execute(
                    "INSERT INTO credit_audit_log(vendor_id,transaction_id,action,previous_value,"
                    "new_value,created_at) VALUES(?,?,?,?,?,?)",
                    (vendor_id, txn_id, "TRANSACTION_EDITED", None,
                     json.dumps({"description": description, "notes": notes, "due_date": due_date}),
                     datetime.now().isoformat(timespec="seconds")),
                )
                db_conn.commit()
                return {"success": True, "customer_id": txn["customer_id"]}
            except Exception:
                db_conn.rollback()
                raise
        if tool_name == "search_customer":
            query = str(params.get("query") or "").strip()
            rows = db_conn.execute(
                "SELECT id,customer_name,mobile FROM credit_customers "
                "WHERE vendor_id=? AND (LOWER(customer_name) LIKE ? OR mobile LIKE ?) LIMIT 20",
                (vendor_id, f"%{query.lower()}%", f"%{query}%"),
            ).fetchall()
            return {"success": True, "customers": rows}
        return {"success": False, "error": "Unsupported udhaar operation."}
