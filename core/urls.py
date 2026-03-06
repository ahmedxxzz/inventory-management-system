"""URL configuration for the core application."""

from django.urls import path

from core.views.customer_views import (
    api_customer_balance,
    customer_account_add,
    customer_account_detail,
    customer_edit_name,
    customer_module,
    customer_save_payment,
    customer_save_return,
    customer_save_sales,
    customer_select_distributor,
    customer_transaction_delete,
    customer_transaction_detail,
    customer_transaction_edit,
)
from core.views.dashboard import dashboard
from core.views.distributor_views import (
    api_distributor_list,
    distributor_add,
    distributor_delete,
    distributor_edit,
    distributor_list,
)
from core.views.extra_costs_views import cost_add, cost_list
from core.views.factory_views import (
    api_factory_balance,
    api_product_search,
    factory_account_add,
    factory_account_detail,
    factory_edit_name,
    factory_module,
    factory_save_payment,
    factory_save_purchase,
    factory_save_return,
    factory_transaction_delete,
    factory_transaction_detail,
    factory_transaction_edit,
)
from core.views.inventory_views import inventory_module
from core.views.notification_views import notification_list, notification_mark_seen
from core.views.password_views import password_gate
from core.views.report_views import (
    customer_payment_pdf,
    customer_return_pdf,
    customer_sales_pdf,
    customer_statement_pdf,
    factory_payment_pdf,
    factory_purchase_pdf,
    factory_return_pdf,
    factory_statement_pdf,
)
from core.views.wallet_views import (
    api_wallet_list,
    wallet_add,
    wallet_delete,
    wallet_edit,
    wallet_list,
)

app_name = "core"

urlpatterns = [
    # ── Dashboard ────────────────────────────────────────────────────
    path("", dashboard, name="dashboard"),
    # ── Password Gate ────────────────────────────────────────────────
    path("password/", password_gate, name="password_gate"),
    # ── Distributors ─────────────────────────────────────────────────
    path("distributors/", distributor_list, name="distributor_list"),
    path("distributors/add/", distributor_add, name="distributor_add"),
    path("distributors/<int:pk>/edit/", distributor_edit, name="distributor_edit"),
    path("distributors/<int:pk>/delete/", distributor_delete, name="distributor_delete"),
    path("api/distributors/", api_distributor_list, name="api_distributor_list"),
    # ── Wallets ──────────────────────────────────────────────────────
    path("wallets/", wallet_list, name="wallet_list"),
    path("wallets/add/", wallet_add, name="wallet_add"),
    path("wallets/<int:pk>/edit/", wallet_edit, name="wallet_edit"),
    path("wallets/<int:pk>/delete/", wallet_delete, name="wallet_delete"),
    path("api/wallets/", api_wallet_list, name="api_wallet_list"),
    # ── Extra Costs ──────────────────────────────────────────────────
    path("costs/", cost_list, name="cost_list"),
    path("costs/add/", cost_add, name="cost_add"),
    # ── Notifications ────────────────────────────────────────────────
    path("notifications/", notification_list, name="notification_list"),
    path("notifications/mark-seen/", notification_mark_seen, name="notification_mark_seen"),
    # ── Factory: Module ──────────────────────────────────────────────
    path("factory/", factory_module, name="factory_module"),
    path("factory/save-purchase/", factory_save_purchase, name="factory_save_purchase"),
    path("factory/save-payment/", factory_save_payment, name="factory_save_payment"),
    path("factory/save-return/", factory_save_return, name="factory_save_return"),
    # ── Factory: Accounts ────────────────────────────────────────────
    path("factory/accounts/add/", factory_account_add, name="factory_account_add"),
    path("factory/accounts/<int:pk>/", factory_account_detail, name="factory_account_detail"),
    path("factory/accounts/<int:pk>/edit-name/", factory_edit_name, name="factory_edit_name"),
    # ── Factory: Transaction Detail / Edit / Delete ──────────────────
    path("factory/transaction/<str:txn_type>/<int:pk>/", factory_transaction_detail, name="factory_transaction_detail"),
    path("factory/transaction/<str:txn_type>/<int:pk>/edit/", factory_transaction_edit, name="factory_transaction_edit"),
    path("factory/transaction/<str:txn_type>/<int:pk>/delete/", factory_transaction_delete, name="factory_transaction_delete"),
    # ── Factory: API ─────────────────────────────────────────────────
    path("api/factory/<int:pk>/balance/", api_factory_balance, name="api_factory_balance"),
    path("api/products/search/", api_product_search, name="api_product_search"),
    # ── Customer: Distributor Selection ─────────────────────────────
    path("customer/", customer_select_distributor, name="customer_select_distributor"),
    # ── Customer: Module ─────────────────────────────────────────────
    path("customer/<int:dist_id>/", customer_module, name="customer_module"),
    path("customer/<int:dist_id>/save-sales/", customer_save_sales, name="customer_save_sales"),
    path("customer/<int:dist_id>/save-payment/", customer_save_payment, name="customer_save_payment"),
    path("customer/<int:dist_id>/save-return/", customer_save_return, name="customer_save_return"),
    # ── Customer: Accounts ───────────────────────────────────────────
    path("customer/<int:dist_id>/accounts/add/", customer_account_add, name="customer_account_add"),
    path("customer/<int:dist_id>/accounts/<int:pk>/", customer_account_detail, name="customer_account_detail"),
    path("customer/<int:dist_id>/accounts/<int:pk>/edit-name/", customer_edit_name, name="customer_edit_name"),
    # ── Customer: Transaction Detail / Edit / Delete ─────────────────
    path("customer/transaction/<str:txn_type>/<int:pk>/", customer_transaction_detail, name="customer_transaction_detail"),
    path("customer/transaction/<str:txn_type>/<int:pk>/edit/", customer_transaction_edit, name="customer_transaction_edit"),
    path("customer/transaction/<str:txn_type>/<int:pk>/delete/", customer_transaction_delete, name="customer_transaction_delete"),
    # ── Customer: API ────────────────────────────────────────────────
    path("api/customer/<int:cust_id>/distributor/<int:dist_id>/balance/", api_customer_balance, name="api_customer_balance"),
    # ── Inventory: Module ────────────────────────────────────────────
    path("inventory/", inventory_module, name="inventory_module"),
    # ── Reports: Factory PDF ─────────────────────────────────────────
    path("factory/transaction/purchase/<int:pk>/pdf/", factory_purchase_pdf, name="factory_purchase_pdf"),
    path("factory/transaction/payment/<int:pk>/pdf/", factory_payment_pdf, name="factory_payment_pdf"),
    path("factory/transaction/return/<int:pk>/pdf/", factory_return_pdf, name="factory_return_pdf"),
    path("factory/accounts/<int:pk>/statement/", factory_statement_pdf, name="factory_statement_pdf"),
    # ── Reports: Customer PDF ────────────────────────────────────────
    path("customer/transaction/sales/<int:pk>/pdf/", customer_sales_pdf, name="customer_sales_pdf"),
    path("customer/transaction/payment/<int:pk>/pdf/", customer_payment_pdf, name="customer_payment_pdf"),
    path("customer/transaction/return/<int:pk>/pdf/", customer_return_pdf, name="customer_return_pdf"),
    path("customer/<int:dist_id>/accounts/<int:pk>/statement/", customer_statement_pdf, name="customer_statement_pdf"),
]
