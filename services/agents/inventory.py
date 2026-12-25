from datetime import datetime
import math

from services.agent import (
    tool_get_inventory,
    tool_get_low_stock,
    tool_get_product_details,
    tool_add_product,
    tool_update_stock,
    tool_delete_product,
)
from services.agents.base import BaseAgent


class InventoryAgent(BaseAgent):
    name = "inventory"
    system_instruction = "Manage inventory only; never modify sales or udhaar records."
    allowed_tools = frozenset({
        "get_inventory", "get_low_stock", "get_product_details",
        "add_product", "update_stock", "delete_product",
        "update_inventory_item", "delete_inventory_item",
        "create_inventory_record", "find_inventory_for_sale",
        "deduct_stock_for_sale",
    })
    MUTATING = frozenset({
        "add_product", "update_stock", "delete_product",
        "update_inventory_item", "delete_inventory_item",
        "create_inventory_record", "deduct_stock_for_sale",
    })

    def execute(self, db_conn, vendor_id: int, tool_name: str, params: dict) -> dict:
        vendor_id = self.validate_vendor(vendor_id)
        self.validate_tool(tool_name)
        item = str(params.get("item_name") or "").strip()
        qty = params.get("quantity")
        price = params.get("price_per_unit") if params.get("price_per_unit") is not None else params.get("price")
        purchase_price = params.get("purchase_price")

        if any(isinstance(value, bool) for value in (qty, price, purchase_price)):
            return {"success": False, "error": "Quantity aur prices valid numbers hone chahiye."}
        try:
            if qty is not None and not float(qty).is_integer():
                return {"success": False, "error": "Quantity whole number honi chahiye."}
            qty = int(qty) if qty is not None else None
            price = float(price) if price is not None else None
            purchase_price = float(purchase_price) if purchase_price is not None else None
        except (TypeError, ValueError):
            return {"success": False, "error": "Quantity ya price valid number nahi hai."}
        if any(
            value is not None and not math.isfinite(value)
            for value in (price, purchase_price)
        ):
            return {"success": False, "error": "Prices finite valid numbers hone chahiye."}

        if tool_name == "get_inventory":
            return tool_get_inventory(db_conn, vendor_id)
        if tool_name == "get_low_stock":
            return tool_get_low_stock(db_conn, vendor_id)
        if tool_name == "get_product_details":
            return tool_get_product_details(db_conn, vendor_id, item)
        if tool_name == "add_product":
            if not item or qty is None or price is None:
                return {"success": False, "error": "Product, quantity aur price sab zaroori hain."}
            return tool_add_product(
                db_conn, vendor_id, item, qty, price, purchase_price or 0,
            )
        if tool_name == "create_inventory_record":
            if (not item or qty is None or price is None or qty < 0 or price < 0
                    or (purchase_price is not None and purchase_price < 0)):
                return {"success": False, "error": "Valid product, quantity aur price zaroori hain."}
            cursor = db_conn.execute(
                "INSERT INTO inventory(user_id,item,quantity,price,purchase_price,updated) "
                "VALUES(?,?,?,?,?,?)",
                (vendor_id, item, qty, price, purchase_price or 0,
                 datetime.now().isoformat(timespec="seconds")),
            )
            db_conn.commit()
            return {"success": True, "item_id": cursor.lastrowid}
        if tool_name == "update_stock":
            if not item or qty is None:
                return {"success": False, "error": "Product aur naya quantity zaroori hain."}
            return tool_update_stock(db_conn, vendor_id, item, qty)
        if tool_name == "delete_product":
            if not item:
                return {"success": False, "error": "Delete karne ke liye product ka naam zaroori hai."}
            return tool_delete_product(db_conn, vendor_id, item)
        if tool_name == "update_inventory_item":
            item_id = params.get("item_id")
            if (isinstance(item_id, bool) or not isinstance(item_id, int)
                    or qty is None or price is None or qty < 0 or price < 0
                    or (purchase_price is not None and purchase_price < 0)):
                return {"success": False, "error": "Valid item, quantity aur price zaroori hain."}
            cursor = db_conn.execute(
                "UPDATE inventory SET quantity=?,price=?,"
                "purchase_price=COALESCE(?,purchase_price),updated=? "
                "WHERE id=? AND user_id=?",
                (qty, price, purchase_price,
                 datetime.now().isoformat(timespec="seconds"), item_id, vendor_id),
            )
            db_conn.commit()
            return {"success": cursor.rowcount == 1,
                    "message": "Stock updated." if cursor.rowcount == 1 else "Item nahi mila."}
        if tool_name == "delete_inventory_item":
            item_id = params.get("item_id")
            if isinstance(item_id, bool) or not isinstance(item_id, int):
                return {"success": False, "error": "Valid item ID zaroori hai."}
            cursor = db_conn.execute(
                "DELETE FROM inventory WHERE id=? AND user_id=?",
                (item_id, vendor_id),
            )
            db_conn.commit()
            return {"success": cursor.rowcount == 1,
                    "message": "Item delete ho gaya." if cursor.rowcount == 1 else "Item nahi mila."}
        if tool_name == "deduct_stock_for_sale":
            item_id = params.get("item_id")
            sale_id = params.get("sale_id")
            if (isinstance(item_id, bool) or not isinstance(item_id, int)
                    or isinstance(sale_id, bool) or not isinstance(sale_id, int)
                    or qty is None or qty <= 0):
                return {"success": False, "error": "Valid item aur sold quantity zaroori hain."}
            verified_sale = db_conn.execute(
                "SELECT id FROM sales WHERE id=? AND user_id=? AND item_id=? AND quantity=?",
                (sale_id, vendor_id, item_id, qty),
            ).fetchone()
            if not verified_sale:
                return {"success": False, "error": "Sales Agent se verified sale nahi mili."}
            cursor = db_conn.execute(
                "UPDATE inventory SET quantity=quantity-?,updated=? "
                "WHERE id=? AND user_id=? AND quantity>=?",
                (qty, datetime.now().isoformat(timespec="seconds"),
                 item_id, vendor_id, qty),
            )
            if cursor.rowcount != 1:
                return {"success": False, "error": "Stock unavailable or changed during sale."}
            row = db_conn.execute(
                "SELECT quantity FROM inventory WHERE id=? AND user_id=?",
                (item_id, vendor_id),
            ).fetchone()
            return {"success": True, "remaining_stock": row["quantity"]}
        if tool_name == "find_inventory_for_sale":
            if not item:
                return {"success": False, "error": "Product ka naam zaroori hai."}
            row = db_conn.execute(
                "SELECT id,item,quantity,purchase_price FROM inventory "
                "WHERE user_id=? AND LOWER(item) LIKE ? ORDER BY id LIMIT 1",
                (vendor_id, f"%{item.lower()}%"),
            ).fetchone()
            return {"success": True, "found": bool(row),
                    "item": dict(row) if row else None}
        return {"success": False, "error": "Unsupported inventory operation."}

