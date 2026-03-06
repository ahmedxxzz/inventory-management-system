import uuid
from view.shared.edit_bill_popup_view import EditBillPopupView
from logger import get_logger

logger = get_logger(__name__)


class EditReturnController:
    """Controller for editing a customer return via popup."""

    def __init__(self, root, return_data, model, db_conn, on_save_callback=None):
        """
        Args:
            root: Parent widget.
            return_data: dict from model.get_full_return().
            model: The ShowDetailsPopupModel instance.
            db_conn: Database connection (for product lookups).
            on_save_callback: Called (no args) after a successful edit.
        """
        self.model = model
        self.db_conn = db_conn
        self.on_save_callback = on_save_callback
        self.return_data = return_data

        self.current_items = []
        self.total_amount = 0.0
        self.selected_item_id = None

        title = f"\u202Bتعديل مرتجع مكتب #{return_data['return_id']}"
        self.view = EditBillPopupView(root, title, "return", return_data)

        self._bind_events()
        self._load_existing_items(return_data.get("items", []))

    def _bind_events(self):
        self.view.save_btn.configure(command=self._on_save)
        self.view.cancel_btn.configure(command=self._on_cancel)
        self.view.add_item_btn.configure(command=self._on_add_item)
        self.view.update_item_btn.configure(command=self._on_update_item)
        self.view.delete_item_btn.configure(command=self._on_delete_item)
        self.view.clear_sel_btn.configure(command=self._on_clear_selection)
        self.view.items_tree.bind("<<TreeviewSelect>>", self._on_row_select)

    def _load_existing_items(self, items):
        for item in items:
            internal_item = {
                "id": str(uuid.uuid4()),
                "product_id": item["product_id"],
                "product_name": item["product_name"],
                "quantity": item["quantity"],
                "price_at_return": item["price_at_return"],
            }
            self.current_items.append(internal_item)
            self.view.add_item_to_table(internal_item)
            self.total_amount += round(item["quantity"] * item["price_at_return"], 2)
        self.view.update_total_display(self.total_amount)

    # -----------------------------------------------------------------
    # Item CRUD
    # -----------------------------------------------------------------

    def _validate_item_inputs(self):
        data = self.view.get_item_inputs()
        if not all([data["product_name"], data["quantity"], data["price"]]):
            self.view.show_error(
                "خطأ في الإدخال", "يرجى ملء حقول المنتج والكمية والسعر."
            )
            return None
        try:
            quantity = int(data["quantity"])
            price = float(data["price"])
            if quantity <= 0 or price <= 0:
                raise ValueError()
        except ValueError:
            self.view.show_error(
                "خطأ في الإدخال", "الكمية والسعر يجب أن تكون أرقاماً موجبة."
            )
            return None

        cursor = self.db_conn.cursor()
        cursor.execute(
            "SELECT product_id, distributor_id FROM Product WHERE name = ?",
            (data["product_name"],),
        )
        result = cursor.fetchone()
        if not result:
            self.view.show_error("خطأ", f"المنتج '{data['product_name']}' غير موجود.")
            return None

        product_id, prod_dist_id = result
        if prod_dist_id != self.return_data.get("distributor_id"):
            self.view.show_error(
                "خطأ",
                f"المنتج '{data['product_name']}' لا ينتمي لنفس الموزع الخاص بالمرتجع.",
            )
            return None

        return {
            "product_id": product_id,
            "product_name": data["product_name"],
            "quantity": quantity,
            "price_at_return": price,
        }

    def _on_add_item(self):
        validated = self._validate_item_inputs()
        if not validated:
            return
        item = {**validated, "id": str(uuid.uuid4())}
        line_total = round(item["quantity"] * item["price_at_return"], 2)
        self.current_items.append(item)
        self.total_amount += line_total
        self.view.add_item_to_table(item)
        self.view.update_total_display(self.total_amount)
        self.view.clear_item_inputs()

    def _on_update_item(self):
        if not self.selected_item_id:
            return
        validated = self._validate_item_inputs()
        if not validated:
            return
        old_item = next(
            (i for i in self.current_items if i["id"] == self.selected_item_id), None
        )
        if old_item:
            old_total = round(old_item["quantity"] * old_item["price_at_return"], 2)
            self.total_amount -= old_total
            self.current_items.remove(old_item)
        updated = {**validated, "id": self.selected_item_id}
        new_total = round(updated["quantity"] * updated["price_at_return"], 2)
        self.current_items.append(updated)
        self.total_amount += new_total
        self.view.update_table_row(self.selected_item_id, updated)
        self.view.update_total_display(self.total_amount)
        self._on_clear_selection()

    def _on_delete_item(self):
        if not self.selected_item_id:
            return
        item = next(
            (i for i in self.current_items if i["id"] == self.selected_item_id), None
        )
        if item:
            line_total = round(item["quantity"] * item["price_at_return"], 2)
            self.total_amount -= line_total
            self.current_items.remove(item)
            self.view.delete_table_row(self.selected_item_id)
            self.view.update_total_display(self.total_amount)
            self._on_clear_selection()

    def _on_row_select(self, event=None):
        sel_id = self.view.get_selected_item_id()
        if not sel_id:
            return
        self.selected_item_id = sel_id
        item = next((i for i in self.current_items if i["id"] == sel_id), None)
        if item:
            self.view.populate_item_inputs(item)

    def _on_clear_selection(self):
        self.selected_item_id = None
        self.view.items_tree.selection_remove(self.view.items_tree.selection())
        self.view.clear_item_inputs()

    # -----------------------------------------------------------------
    # Save / Cancel
    # -----------------------------------------------------------------

    def _on_cancel(self):
        self.view.destroy()

    def _on_save(self):
        if not self.current_items:
            self.view.show_error(
                "مرتجع فارغ", "يجب أن يحتوي المرتجع على صنف واحد على الأقل."
            )
            return

        if not self.view.ask_yes_no(
            "تأكيد التعديل",
            "هل أنت متأكد من حفظ التعديلات؟\nسيتم إعادة حساب جميع الأرصدة والمخزون المتأثر.",
        ):
            return

        updated_data = {
            "date": self.view.get_date(),
            "total_amount": round(self.total_amount, 2),
            "reason": self.view.get_reason(),
            "items": [
                {
                    "product_id": item["product_id"],
                    "quantity": item["quantity"],
                    "price_at_return": item["price_at_return"],
                }
                for item in self.current_items
            ],
        }

        success, msg = self.model.edit_return(updated_data)
        if success:
            self.view.show_info("نجاح", msg)
            self.view.destroy()
            if self.on_save_callback:
                self.on_save_callback()
        else:
            self.view.show_error("خطأ", msg)
