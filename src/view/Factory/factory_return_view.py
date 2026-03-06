import customtkinter as ctk
from tkinter import ttk, messagebox
from datetime import date


class FactoryReturnView(ctk.CTkFrame):
    def __init__(self, root):
        super().__init__(root)
        self.pack(fill="both", padx=10, pady=10, expand=True)
        self.configure(fg_color="transparent")

        self.main_font = ctk.CTkFont(family="Arial", size=14)
        self.bold_font = ctk.CTkFont(family="Arial", size=14, weight="bold")
        self.title_font = ctk.CTkFont(family="Arial", size=20, weight="bold")

        title_label = ctk.CTkLabel(
            self, text="تسجيل مرتجع إلى مصنع", font=self.title_font
        )
        title_label.pack(pady=10)

        # --- Top Frame (Factory, Date, Reason) using Grid ---
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=20, pady=5)
        top_frame.grid_columnconfigure(0, weight=1)
        top_frame.grid_columnconfigure(1, weight=0)

        # Factory Row
        ctk.CTkLabel(top_frame, text=":المصنع", font=self.main_font).grid(
            row=0, column=1, padx=10, pady=10, sticky="e"
        )
        self.factory_combobox = ctk.CTkComboBox(
            top_frame,
            values=[],
            state="readonly",
            justify="right",
            font=self.main_font,
            width=150,
        )
        self.factory_combobox.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        # Date Row
        ctk.CTkLabel(top_frame, text=":التاريخ", font=self.main_font).grid(
            row=1, column=1, padx=10, pady=10, sticky="e"
        )
        date_inner_frame = ctk.CTkFrame(top_frame, fg_color="transparent")
        date_inner_frame.grid(row=1, column=0, padx=10, pady=10, sticky="e")
        year_list = [
            str(y) for y in range(date.today().year - 5, date.today().year + 1)
        ]
        self.year_menu = ctk.CTkOptionMenu(
            date_inner_frame, values=year_list, font=self.main_font
        )
        self.month_menu = ctk.CTkOptionMenu(
            date_inner_frame, values=[str(m) for m in range(1, 13)], font=self.main_font
        )
        self.day_menu = ctk.CTkOptionMenu(
            date_inner_frame, values=[str(d) for d in range(1, 32)], font=self.main_font
        )
        self.year_menu.pack(side="right", padx=2)
        self.month_menu.pack(side="right", padx=2)
        self.day_menu.pack(side="right", padx=2)

        # Reason Row
        ctk.CTkLabel(top_frame, text=":سبب الاسترجاع", font=self.main_font).grid(
            row=2, column=1, padx=10, pady=10, sticky="e"
        )
        self.reason_entry = ctk.CTkEntry(
            top_frame,
            placeholder_text="اكتب سبب الاسترجاع (اختياري)...",
            justify="right",
            font=self.main_font,
        )
        self.reason_entry.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

        # --- Add Item Frame using Grid ---
        add_item_frame = ctk.CTkFrame(self)
        add_item_frame.pack(fill="x", padx=20, pady=10)
        add_item_frame.grid_columnconfigure(0, weight=1)
        add_item_frame.grid_columnconfigure(1, weight=0)

        ctk.CTkLabel(
            add_item_frame, text="إضافة صنف للمرتجع", font=self.bold_font
        ).grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 5))

        # Product Row
        ctk.CTkLabel(add_item_frame, text=":الصنف", font=self.main_font).grid(
            row=1, column=1, padx=10, pady=5, sticky="e"
        )
        self.product_entry = ctk.CTkEntry(
            add_item_frame,
            placeholder_text="اكتب اسم الصنف...",
            justify="right",
            font=self.main_font,
        )
        self.product_entry.grid(row=1, column=0, padx=10, pady=5, sticky="ew")

        # Quantity Row
        ctk.CTkLabel(add_item_frame, text=":الكمية", font=self.main_font).grid(
            row=2, column=1, padx=10, pady=5, sticky="e"
        )
        self.quantity_entry = ctk.CTkEntry(
            add_item_frame, justify="center", font=self.main_font
        )
        self.quantity_entry.grid(row=2, column=0, padx=10, pady=5, sticky="ew")

        # Price Row
        ctk.CTkLabel(add_item_frame, text=":السعر", font=self.main_font).grid(
            row=3, column=1, padx=10, pady=5, sticky="e"
        )
        self.price_entry = ctk.CTkEntry(
            add_item_frame, justify="center", font=self.main_font
        )
        self.price_entry.grid(row=3, column=0, padx=10, pady=5, sticky="ew")

        # Add Button
        self.add_item_button = ctk.CTkButton(
            add_item_frame, text="إضافة صنف", font=self.bold_font, width=150
        )
        self.add_item_button.grid(row=4, column=0, columnspan=2, pady=10)

        # --- Items Table (TreeView) ---
        table_frame = ctk.CTkFrame(self)
        table_frame.pack(fill="both", expand=True, padx=20, pady=5)

        self.tree = ttk.Treeview(
            table_frame,
            columns=("total", "price", "quantity", "product", "index"),
            show="headings",
        )
        self.tree.heading("index", text="#", anchor="center")
        self.tree.heading("product", text="الصنف", anchor="center")
        self.tree.heading("quantity", text="الكمية", anchor="center")
        self.tree.heading("price", text="سعر القطعة", anchor="center")
        self.tree.heading("total", text="الإجمالي", anchor="center")

        self.tree.column("index", anchor="center", width=20)
        self.tree.column("product", anchor="center", width=250)
        self.tree.column("quantity", anchor="center", width=100)
        self.tree.column("price", anchor="center", width=100)
        self.tree.column("total", anchor="center", width=100)

        self.tree.pack(side="right", fill="both", expand=True)

        # --- Bottom Frame (Delete Button & Total) ---
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(fill="x", padx=20, pady=10)
        self.remove_item_button = ctk.CTkButton(
            bottom_frame, text="حذف الصنف المحدد", fg_color="red", font=self.bold_font
        )
        self.remove_item_button.pack(side="right", padx=10)
        self.total_value_label = ctk.CTkLabel(
            bottom_frame, text="إجمالي قيمة المرتجع: 0.00", font=self.bold_font
        )
        self.total_value_label.pack(side="left", padx=10)

        # --- Action Buttons (Save & Clear) ---
        action_buttons_frame = ctk.CTkFrame(self, fg_color="transparent")
        action_buttons_frame.pack(pady=10)
        self.save_button = ctk.CTkButton(
            action_buttons_frame, text="حفظ المرتجع", width=150, font=self.bold_font
        )
        self.save_button.pack(side="right", padx=10)
        self.clear_button = ctk.CTkButton(
            action_buttons_frame, text="إلغاء", fg_color="gray", font=self.bold_font
        )
        self.clear_button.pack(side="left", padx=10)

    # --- Dialog Methods (MVC: UI dialogs belong in the View) ---
    def show_error(self, title, message):
        messagebox.showerror(title, message)

    def show_info(self, title, message):
        messagebox.showinfo(title, message)

    def show_warning(self, title, message):
        messagebox.showwarning(title, message)

    def show_confirmation(self, title, message):
        return messagebox.askyesno(title, message)
