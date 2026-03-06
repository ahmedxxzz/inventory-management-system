from view.shared.edit_payment_popup_view import EditPaymentPopupView
from logger import get_logger

logger = get_logger(__name__)


class EditPaymentController:
    """Controller for editing a factory payment via popup."""

    def __init__(self, root, pay_data, model, on_save_callback=None):
        """
        Args:
            root: Parent widget.
            pay_data: dict from model.get_full_payment().
            model: The ShowDetailsPopupModel instance (with edit_payment method).
            on_save_callback: Called (no args) after a successful edit
                              so the parent can refresh its data.
        """
        self.model = model
        self.on_save_callback = on_save_callback
        self.pay_data = pay_data

        title = f"\u202Bتعديل دفعة مصنع #{pay_data['pay_id']}"
        self.view = EditPaymentPopupView(root, title, pay_data)

        self.view.save_btn.configure(command=self._on_save)
        self.view.cancel_btn.configure(command=self.view.destroy)

    def _on_save(self):
        new_amount = self.view.get_amount()
        if new_amount is None:
            self.view.show_error("خطأ في الإدخال", "يرجى إدخال مبلغ صحيح أكبر من صفر.")
            return

        new_date = self.view.get_date()

        # Check if anything actually changed
        if (
            new_amount == self.pay_data["amount_paid"]
            and new_date == self.pay_data["date"]
        ):
            self.view.show_info("تنبيه", "لم يتم إجراء أي تغيير.")
            self.view.destroy()
            return

        if not self.view.ask_yes_no(
            "تأكيد التعديل",
            "هل أنت متأكد من حفظ التعديلات؟\nسيتم إعادة حساب جميع الأرصدة المتأثرة.",
        ):
            return

        success, msg = self.model.edit_payment(new_amount, new_date)
        if success:
            self.view.show_info("نجاح", msg)
            self.view.destroy()
            if self.on_save_callback:
                self.on_save_callback()
        else:
            self.view.show_error("خطأ", msg)
