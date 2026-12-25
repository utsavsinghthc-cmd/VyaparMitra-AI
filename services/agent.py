"""Authorized SQLite business-operation services used by section agents."""

import logging
from datetime import datetime, date

logger = logging.getLogger(__name__)

# ── Database tool implementations ─────────────────────────────────────────────

def tool_get_inventory(db_conn, user_id: int) -> dict:
    rows = db_conn.execute(
        "SELECT id,item,quantity,price,purchase_price,updated "
        "FROM inventory WHERE user_id=? ORDER BY item",
        (user_id,)
    ).fetchall()
    items = [{"id": r["id"], "item": r["item"], "quantity": r["quantity"],
              "price": r["price"], "purchase_price": r["purchase_price"],
              "updated": r["updated"]} for r in rows]
    return {"success": True, "items": items, "count": len(items)}


def tool_get_low_stock(db_conn, user_id: int, threshold: int = 5) -> dict:
    rows = db_conn.execute(
        "SELECT item,quantity,price,purchase_price FROM inventory "
        "WHERE user_id=? AND quantity<=? ORDER BY quantity",
        (user_id, threshold)
    ).fetchall()
    items = [{"item": r["item"], "quantity": r["quantity"], "price": r["price"],
              "purchase_price": r["purchase_price"]} for r in rows]
    return {"success": True, "items": items, "count": len(items)}


def tool_get_product_details(db_conn, user_id: int, item_name: str) -> dict:
    row = db_conn.execute(
        "SELECT id,item,quantity,price,purchase_price,updated FROM inventory "
        "WHERE user_id=? AND LOWER(item) LIKE ?",
        (user_id, f"%{item_name.lower()}%")
    ).fetchone()
    if not row:
        return {"success": False, "error": f"Product '{item_name}' inventory mein nahi mila."}
    return {"success": True, "item": {"id": row["id"], "item": row["item"],
            "quantity": row["quantity"], "price": row["price"],
            "purchase_price": row["purchase_price"], "updated": row["updated"]}}


def tool_add_product(db_conn, user_id: int, item_name: str, quantity: int,
                     price: float, purchase_price: float = 0) -> dict:
    # Validate
    if not item_name or not item_name.strip():
        return {"success": False, "error": "Item ka naam zaroori hai."}
    if quantity < 0:
        return {"success": False, "error": "Quantity negative nahi ho sakti."}
    if price < 0 or purchase_price < 0:
        return {"success": False, "error": "Price negative nahi ho sakti."}

    item_name = item_name.strip()
    # Check duplicate
    existing = db_conn.execute(
        "SELECT id FROM inventory WHERE user_id=? AND LOWER(item)=LOWER(?)",
        (user_id, item_name)
    ).fetchone()
    if existing:
        return {"success": False,
                "error": f"'{item_name}' pehle se inventory mein hai. Stock update karne ke liye 'update_stock' use karein."}

    now = datetime.now().isoformat(timespec="seconds")
    cur = db_conn.execute(
        "INSERT INTO inventory(user_id,item,quantity,price,purchase_price,updated) "
        "VALUES(?,?,?,?,?,?)",
        (user_id, item_name, int(quantity), float(price),
         float(purchase_price), now)
    )
    db_conn.commit()
    # Verify
    new_id = cur.lastrowid
    verify = db_conn.execute("SELECT * FROM inventory WHERE id=?", (new_id,)).fetchone()
    if not verify:
        return {"success": False, "error": "Database mein save nahi hua. Please retry karein."}
    return {"success": True, "message": f"'{item_name}' inventory mein add ho gaya.",
            "item": {"id": new_id, "item": verify["item"],
                     "quantity": verify["quantity"], "price": verify["price"],
                     "purchase_price": verify["purchase_price"]}}


def tool_update_stock(db_conn, user_id: int, item_name: str, quantity: int) -> dict:
    if quantity < 0:
        return {"success": False, "error": "Quantity negative nahi ho sakti."}

    # Find item (fuzzy match)
    row = db_conn.execute(
        "SELECT id, item, quantity FROM inventory WHERE user_id=? AND LOWER(item) LIKE ?",
        (user_id, f"%{item_name.lower()}%")
    ).fetchone()
    if not row:
        return {"success": False, "error": f"'{item_name}' inventory mein nahi mila."}

    db_conn.execute(
        "UPDATE inventory SET quantity=?, updated=? WHERE id=? AND user_id=?",
        (int(quantity), datetime.now().isoformat(timespec="seconds"), row["id"], user_id)
    )
    db_conn.commit()
    # Verify
    verify = db_conn.execute("SELECT quantity FROM inventory WHERE id=?", (row["id"],)).fetchone()
    if not verify or verify["quantity"] != int(quantity):
        return {"success": False, "error": "Update verify nahi hua. Please retry karein."}
    return {"success": True, "message": f"'{row['item']}' ki quantity {quantity} ho gayi.",
            "item": row["item"], "new_quantity": int(quantity)}


def tool_delete_product(db_conn, user_id: int, item_name: str) -> dict:
    row = db_conn.execute(
        "SELECT id, item FROM inventory WHERE user_id=? AND LOWER(item) LIKE ?",
        (user_id, f"%{item_name.lower()}%")
    ).fetchone()
    if not row:
        return {"success": False, "error": f"'{item_name}' inventory mein nahi mila."}

    db_conn.execute("DELETE FROM inventory WHERE id=? AND user_id=?", (row["id"], user_id))
    db_conn.commit()
    # Verify deleted
    check = db_conn.execute("SELECT id FROM inventory WHERE id=?", (row["id"],)).fetchone()
    if check:
        return {"success": False, "error": "Delete verify nahi hua. Please retry karein."}
    return {"success": True, "message": f"'{row['item']}' inventory se delete ho gaya.",
            "deleted_item": row["item"]}


def tool_get_daily_sales(db_conn, user_id: int) -> dict:
    today = date.today().isoformat()
    rows = db_conn.execute(
        "SELECT description, amount, sold_on FROM sales WHERE user_id=? AND sold_on LIKE ? ORDER BY id DESC",
        (user_id, today + "%")
    ).fetchall()
    total = sum(r["amount"] for r in rows)
    sales = [{"description": r["description"], "amount": r["amount"],
              "time": r["sold_on"][11:16]} for r in rows]
    return {"success": True, "date": today, "sales": sales,
            "count": len(sales), "total": round(total, 2)}


def tool_get_sales_summary(db_conn, user_id: int) -> dict:
    today = date.today().isoformat()
    this_month = datetime.now().strftime("%Y-%m")

    today_total = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, today + "%")
    ).fetchone()[0]

    month_total = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, this_month + "%")
    ).fetchone()[0]

    today_count = db_conn.execute(
        "SELECT COUNT(*) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, today + "%")
    ).fetchone()[0]

    today_profit = db_conn.execute(
        "SELECT COUNT(*),COALESCE(SUM(amount-cost_per_unit*quantity),0) "
        "FROM sales WHERE user_id=? AND sold_on LIKE ? "
        "AND cost_per_unit IS NOT NULL AND quantity IS NOT NULL",
        (user_id, today + "%"),
    ).fetchone()
    month_profit = db_conn.execute(
        "SELECT COUNT(*),COALESCE(SUM(amount-cost_per_unit*quantity),0) "
        "FROM sales WHERE user_id=? AND sold_on LIKE ? "
        "AND cost_per_unit IS NOT NULL AND quantity IS NOT NULL",
        (user_id, this_month + "%"),
    ).fetchone()

    return {"success": True, "today_total": round(today_total, 2),
            "today_count": today_count,
            "month_total": round(month_total, 2),
            "today_profit": round(today_profit[1], 2) if today_profit[0] else None,
            "today_profit_records": today_profit[0],
            "month_profit": round(month_profit[1], 2) if month_profit[0] else None,
            "month_profit_records": month_profit[0],
            "month": this_month, "date": today}


def tool_get_business_summary(db_conn, user_id: int) -> dict:
    inv = tool_get_inventory(db_conn, user_id)
    low = tool_get_low_stock(db_conn, user_id)
    sales = tool_get_sales_summary(db_conn, user_id)

    total_stock_value = sum(i["quantity"] * i["price"] for i in inv["items"])
    purchase_stock_value = sum(
        i["quantity"] * i["purchase_price"] for i in inv["items"]
        if i["purchase_price"] > 0
    )
    return {
        "success": True,
        "inventory": {
            "total_products": inv["count"],
            "low_stock_count": low["count"],
            "low_stock_items": [i["item"] for i in low["items"]],
            "estimated_stock_value": round(total_stock_value, 2),
            "estimated_purchase_value": round(purchase_stock_value, 2),
        },
        "sales": {
            "today": sales["today_total"],
            "today_transactions": sales["today_count"],
            "this_month": sales["month_total"],
        },
    }


# ── Udhaar (Credit) tool implementations ─────────────────────────────────────

def _credit_outstanding(db_conn, customer_id: int, vendor_id: int) -> float:
    """Calculate outstanding balance from transaction records."""
    rows = db_conn.execute(
        "SELECT transaction_type, amount FROM credit_transactions "
        "WHERE customer_id=? AND vendor_id=? AND is_void=0",
        (customer_id, vendor_id)
    ).fetchall()
    balance = 0.0
    for r in rows:
        if r["transaction_type"] == "CREDIT":
            balance += r["amount"]
        else:
            balance -= r["amount"]
    return round(balance, 2)


def _find_or_create_customer_agent(db_conn, vendor_id: int, customer_name: str, mobile: str = None):
    """Find or create credit customer record. Returns (row, created)."""
    cust = db_conn.execute(
        "SELECT * FROM credit_customers WHERE vendor_id=? AND LOWER(customer_name)=LOWER(?)",
        (vendor_id, customer_name.strip())
    ).fetchone()
    if cust:
        return cust, False
    now = datetime.now().isoformat(timespec="seconds")
    cur = db_conn.execute(
        "INSERT INTO credit_customers(vendor_id, customer_name, mobile, created_at) VALUES(?,?,?,?)",
        (vendor_id, customer_name.strip(), mobile or None, now)
    )
    cust = db_conn.execute("SELECT * FROM credit_customers WHERE id=?", (cur.lastrowid,)).fetchone()
    return cust, True


def _credit_audit_agent(db_conn, vendor_id: int, txn_id, action: str, prev=None, new=None):
    import json as _json
    db_conn.execute(
        "INSERT INTO credit_audit_log(vendor_id, transaction_id, action, previous_value, new_value, created_at)"
        " VALUES(?,?,?,?,?,?)",
        (vendor_id, txn_id, action,
         _json.dumps(prev) if prev is not None else None,
         _json.dumps(new) if new is not None else None,
         datetime.now().isoformat(timespec="seconds"))
    )


def tool_add_credit_entry(db_conn, vendor_id: int, customer_name: str, amount: float,
                           description: str = None, mobile: str = None, due_date: str = None,
                           notes: str = None, transaction_date: str = None,
                           quantity: str = None) -> dict:
    """Add a new credit/udhaar entry for a customer."""
    if not customer_name or not customer_name.strip():
        return {"success": False, "error": "Customer ka naam zaroori hai."}
    if amount is None or amount <= 0:
        return {"success": False, "error": "Amount valid aur positive hona chahiye."}

    try:
        amount = round(float(amount), 2)
        cust, created = _find_or_create_customer_agent(db_conn, vendor_id, customer_name, mobile)
        now = datetime.now().isoformat(timespec="seconds")
        cur = db_conn.execute(
            "INSERT INTO credit_transactions(vendor_id, customer_id, transaction_type, amount, description, "
            "quantity, transaction_date, due_date, notes, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (vendor_id, cust["id"], "CREDIT", amount,
             description or f"Udhaar given to {customer_name}", quantity,
             transaction_date or date.today().isoformat(), due_date or None, notes or None, now)
        )
        txn_id = cur.lastrowid
        _credit_audit_agent(db_conn, vendor_id, txn_id, "CREDIT_ADDED_BY_AI", None,
                            {"customer": customer_name, "amount": amount})
        db_conn.commit()
        # Verify
        verify = db_conn.execute("SELECT id FROM credit_transactions WHERE id=?", (txn_id,)).fetchone()
        if not verify:
            return {"success": False, "error": "Database mein save nahi hua. Please retry karein."}
        outstanding = _credit_outstanding(db_conn, cust["id"], vendor_id)
        return {
            "success": True,
            "message": f"{customer_name} ke naam ₹{amount:.2f} ka udhaar record ho gaya.",
            "customer_name": cust["customer_name"],
            "customer_id": cust["id"],
            "amount_credited": amount,
            "outstanding_balance": outstanding,
            "is_new_customer": created,
        }
    except Exception as e:
        try:
            db_conn.rollback()
        except Exception:
            pass
        logger.error("add_credit_entry failed: %s", e)
        return {"success": False, "error": "Credit entry save nahi hua. Please retry karein."}


def tool_get_customer_credit(db_conn, vendor_id: int, customer_name: str) -> dict:
    """Get outstanding balance and summary for a customer."""
    if not customer_name:
        return {"success": False, "error": "Customer ka naam bataiye."}
    cust = db_conn.execute(
        "SELECT * FROM credit_customers WHERE vendor_id=? AND LOWER(customer_name) LIKE ?",
        (vendor_id, f"%{customer_name.strip().lower()}%")
    ).fetchone()
    if not cust:
        return {"success": False, "error": f"'{customer_name}' naam ka customer nahi mila."}

    outstanding = _credit_outstanding(db_conn, cust["id"], vendor_id)
    total_credit = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE customer_id=? AND vendor_id=? AND transaction_type='CREDIT' AND is_void=0",
        (cust["id"], vendor_id)
    ).fetchone()[0]
    total_repaid = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE customer_id=? AND vendor_id=? AND transaction_type='REPAYMENT' AND is_void=0",
        (cust["id"], vendor_id)
    ).fetchone()[0]
    last_txn = db_conn.execute(
        "SELECT transaction_date, transaction_type, amount FROM credit_transactions "
        "WHERE customer_id=? AND vendor_id=? AND is_void=0 ORDER BY transaction_date DESC, id DESC LIMIT 1",
        (cust["id"], vendor_id)
    ).fetchone()
    return {
        "success": True,
        "customer_name": cust["customer_name"],
        "mobile": cust["mobile"],
        "outstanding_balance": outstanding,
        "total_credited": round(total_credit, 2),
        "total_repaid": round(total_repaid, 2),
        "status": "settled" if outstanding <= 0 else "pending",
        "last_transaction": dict(last_txn) if last_txn else None,
    }


def tool_get_all_credit_customers(db_conn, vendor_id: int) -> dict:
    """List all credit customers with balances."""
    rows = db_conn.execute("""
        SELECT cc.id, cc.customer_name, cc.mobile,
               COALESCE(SUM(CASE WHEN ct.transaction_type='CREDIT'    AND ct.is_void=0 THEN ct.amount ELSE 0 END),0) AS total_credited,
               COALESCE(SUM(CASE WHEN ct.transaction_type='REPAYMENT' AND ct.is_void=0 THEN ct.amount ELSE 0 END),0) AS total_repaid,
               MAX(ct.transaction_date) AS last_txn_date
        FROM credit_customers cc
        LEFT JOIN credit_transactions ct ON ct.customer_id=cc.id AND ct.vendor_id=cc.vendor_id
        WHERE cc.vendor_id=?
        GROUP BY cc.id
        ORDER BY (total_credited - total_repaid) DESC
    """, (vendor_id,)).fetchall()

    customers = []
    for r in rows:
        outstanding = round(r["total_credited"] - r["total_repaid"], 2)
        customers.append({
            "customer_name": r["customer_name"],
            "mobile": r["mobile"],
            "outstanding": outstanding,
            "total_credited": round(r["total_credited"], 2),
            "total_repaid": round(r["total_repaid"], 2),
            "last_txn_date": r["last_txn_date"],
            "status": "settled" if outstanding <= 0 else "pending",
        })
    pending = [c for c in customers if c["status"] == "pending"]
    return {"success": True, "customers": customers, "total_customers": len(customers),
            "pending_count": len(pending)}


def tool_get_outstanding_balances(db_conn, vendor_id: int) -> dict:
    """Show all customers with pending outstanding balances."""
    result = tool_get_all_credit_customers(db_conn, vendor_id)
    if not result["success"]:
        return result
    pending = [c for c in result["customers"] if c["outstanding"] > 0]
    total = round(sum(c["outstanding"] for c in pending), 2)
    return {"success": True, "pending_customers": pending, "count": len(pending),
            "total_outstanding": total}


def tool_record_credit_payment(db_conn, vendor_id: int, customer_name: str, amount: float,
                                payment_date: str = None, notes: str = None) -> dict:
    """Record a repayment from a customer."""
    if not customer_name:
        return {"success": False, "error": "Customer ka naam bataiye."}
    if amount is None or amount <= 0:
        return {"success": False, "error": "Repayment amount valid aur positive hona chahiye."}

    cust = db_conn.execute(
        "SELECT * FROM credit_customers WHERE vendor_id=? AND LOWER(customer_name) LIKE ?",
        (vendor_id, f"%{customer_name.strip().lower()}%")
    ).fetchone()
    if not cust:
        return {"success": False, "error": f"'{customer_name}' naam ka customer nahi mila. Pehle udhaar add karein."}

    outstanding = _credit_outstanding(db_conn, cust["id"], vendor_id)
    if outstanding <= 0:
        return {"success": False, "error": f"{cust['customer_name']} ka koi outstanding balance nahi hai."}

    amount = round(float(amount), 2)
    if amount > outstanding + 0.001:
        return {"success": False,
                "error": f"Repayment ₹{amount:.2f} outstanding ₹{outstanding:.2f} se zyada nahi ho sakta."}

    try:
        now = datetime.now().isoformat(timespec="seconds")
        txn_date = payment_date or date.today().isoformat()
        cur = db_conn.execute(
            "INSERT INTO credit_transactions(vendor_id, customer_id, transaction_type, amount, "
            "description, transaction_date, notes, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (vendor_id, cust["id"], "REPAYMENT", amount,
             f"Repayment from {cust['customer_name']}", txn_date, notes or None, now)
        )
        txn_id = cur.lastrowid
        _credit_audit_agent(db_conn, vendor_id, txn_id, "REPAYMENT_ADDED_BY_AI", None,
                            {"customer": cust["customer_name"], "amount": amount})
        db_conn.commit()
        verify = db_conn.execute("SELECT id FROM credit_transactions WHERE id=?", (txn_id,)).fetchone()
        if not verify:
            return {"success": False, "error": "Repayment save nahi hua. Please retry karein."}
        new_outstanding = _credit_outstanding(db_conn, cust["id"], vendor_id)
        return {
            "success": True,
            "message": f"{cust['customer_name']} ne ₹{amount:.2f} diye. Remaining outstanding: ₹{new_outstanding:.2f}.",
            "customer_name": cust["customer_name"],
            "amount_paid": amount,
            "previous_outstanding": outstanding,
            "remaining_outstanding": new_outstanding,
            "fully_settled": new_outstanding <= 0,
        }
    except Exception as e:
        try:
            db_conn.rollback()
        except Exception:
            pass
        logger.error("record_credit_payment failed: %s", e)
        return {"success": False, "error": "Repayment save nahi hua. Please retry karein."}


def tool_get_credit_history(db_conn, vendor_id: int, customer_name: str) -> dict:
    """Get full transaction history for a customer."""
    if not customer_name:
        return {"success": False, "error": "Customer ka naam bataiye."}
    cust = db_conn.execute(
        "SELECT * FROM credit_customers WHERE vendor_id=? AND LOWER(customer_name) LIKE ?",
        (vendor_id, f"%{customer_name.strip().lower()}%")
    ).fetchone()
    if not cust:
        return {"success": False, "error": f"'{customer_name}' naam ka customer nahi mila."}

    txns = db_conn.execute(
        "SELECT transaction_type, amount, description, transaction_date, due_date, notes, is_void "
        "FROM credit_transactions WHERE customer_id=? AND vendor_id=? ORDER BY transaction_date DESC, id DESC",
        (cust["id"], vendor_id)
    ).fetchall()
    history = [{"type": t["transaction_type"], "amount": t["amount"],
                "description": t["description"], "date": t["transaction_date"],
                "due_date": t["due_date"], "void": bool(t["is_void"])} for t in txns]
    outstanding = _credit_outstanding(db_conn, cust["id"], vendor_id)
    return {"success": True, "customer_name": cust["customer_name"],
            "mobile": cust["mobile"], "history": history,
            "transaction_count": len(history), "outstanding_balance": outstanding}


def tool_get_total_outstanding(db_conn, vendor_id: int) -> dict:
    """Get total udhaar outstanding across all customers."""
    total = db_conn.execute("""
        SELECT COALESCE(
            SUM(CASE WHEN transaction_type='CREDIT'     AND is_void=0 THEN  amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='REPAYMENT'  AND is_void=0 THEN  amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='ADJUSTMENT' AND is_void=0 THEN  amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='REVERSAL'   AND is_void=0 THEN  amount ELSE 0 END)
        , 0) FROM credit_transactions WHERE vendor_id=?
    """, (vendor_id,)).fetchone()[0]
    num_customers = db_conn.execute(
        "SELECT COUNT(*) FROM credit_customers WHERE vendor_id=?", (vendor_id,)
    ).fetchone()[0]
    return {"success": True, "total_outstanding": round(total, 2),
            "total_customers": num_customers}


def tool_get_daily_credit_summary(db_conn, vendor_id: int) -> dict:
    """Show today's credit given and repayments collected."""
    today = date.today().isoformat()
    credit_today = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE vendor_id=? AND transaction_type='CREDIT' AND is_void=0 AND transaction_date LIKE ?",
        (vendor_id, today + "%")
    ).fetchone()[0]
    repaid_today = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE vendor_id=? AND transaction_type='REPAYMENT' AND is_void=0 AND transaction_date LIKE ?",
        (vendor_id, today + "%")
    ).fetchone()[0]
    txns_today = db_conn.execute(
        "SELECT ct.transaction_type, ct.amount, cc.customer_name, ct.description "
        "FROM credit_transactions ct JOIN credit_customers cc ON cc.id=ct.customer_id "
        "WHERE ct.vendor_id=? AND ct.is_void=0 AND ct.transaction_date LIKE ? ORDER BY ct.id DESC",
        (vendor_id, today + "%")
    ).fetchall()
    return {
        "success": True,
        "date": today,
        "credit_given_today": round(credit_today, 2),
        "repaid_today": round(repaid_today, 2),
        "transactions": [{"type": t["transaction_type"], "amount": t["amount"],
                          "customer": t["customer_name"], "desc": t["description"]} for t in txns_today],
        "count": len(txns_today),
    }


def tool_get_overdue_credits(db_conn, vendor_id: int) -> dict:
    """List customers with overdue (past due date) outstanding credit."""
    today = date.today().isoformat()
    rows = db_conn.execute("""
        SELECT cc.customer_name, cc.mobile, ct.amount, ct.due_date, ct.description
        FROM credit_transactions ct
        JOIN credit_customers cc ON cc.id=ct.customer_id
        WHERE ct.vendor_id=? AND ct.transaction_type='CREDIT' AND ct.is_void=0
          AND ct.due_date IS NOT NULL AND ct.due_date < ?
        ORDER BY ct.due_date ASC
    """, (vendor_id, today)).fetchall()
    overdue = [{"customer": r["customer_name"], "mobile": r["mobile"],
                "amount": r["amount"], "due_date": r["due_date"],
                "description": r["description"]} for r in rows]
    return {"success": True, "overdue": overdue, "count": len(overdue),
            "total_overdue_amount": round(sum(o["amount"] for o in overdue), 2)}


def tool_search_credit_customer(db_conn, vendor_id: int, query: str) -> dict:
    """Search for a credit customer by name or mobile."""
    if not query:
        return {"success": False, "error": "Search query dein."}
    rows = db_conn.execute(
        "SELECT id, customer_name, mobile, created_at FROM credit_customers "
        "WHERE vendor_id=? AND (LOWER(customer_name) LIKE ? OR mobile LIKE ?) LIMIT 15",
        (vendor_id, f"%{query.lower()}%", f"%{query}%")
    ).fetchall()
    results = []
    for r in rows:
        outstanding = _credit_outstanding(db_conn, r["id"], vendor_id)
        results.append({"customer_name": r["customer_name"], "mobile": r["mobile"],
                        "outstanding": outstanding, "id": r["id"]})
    return {"success": True, "results": results, "count": len(results)}


def tool_generate_credit_report(db_conn, vendor_id: int) -> dict:
    """Generate a comprehensive credit report."""
    total_result = tool_get_total_outstanding(db_conn, vendor_id)
    all_cust = tool_get_all_credit_customers(db_conn, vendor_id)
    daily = tool_get_daily_credit_summary(db_conn, vendor_id)
    overdue = tool_get_overdue_credits(db_conn, vendor_id)

    # Monthly stats
    this_month = datetime.now().strftime("%Y-%m")
    month_credit = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE vendor_id=? AND transaction_type='CREDIT' AND is_void=0 AND transaction_date LIKE ?",
        (vendor_id, this_month + "%")
    ).fetchone()[0]
    month_repaid = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM credit_transactions WHERE vendor_id=? AND transaction_type='REPAYMENT' AND is_void=0 AND transaction_date LIKE ?",
        (vendor_id, this_month + "%")
    ).fetchone()[0]

    top_debtors = sorted(
        [c for c in all_cust.get("customers", []) if c["outstanding"] > 0],
        key=lambda x: x["outstanding"], reverse=True
    )[:5]

    return {
        "success": True,
        "total_outstanding": total_result.get("total_outstanding", 0),
        "total_customers": total_result.get("total_customers", 0),
        "pending_customers": all_cust.get("pending_count", 0),
        "today_credit": daily.get("credit_given_today", 0),
        "today_repaid": daily.get("repaid_today", 0),
        "month_credit_given": round(month_credit, 2),
        "month_repaid": round(month_repaid, 2),
        "overdue_count": overdue.get("count", 0),
        "overdue_amount": overdue.get("total_overdue_amount", 0),
        "top_debtors": top_debtors,
    }


def tool_get_top_selling_products(db_conn, user_id: int, limit: int = 5) -> dict:
    """Return top-selling products by total quantity sold and revenue."""
    rows = db_conn.execute("""
        SELECT item_name,
               COALESCE(SUM(quantity), 0)                   AS total_qty,
               COALESCE(SUM(amount), 0)                     AS total_revenue,
               COUNT(*)                                     AS num_transactions
        FROM sales
        WHERE user_id=? AND item_name IS NOT NULL
        GROUP BY LOWER(item_name)
        ORDER BY total_qty DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()

    if not rows:
        return {"success": True, "products": [], "message": "Abhi tak koi sales record nahi hai."}

    products = [
        {
            "item":             r["item_name"],
            "total_qty_sold":   r["total_qty"],
            "total_revenue":    round(r["total_revenue"], 2),
            "num_transactions": r["num_transactions"],
        }
        for r in rows
    ]
    return {"success": True, "products": products, "top_product": products[0]["item"]}


def tool_get_analytics_insights(db_conn, user_id: int) -> dict:
    """
    Generate structured analytics data for the AI orchestrator.
    Covers sales trends (daily/weekly/monthly), top products,
    stock health, and udhaar summary.
    """
    from datetime import timedelta

    today       = date.today()
    this_week_start = (today - timedelta(days=today.weekday())).isoformat()
    this_month  = today.strftime("%Y-%m")
    last_month  = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    # Sales
    today_sales = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, today.isoformat() + "%")
    ).fetchone()[0]

    week_sales = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on >= ?",
        (user_id, this_week_start)
    ).fetchone()[0]

    month_sales = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, this_month + "%")
    ).fetchone()[0]

    last_month_sales = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=? AND sold_on LIKE ?",
        (user_id, last_month + "%")
    ).fetchone()[0]

    total_sales = db_conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sales WHERE user_id=?", (user_id,)
    ).fetchone()[0]

    total_transactions = db_conn.execute(
        "SELECT COUNT(*) FROM sales WHERE user_id=?", (user_id,)
    ).fetchone()[0]

    # Inventory health
    total_products = db_conn.execute(
        "SELECT COUNT(*) FROM inventory WHERE user_id=?", (user_id,)
    ).fetchone()[0]
    total_stock = db_conn.execute(
        "SELECT COALESCE(SUM(quantity),0) FROM inventory WHERE user_id=?", (user_id,)
    ).fetchone()[0]
    low_stock_count = db_conn.execute(
        "SELECT COUNT(*) FROM inventory WHERE user_id=? AND quantity<=5", (user_id,)
    ).fetchone()[0]
    out_of_stock_count = db_conn.execute(
        "SELECT COUNT(*) FROM inventory WHERE user_id=? AND quantity=0", (user_id,)
    ).fetchone()[0]
    stock_value = db_conn.execute(
        "SELECT COALESCE(SUM(quantity*price),0) FROM inventory WHERE user_id=?", (user_id,)
    ).fetchone()[0]

    # Top products
    top = tool_get_top_selling_products(db_conn, user_id, limit=3)

    # Udhaar
    udhaar_outstanding = db_conn.execute("""
        SELECT COALESCE(
            SUM(CASE WHEN transaction_type='CREDIT'    AND is_void=0 THEN  amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='REPAYMENT' AND is_void=0 THEN  amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='ADJUSTMENT' AND is_void=0 THEN amount ELSE 0 END) -
            SUM(CASE WHEN transaction_type='REVERSAL'  AND is_void=0 THEN  amount ELSE 0 END)
        , 0) FROM credit_transactions WHERE vendor_id=?
    """, (user_id,)).fetchone()[0]

    # Month-over-month comparison
    growth_pct = None
    if last_month_sales > 0:
        growth_pct = round(((month_sales - last_month_sales) / last_month_sales) * 100, 1)

    return {
        "success": True,
        "sales": {
            "today":               round(today_sales, 2),
            "this_week":           round(week_sales, 2),
            "this_month":          round(month_sales, 2),
            "last_month":          round(last_month_sales, 2),
            "all_time":            round(total_sales, 2),
            "total_transactions":  total_transactions,
            "mom_growth_pct":      growth_pct,
        },
        "inventory": {
            "total_products":      total_products,
            "total_stock_units":   total_stock,
            "low_stock_count":     low_stock_count,
            "out_of_stock_count":  out_of_stock_count,
            "stock_value":         round(stock_value, 2),
        },
        "top_products":           top.get("products", []),
        "udhaar_outstanding":     round(udhaar_outstanding, 2),
        "analysis_date":          today.isoformat(),
        "this_month":             this_month,
        "last_month":             last_month,
    }



