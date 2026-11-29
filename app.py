
from flask import Flask, render_template

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health")
def health():
    return {"success": True, "status": "ok"}


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/register")
def register():
    return render_template("register.html")
@app.route("/vendor/register")
def vendor_register():
    return render_template("vendor/register.html")

@app.route("/customer/dashboard")
def customer_dashboard():
    return render_template("customer/dashboard.html")

@app.route("/vendor/dashboard")
def vendor_dashboard():
    return render_template("vendor/dashboard.html")
# //
@app.route("/admin/dashboard")
def admin_dashboard():
    return render_template("admin/dashboard.html")
#//
@app.route("/employee/dashboard")
def employee_dashboard():
    return render_template("employee/dashboard.html")
#//
@app.route("/vendor/products/add")
def add_product():
    return render_template("vendor/add_product.html")
#//
@app.route("/vendor/products")
def manage_products():
    return render_template("vendor/manage_products.html")

#//
@app.route("/vendor/inventory")
def vendor_inventory():
    return render_template("vendor/inventory.html")

#/
@app.route("/vendor/order")
def vendor_orders():
    return render_template("vendor/order.html")
#/
@app.route("/vendor/sales")
def vendor_sales():
    return render_template("vendor/sales.html")

#/
@app.route("/vendor/store-profile")
def vendor_store_profile():
    return render_template("vendor/store_profile.html")

#/
@app.route("/vendor/payouts")
def vendor_payouts():
    return render_template("vendor/payouts.html")
#/
@app.route("/customer/cart")
def customer_cart():
    return render_template("customer/cart.html")

#/
@app.route("/customer/checkout")
def customer_checkout():
    return render_template("customer/checkout.html")
#/
@app.route("/customer/orders")
def customer_orders():
    return render_template("customer/orders.html")
#/
@app.route("/customer/wishlist")
def customer_wishlist():
    return render_template("customer/wishlist.html")
#/
@app.route("/customer/profile")
def customer_profile():
    return render_template("customer/profile.html")
#/
@app.route("/admin/vendor-approvals")
def vendor_approvals():
    return render_template("admin/vendor_approvals.html")
#/
@app.route("/admin/users")
def admin_users():
    return render_template("admin/user_management.html")
#/
@app.route("/admin/products")
def admin_products():
    return render_template("admin/product_management.html")
#/
@app.route("/admin/commissions")
def admin_commissions():
    return render_template("admin/commission_management.html")
#/
@app.route("/admin/payments")
def admin_payments():
    return render_template("admin/payment_management.html")
#/
@app.route("/admin/analytics")
def admin_analytics():
    return render_template("admin/analytics.html")
#/
@app.route("/admin/settings")
def admin_settings():
    return render_template("admin/settings.html")
#/
@app.route("/employee/support")
def employee_support():
    return render_template("employee/support.html")
#/
@app.route("/employee/order-operations")
def employee_order_operations():
    return render_template("employee/order_operations.html")
#/
@app.route("/employee/tasks")
def employee_tasks():
    return render_template("employee/tasks.html")
if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)
