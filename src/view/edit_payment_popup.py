"""
Reusable modal popup for editing a payment record (factory or customer).
Returns a dict with new values, or None if cancelled.
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime


class EditPaymentPopup(ctk.CTkToplevel):
    """Modal dialog for editing a single payment's amount, date, and wallet."""

    def __init__(self, parent, current_data, wallets):
        """
        Args:
            parent: Parent widget.
            current_data: dict  ``{'amount', 'date', 'wallet_id', 'wallet_name'}``
            wallets: list of ``(wallet_id, name, current_balance)`` tuples.
        """
        super().__init__(parent)
        self.title("تعديل الدفعة")
        self.geometry(
            f"420x330+{parent.winfo_rootx() + 150}+{parent.winfo_rooty() + 60}"
        )
        self.grab_set()
        self.resizable(False, False)

        self.result = None
        self._wallet_map = {}  # display_text → wallet_id
        self._current_wallet_display = ""

        self._build(current_data, wallets)

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda e: self._on_cancel())
        self.bind("<Return>", lambda e: self._on_save())

    # ------------------------------------------------------------------ build
    def _build(self, data, wallets):
        pad = {"padx": 10}

        # --- Amount ---
        ctk.CTkLabel(self, text="المبلغ:", font=("Arial", 14, "bold")).pack(
            pady=(20, 5)
        )
        self.amount_entry = ctk.CTkEntry(
            self, justify="right", font=("Arial", 14), width=260
        )
        self.amount_entry.insert(0, f"{data['amount']:.2f}")
        self.amount_entry.pack(pady=5)

        # --- Date ---
        ctk.CTkLabel(self, text="التاريخ:", font=("Arial", 14, "bold")).pack(
            pady=(12, 5)
        )
        date_frame = ctk.CTkFrame(self, fg_color="transparent")
        date_frame.pack(pady=5)

        parts = data["date"].split("-")
        cur_year = datetime.now().year
        years = [str(y) for y in range(cur_year, cur_year - 6, -1)]
        months = [f"{m:02d}" for m in range(1, 13)]
        days = [f"{d:02d}" for d in range(1, 32)]

        self.year_om = ctk.CTkOptionMenu(date_frame, values=years, width=80)
        self.month_om = ctk.CTkOptionMenu(date_frame, values=months, width=60)
        self.day_om = ctk.CTkOptionMenu(date_frame, values=days, width=60)
        if len(parts) == 3:
            self.year_om.set(parts[0])
            self.month_om.set(parts[1])
            self.day_om.set(parts[2])

        self.year_om.pack(side="left", padx=2)
        self.month_om.pack(side="left", padx=2)
        self.day_om.pack(side="left", padx=2)

        # --- Wallet ---
        ctk.CTkLabel(self, text="الخزنة:", font=("Arial", 14, "bold")).pack(
            pady=(12, 5)
        )
        wallet_names = []
        for wid, wname, wbal in wallets:
            display = f"{wname}  ({wbal:.2f})"
            self._wallet_map[display] = wid
            wallet_names.append(display)
            if wid == data["wallet_id"]:
                self._current_wallet_display = display

        self.wallet_cb = ctk.CTkComboBox(
            self, values=wallet_names, width=260, justify="right"
        )
        if self._current_wallet_display:
            self.wallet_cb.set(self._current_wallet_display)
        self.wallet_cb.pack(pady=5)

        # --- Buttons ---
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=18)
        ctk.CTkButton(
            btn_frame,
            text="حفظ",
            fg_color="green",
            width=100,
            font=("Arial", 14, "bold"),
            command=self._on_save,
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            btn_frame,
            text="إلغاء",
            fg_color="red",
            width=100,
            font=("Arial", 14, "bold"),
            command=self._on_cancel,
        ).pack(side="left", padx=10)

    # -------------------------------------------------------------- actions
    def _on_save(self):
        try:
            amount = round(float(self.amount_entry.get().strip()), 2)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            messagebox.showerror("خطأ", "المبلغ يجب أن يكون رقماً موجباً.", parent=self)
            return

        date_str = f"{self.year_om.get()}-{self.month_om.get()}-{self.day_om.get()}"
        wallet_id = self._wallet_map.get(self.wallet_cb.get())
        if wallet_id is None:
            messagebox.showerror("خطأ", "يرجى اختيار خزنة صحيحة.", parent=self)
            return

        self.result = {"amount": amount, "date": date_str, "wallet_id": wallet_id}
        self.destroy()

    def _on_cancel(self):
        self.result = None
        self.destroy()

    def get_result(self):
        """Blocks until the popup is closed. Returns dict or None."""
        self.wait_window()
        return self.result
