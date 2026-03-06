import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime


class EditPaymentPopupView(ctk.CTkToplevel):
    """Popup form for editing a payment (factory or customer).

    Shows: amount (editable), date (editable), wallet name (read-only).
    """

    def __init__(self, root, title, pay_data):
        """
        Args:
            root: Parent widget.
            title: Window title (e.g. "تعديل دفعة مصنع #12").
            pay_data: dict with keys:
                amount_paid, date (YYYY-MM-DD), wallet_name
        """
        super().__init__(root)
        self.title(title)
        self.geometry(f"420x280+{root.winfo_rootx() + 150}+{root.winfo_rooty() + 80}")
        self.grab_set()
        self.resizable(False, False)

        self._build_ui(pay_data)

    def _build_ui(self, pay_data):
        main_font = ctk.CTkFont(family="Arial", size=14)
        bold_font = ctk.CTkFont(family="Arial", size=14, weight="bold")

        # --- Wallet (read-only) ---
        row0 = ctk.CTkFrame(self, fg_color="transparent")
        row0.pack(fill="x", padx=20, pady=(20, 5))
        ctk.CTkLabel(row0, text=": الخزنة", font=bold_font).pack(side="right", padx=5)
        ctk.CTkLabel(
            row0, text=pay_data["wallet_name"], font=main_font, text_color="#AAAAAA"
        ).pack(side="right", padx=5)

        # --- Amount ---
        row1 = ctk.CTkFrame(self, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row1, text=": المبلغ", font=bold_font).pack(side="right", padx=5)
        self.amount_entry = ctk.CTkEntry(
            row1, font=main_font, width=200, justify="right"
        )
        self.amount_entry.pack(side="right", padx=5)
        self.amount_entry.insert(0, str(pay_data["amount_paid"]))

        # --- Date ---
        row2 = ctk.CTkFrame(self, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row2, text=": التاريخ", font=bold_font).pack(side="right", padx=5)

        date_frame = ctk.CTkFrame(row2, fg_color="transparent")
        date_frame.pack(side="right", padx=5)

        current_year = datetime.now().year
        years = [str(y) for y in range(current_year, current_year - 6, -1)]
        months = [f"{m:02d}" for m in range(1, 13)]
        days = [f"{d:02d}" for d in range(1, 32)]

        self.year_menu = ctk.CTkOptionMenu(
            date_frame, values=years, font=main_font, width=80
        )
        self.month_menu = ctk.CTkOptionMenu(
            date_frame, values=months, font=main_font, width=60
        )
        self.day_menu = ctk.CTkOptionMenu(
            date_frame, values=days, font=main_font, width=60
        )

        self.year_menu.pack(side="right", padx=2)
        self.month_menu.pack(side="right", padx=2)
        self.day_menu.pack(side="right", padx=2)

        # Pre-fill date
        if pay_data.get("date"):
            parts = pay_data["date"].split("-")
            if len(parts) == 3:
                self.year_menu.set(parts[0])
                self.month_menu.set(parts[1])
                self.day_menu.set(parts[2])

        # --- Buttons ---
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=25)

        self.save_btn = ctk.CTkButton(
            btn_frame,
            text="حفظ التعديلات",
            font=bold_font,
            width=140,
            fg_color="green",
            hover_color="#228B22",
        )
        self.save_btn.pack(side="left", padx=10)

        self.cancel_btn = ctk.CTkButton(
            btn_frame,
            text="إلغاء",
            font=bold_font,
            width=100,
            fg_color="#DC3545",
            hover_color="#C82333",
        )
        self.cancel_btn.pack(side="left", padx=10)

        # Keyboard bindings
        self.bind("<Return>", lambda e: self.save_btn.invoke())
        self.bind("<Escape>", lambda e: self.cancel_btn.invoke())

    # -----------------------------------------------------------------
    # Data helpers
    # -----------------------------------------------------------------

    def get_amount(self):
        """Returns the entered amount as float, or None if invalid."""
        try:
            val = float(self.amount_entry.get().strip())
            return val if val > 0 else None
        except (ValueError, TypeError):
            return None

    def get_date(self):
        """Returns the selected date as YYYY-MM-DD string."""
        return f"{self.year_menu.get()}-{self.month_menu.get()}-{self.day_menu.get()}"

    # -----------------------------------------------------------------
    # Message helpers
    # -----------------------------------------------------------------

    def show_error(self, title, msg):
        messagebox.showerror(title, msg, parent=self)

    def show_info(self, title, msg):
        messagebox.showinfo(title, msg, parent=self)

    def ask_yes_no(self, title, msg):
        return messagebox.askyesno(title, msg, parent=self)
