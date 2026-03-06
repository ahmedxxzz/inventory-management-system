from tkinter import messagebox
from view.Factory.show_details_popup_view import ShowDetailsPopupView
from model.Factory.show_details_popup_model import ShowDetailsPopupModel
from logger import get_logger

logger = get_logger(__name__)


class ShowDetailsPopupController:
    def __init__(
        self, root, operation_id, operation_type, db_conn, on_delete_callback=None
    ):
        """
        Args:
            root: Parent widget.
            operation_id: PK of the transaction.
            operation_type: Arabic label ('فاتورة شراء', 'دفعة', 'مرتجع').
            db_conn: Shared sqlite3 connection.
            on_delete_callback: Called (no args) after a successful delete
                                so the parent can refresh its data.
        """
        self.root = root
        self.operation_type = operation_type
        self.on_delete_callback = on_delete_callback
        self.view = ShowDetailsPopupView(self.root, operation_type)
        self.model = ShowDetailsPopupModel(operation_id, db_conn)

        self.db_conn = db_conn
        self.show_details(operation_type)
        self.view.delete_btn.configure(command=self._on_delete)
        self.view.edit_btn.configure(command=self._on_edit)

    # -----------------------------------------------------------------
    # Display
    # -----------------------------------------------------------------
    def show_details(self, operation_type):
        if operation_type == "فاتورة شراء":
            self.view.populate_treeview(self.model.get_buy_details())
        elif operation_type == "دفعة":
            self.view.populate_treeview(self.model.get_pay_details())
        elif operation_type == "مرتجع":
            self.view.populate_treeview(self.model.get_return_details())

    # -----------------------------------------------------------------
    # Delete
    # -----------------------------------------------------------------
    def _on_delete(self):
        """Asks for confirmation then delegates to the appropriate model method."""
        confirm = messagebox.askyesno(
            "تأكيد الحذف",
            "هل أنت متأكد من حذف هذه المعاملة؟\n"
            "سيتم إعادة حساب جميع الأرصدة المتأثرة.",
            parent=self.view,
        )
        if not confirm:
            return

        if self.operation_type == "فاتورة شراء":
            success, msg = self.model.delete_purchase_bill()
        elif self.operation_type == "دفعة":
            success, msg = self.model.delete_payment()
        elif self.operation_type == "مرتجع":
            success, msg = self.model.delete_return()
        else:
            return

        if success:
            messagebox.showinfo("نجاح", msg, parent=self.view)
            self.view.destroy()
            if self.on_delete_callback:
                self.on_delete_callback()
        else:
            messagebox.showerror("خطأ", msg, parent=self.view)

    # -----------------------------------------------------------------
    # Edit
    # -----------------------------------------------------------------
    def _on_edit(self):
        """Fetches full transaction data, closes this popup, opens edit controller."""
        try:
            if self.operation_type == "فاتورة شراء":
                data = self.model.get_full_purchase_bill()
                if not data:
                    messagebox.showerror(
                        "خطأ", "لم يتم العثور على بيانات الفاتورة.", parent=self.view
                    )
                    return
                self.view.destroy()
                from controller.Factory.edit_purchase_controller import (
                    EditPurchaseController,
                )

                EditPurchaseController(
                    self.root, data, self.model, self.db_conn, self.on_delete_callback
                )

            elif self.operation_type == "دفعة":
                data = self.model.get_full_payment()
                if not data:
                    messagebox.showerror(
                        "خطأ", "لم يتم العثور على بيانات الدفعة.", parent=self.view
                    )
                    return
                self.view.destroy()
                from controller.Factory.edit_payment_controller import (
                    EditPaymentController,
                )

                EditPaymentController(
                    self.root, data, self.model, self.on_delete_callback
                )

            elif self.operation_type == "مرتجع":
                data = self.model.get_full_return()
                if not data:
                    messagebox.showerror(
                        "خطأ", "لم يتم العثور على بيانات المرتجع.", parent=self.view
                    )
                    return
                self.view.destroy()
                from controller.Factory.edit_return_controller import (
                    EditReturnController,
                )

                EditReturnController(
                    self.root, data, self.model, self.db_conn, self.on_delete_callback
                )

        except Exception as e:
            logger.error(f"Error opening edit dialog: {e}")
            messagebox.showerror(
                "خطأ", f"حدث خطأ أثناء فتح نافذة التعديل:\n{e}", parent=self.view
            )
