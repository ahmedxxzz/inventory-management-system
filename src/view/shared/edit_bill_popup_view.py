import customtkinter as ctk
from tkinter import ttk, messagebox
from datetime import datetime


class EditBillPopupView(ctk.CTkToplevel):
    """Popup form for editing a bill (purchase, sale, or return) with line items.

    The form adapts based on bill_type:
        'purchase' — factory purchase bill (has is_paid switch, no reason)
        'sale'     — customer sales bill   (has is_paid switch, no reason)
        'return'   — factory/customer return (has reason field, no is_paid)
    """

    def __init__(self, root, title, bill_type, bill_data, products_list=None):
        """
        Args:
            root: Parent widget.
            title: Window title.
            bill_type: 'purchase', 'sale', or 'return'.
            bill_data: dict with header fields + 'items' list.
            products_list: Optional list of product names for autocomplete.
        """
        super().__init__(root)
        self.title(title)
        self.geometry(f"950x650+{root.winfo_rootx() + 50}+{root.winfo_rooty() + 30}")
        self.grab_set()
        self.minsize(850, 550)

        self.bill_type = bill_type
        self.products_list = products_list or []

        self._build_ui(bill_data)

    def _build_ui(self, bill_data):
        main_font = ctk.CTkFont(family="Arial", size=13)
        bold_font = ctk.CTkFont(family="Arial", size=14, weight="bold")
        title_font = ctk.CTkFont(family="Arial", size=16, weight="bold")

        # ============ HEADER SECTION ============
        header_frame = ctk.CTkFrame(self)
        header_frame.pack(fill="x", padx=10, pady=(10, 5))

        # Date row
        date_row = ctk.CTkFrame(header_frame, fg_color="transparent")
        date_row.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(date_row, text=": التاريخ", font=bold_font).pack(
            side="right", padx=5
        )

        date_frame = ctk.CTkFrame(date_row, fg_color="transparent")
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
        if bill_data.get("date"):
            parts = bill_data["date"].split("-")
            if len(parts) == 3:
                self.year_menu.set(parts[0])
                self.month_menu.set(parts[1])
                self.day_menu.set(parts[2])

        # is_paid switch (for purchase / sale only)
        self.paid_switch = None
        if self.bill_type in ("purchase", "sale"):
            paid_row = ctk.CTkFrame(header_frame, fg_color="transparent")
            paid_row.pack(fill="x", padx=10, pady=5)
            self.paid_switch = ctk.CTkSwitch(
                paid_row,
                text="مدفوعة (نقدي)",
                font=main_font,
                onvalue=1,
                offvalue=0,
            )
            self.paid_switch.pack(side="right", padx=5)
            if bill_data.get("is_paid", 0) == 1:
                self.paid_switch.select()

        # Reason field (for return only)
        self.reason_entry = None
        if self.bill_type == "return":
            reason_row = ctk.CTkFrame(header_frame, fg_color="transparent")
            reason_row.pack(fill="x", padx=10, pady=5)
            ctk.CTkLabel(reason_row, text=": سبب المرتجع", font=bold_font).pack(
                side="right", padx=5
            )
            self.reason_entry = ctk.CTkEntry(
                reason_row, font=main_font, width=400, justify="right"
            )
            self.reason_entry.pack(side="right", padx=5)
            if bill_data.get("reason"):
                self.reason_entry.insert(0, bill_data["reason"])

        # ============ ITEMS TABLE ============
        table_frame = ctk.CTkFrame(self, corner_radius=5)
        table_frame.pack(fill="both", expand=True, padx=10, pady=5)
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Edit.Treeview",
            background="#2b2b2b",
            foreground="white",
            rowheight=25,
            fieldbackground="#2b2b2b",
        )
        style.map("Edit.Treeview", background=[("selected", "#1a6fa0")])
        style.configure(
            "Edit.Treeview.Heading",
            background="#565b5e",
            foreground="white",
            relief="flat",
            font=("Arial", 11, "bold"),
        )

        if self.bill_type == "return":
            self.tree_columns = (
                "item_id",
                "product_name",
                "quantity",
                "price",
                "total",
            )
            self.tree_headers = ["#", "المنتج", "الكمية", "السعر", "الإجمالي"]
        else:
            self.tree_columns = (
                "item_id",
                "product_name",
                "quantity",
                "price",
                "discount",
                "total",
            )
            self.tree_headers = ["#", "المنتج", "الكمية", "السعر", "الخصم", "الإجمالي"]

        self.items_tree = ttk.Treeview(
            table_frame,
            columns=self.tree_columns,
            show="headings",
            selectmode="browse",
            style="Edit.Treeview",
        )
        for i, col in enumerate(self.tree_columns):
            self.items_tree.heading(col, text=self.tree_headers[i], anchor="center")
            width = 50 if col == "item_id" else 120
            self.items_tree.column(col, anchor="center", width=width)
        # Hide the item_id column (used internally)
        self.items_tree.column("item_id", width=0, stretch=False)

        v_scroll = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.items_tree.yview
        )
        self.items_tree.configure(yscrollcommand=v_scroll.set)
        self.items_tree.grid(row=0, column=0, sticky="nsew")
        v_scroll.grid(row=0, column=1, sticky="ns")

        # ============ ITEM INPUT FIELDS ============
        input_frame = ctk.CTkFrame(self)
        input_frame.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(input_frame, text="المنتج:", font=main_font).grid(
            row=0, column=5, padx=3, pady=3
        )
        self.product_entry = ctk.CTkEntry(
            input_frame, font=main_font, width=160, justify="right"
        )
        self.product_entry.grid(row=0, column=4, padx=3, pady=3)

        ctk.CTkLabel(input_frame, text="الكمية:", font=main_font).grid(
            row=0, column=3, padx=3, pady=3
        )
        self.quantity_entry = ctk.CTkEntry(
            input_frame, font=main_font, width=70, justify="right"
        )
        self.quantity_entry.grid(row=0, column=2, padx=3, pady=3)

        ctk.CTkLabel(input_frame, text="السعر:", font=main_font).grid(
            row=0, column=1, padx=3, pady=3
        )
        self.price_entry = ctk.CTkEntry(
            input_frame, font=main_font, width=80, justify="right"
        )
        self.price_entry.grid(row=0, column=0, padx=3, pady=3)

        if self.bill_type != "return":
            ctk.CTkLabel(input_frame, text="الخصم:", font=main_font).grid(
                row=1, column=5, padx=3, pady=3
            )
            self.discount_entry = ctk.CTkEntry(
                input_frame, font=main_font, width=80, justify="right"
            )
            self.discount_entry.grid(row=1, column=4, padx=3, pady=3)
        else:
            self.discount_entry = None

        # Item action buttons
        btn_row = ctk.CTkFrame(input_frame, fg_color="transparent")
        btn_row.grid(row=1, column=0, columnspan=4, pady=5)

        self.add_item_btn = ctk.CTkButton(
            btn_row, text="إضافة", font=main_font, width=80, fg_color="#2196F3"
        )
        self.add_item_btn.pack(side="left", padx=5)

        self.update_item_btn = ctk.CTkButton(
            btn_row, text="تحديث", font=main_font, width=80, fg_color="#FF9800"
        )
        self.update_item_btn.pack(side="left", padx=5)

        self.delete_item_btn = ctk.CTkButton(
            btn_row, text="حذف", font=main_font, width=80, fg_color="#DC3545"
        )
        self.delete_item_btn.pack(side="left", padx=5)

        self.clear_sel_btn = ctk.CTkButton(
            btn_row, text="إلغاء التحديد", font=main_font, width=100, fg_color="gray"
        )
        self.clear_sel_btn.pack(side="left", padx=5)

        # ============ TOTAL + SAVE/CANCEL ============
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=10, pady=(5, 10))

        self.total_label = ctk.CTkLabel(
            footer, text="الإجمالي: 0.00", font=title_font, text_color="#FFD700"
        )
        self.total_label.pack(side="right", padx=20)

        self.save_btn = ctk.CTkButton(
            footer,
            text="حفظ التعديلات",
            font=bold_font,
            width=160,
            fg_color="green",
            hover_color="#228B22",
        )
        self.save_btn.pack(side="left", padx=10)

        self.cancel_btn = ctk.CTkButton(
            footer,
            text="إلغاء",
            font=bold_font,
            width=100,
            fg_color="#DC3545",
            hover_color="#C82333",
        )
        self.cancel_btn.pack(side="left", padx=10)

        self.bind("<Escape>", lambda e: self.cancel_btn.invoke())

    # -----------------------------------------------------------------
    # Treeview helpers
    # -----------------------------------------------------------------

    def add_item_to_table(self, item):
        """Adds a row to the items treeview. item must have 'id' key."""
        if self.bill_type == "return":
            total = round(item["quantity"] * item["price_at_return"], 2)
            self.items_tree.insert(
                "",
                "end",
                iid=item["id"],
                values=(
                    item["id"],
                    item["product_name"],
                    item["quantity"],
                    item["price_at_return"],
                    total,
                ),
            )
        else:
            total = round(item["quantity"] * (item["price"] - item["discount"]), 2)
            self.items_tree.insert(
                "",
                "end",
                iid=item["id"],
                values=(
                    item["id"],
                    item["product_name"],
                    item["quantity"],
                    item["price"],
                    item["discount"],
                    total,
                ),
            )

    def update_table_row(self, item_id, item):
        """Updates an existing row in the treeview."""
        if self.bill_type == "return":
            total = round(item["quantity"] * item["price_at_return"], 2)
            self.items_tree.item(
                item_id,
                values=(
                    item["id"],
                    item["product_name"],
                    item["quantity"],
                    item["price_at_return"],
                    total,
                ),
            )
        else:
            total = round(item["quantity"] * (item["price"] - item["discount"]), 2)
            self.items_tree.item(
                item_id,
                values=(
                    item["id"],
                    item["product_name"],
                    item["quantity"],
                    item["price"],
                    item["discount"],
                    total,
                ),
            )

    def delete_table_row(self, item_id):
        """Removes a row from the treeview."""
        if self.items_tree.exists(item_id):
            self.items_tree.delete(item_id)

    def get_selected_item_id(self):
        """Returns the iid of the currently selected treeview row, or None."""
        sel = self.items_tree.selection()
        return sel[0] if sel else None

    def populate_items(self, items):
        """Populates the treeview with existing items."""
        for item in items:
            self.add_item_to_table(item)

    def update_total_display(self, total):
        self.total_label.configure(text=f"الإجمالي: {total:.2f}")

    # -----------------------------------------------------------------
    # Input helpers
    # -----------------------------------------------------------------

    def get_item_inputs(self):
        """Returns the current input fields as a dict."""
        data = {
            "product_name": self.product_entry.get().strip(),
            "quantity": self.quantity_entry.get().strip(),
            "price": self.price_entry.get().strip(),
        }
        if self.discount_entry is not None:
            data["discount"] = self.discount_entry.get().strip()
        else:
            data["discount"] = "0"
        return data

    def populate_item_inputs(self, item):
        """Fills the input fields from an item dict (for editing a row)."""
        self.clear_item_inputs()
        self.product_entry.insert(0, item.get("product_name", ""))
        self.quantity_entry.insert(0, str(item.get("quantity", "")))
        if self.bill_type == "return":
            self.price_entry.insert(0, str(item.get("price_at_return", "")))
        else:
            self.price_entry.insert(0, str(item.get("price", "")))
            if self.discount_entry is not None:
                self.discount_entry.insert(0, str(item.get("discount", "0")))

    def clear_item_inputs(self):
        """Clears all item input fields."""
        self.product_entry.delete(0, "end")
        self.quantity_entry.delete(0, "end")
        self.price_entry.delete(0, "end")
        if self.discount_entry is not None:
            self.discount_entry.delete(0, "end")

    def get_date(self):
        return f"{self.year_menu.get()}-{self.month_menu.get()}-{self.day_menu.get()}"

    def get_is_paid(self):
        if self.paid_switch is not None:
            return self.paid_switch.get()
        return 0

    def get_reason(self):
        if self.reason_entry is not None:
            return self.reason_entry.get().strip()
        return None

    # -----------------------------------------------------------------
    # Message helpers
    # -----------------------------------------------------------------

    def show_error(self, title, msg):
        messagebox.showerror(title, msg, parent=self)

    def show_info(self, title, msg):
        messagebox.showinfo(title, msg, parent=self)

    def ask_yes_no(self, title, msg):
        return messagebox.askyesno(title, msg, parent=self)
