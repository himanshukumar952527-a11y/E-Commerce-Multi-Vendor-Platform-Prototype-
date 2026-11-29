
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

if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)
