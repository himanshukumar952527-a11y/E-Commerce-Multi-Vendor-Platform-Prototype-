
import os
from flask import Flask, render_template, request, redirect, session, flash
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from database import test_connection, get_tables, engine

from routes.customer import customer_bp
from routes.vendor import vendor_bp


# Initialize Flask application
app = Flask(__name__)

# Load application configuration
app.config.from_object(Config)

# Secret key is required for session['user_id'] and CSRF tokens
app.secret_key = (
    app.config.get('SECRET_KEY')
    or os.getenv('SECRET_KEY')
    or 'dev-secret-change-me'
)

# NOTE: Jinja filters c_dt, c_inr, c_status, c_discount, c_img are
# registered by routes/customer.py (customer_bp). Do not define them here.


# =========================
# HOME PAGE
# =========================

@app.route("/")
def home():
    return render_template("index.html")


# =========================
# HEALTH CHECK
# =========================

@app.route("/health")
def health():
    return {"success": True, "status": "ok"}


# =========================
# AUTHENTICATION
# =========================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    f = request.form
    name = (f.get("full_name") or f.get("name") or "").strip()
    email = (f.get("email") or "").strip().lower()
    phone = (f.get("phone") or "").strip() or None
    pw = f.get("password") or ""

    if not name or "@" not in email or len(pw) < 8:
        flash("Enter name, valid email and password (8+ chars).", "error")
        return redirect("/register")
    if f.get("confirm_password") not in (None, pw):
        flash("Passwords do not match.", "error")
        return redirect("/register")

    try:
        with engine.begin() as c:
            uid = c.execute(text(
                "INSERT INTO users(email,password_hash,full_name,phone) "
                "VALUES(:e,:h,:n,:p) RETURNING id"),
                dict(e=email, h=generate_password_hash(pw), n=name, p=phone)
            ).scalar()
            c.execute(text(
                "INSERT INTO user_roles(user_id,role_id) "
                "SELECT :u,id FROM roles WHERE name='customer'"),
                dict(u=uid))
    except IntegrityError:
        flash("Email or phone already registered.", "error")
        return redirect("/register")

    flash("Account created. Please log in.", "success")
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = (request.form.get("email") or "").strip().lower()
    pw = request.form.get("password") or ""

    with engine.begin() as c:
        u = c.execute(text(
            "SELECT id,password_hash,status FROM users WHERE email=:e"),
            dict(e=email)).mappings().first()
        if (not u or u["status"] != "active"
                or not check_password_hash(u["password_hash"], pw)):
            flash("Invalid email or password.", "error")
            return redirect("/login")
        roles = {r[0] for r in c.execute(text(
            "SELECT r.name FROM user_roles ur JOIN roles r ON r.id=ur.role_id "
            "WHERE ur.user_id=:u"), dict(u=u["id"]))}
        c.execute(text("UPDATE users SET last_login_at=now() WHERE id=:u"),
                  dict(u=u["id"]))

    session.clear()
    session["user_id"] = u["id"]

    if "admin" in roles:
        return redirect("/admin/dashboard")
    if "seller" in roles and "customer" not in roles:
        return redirect("/vendor/dashboard")
    return redirect("/customer/dashboard")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# Testing shortcut: works ONLY when DEBUG is on. Remove before submission.
if app.config.get("DEBUG"):
    @app.route("/dev-login/<int:uid>")
    def dev_login(uid):
        session.clear()
        session["user_id"] = uid
        return redirect("/customer/dashboard")


# =========================
# CUSTOMER PAGES
# =========================
# All /customer/* routes live in routes/customer.py (customer_bp).


# =========================
# ADMIN PAGES
# =========================

@app.route("/admin/dashboard")
def admin_dashboard():
    return render_template("admin/dashboard.html")


@app.route("/admin/vendor-approvals")
def vendor_approvals():
    return render_template("admin/vendor_approvals.html")


@app.route("/admin/users")
def admin_users():
    return render_template("admin/user_management.html")


@app.route("/admin/products")
def admin_products():
    return render_template("admin/product_management.html")


@app.route("/admin/commissions")
def admin_commissions():
    return render_template("admin/commission_management.html")


@app.route("/admin/payments")
def admin_payments():
    return render_template("admin/payment_management.html")


@app.route("/admin/analytics")
def admin_analytics():
    return render_template("admin/analytics.html")


@app.route("/admin/settings")
def admin_settings():
    return render_template("admin/settings.html")


# =========================
# EMPLOYEE PAGES
# =========================

@app.route("/employee/dashboard")
def employee_dashboard():
    return render_template("employee/dashboard.html")


@app.route("/employee/support")
def employee_support():
    return render_template("employee/support.html")


@app.route("/employee/order-operations")
def employee_order_operations():
    return render_template("employee/order_operations.html")


@app.route("/employee/tasks")
def employee_tasks():
    return render_template("employee/tasks.html")


# =========================
# REGISTER BLUEPRINTS
# =========================

app.register_blueprint(customer_bp)
app.register_blueprint(vendor_bp)


# =========================
# RUN APPLICATION
# =========================

if __name__ == "__main__":

    if test_connection():
        get_tables()

    app.run(
        debug=app.config["DEBUG"],
        port=5000,
        use_reloader=False
    )