"""
MarketHub - Vendor blueprint (single source of truth for ALL /vendor/* routes).
Schema: Phase 2 (verified against live Supabase information_schema + CHECK constraints).
Remove every vendor route from app.py and register only this blueprint.
"""
import os
import re
import json
import uuid
from decimal import Decimal, InvalidOperation
from functools import wraps
import secrets
import hashlib
import hmac
import time
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, g, current_app)
from sqlalchemy import create_engine, text, bindparam
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename

vendor_bp = Blueprint("vendor", __name__, url_prefix="/vendor")

# Set False if your DB already has a trigger that writes sub_order_status_history.
WRITE_HISTORY_IN_APP = True
SALES_STATUSES = ("confirmed", "packed", "shipped", "out_for_delivery", "delivered")
ORDER_FLOW = {
    "confirmed": ("packed", "cancelled"),
    "packed": ("shipped", "cancelled"),
    "shipped": ("out_for_delivery", "delivered"),
    "out_for_delivery": ("delivered",),
}
ALLOWED_IMG = {"png", "jpg", "jpeg", "webp", "gif"}
ALLOWED_DOC = ALLOWED_IMG | {"pdf"}
PAGE_SIZE = 25

# ---------------------------------------------------------------- infrastructure
_engine = None


def get_engine():
    global _engine
    if _engine is not None:
        return _engine
    try:
        from database import engine as shared  # your existing database.py
        _engine = shared
        return _engine
    except Exception:
        pass
    url = os.getenv("DATABASE_URL") or os.getenv("SQLALCHEMY_DATABASE_URI")
    if not url:
        raise RuntimeError("Set DATABASE_URL in .env (or expose `engine` in database.py).")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    _engine = create_engine(url, pool_pre_ping=True)
    return _engine


class FormError(ValueError):
    pass


def money(v):
    return "₹{:,.2f}".format(Decimal(v or 0))


vendor_bp.add_app_template_filter(money, "inr")


@vendor_bp.app_template_filter("img_src")
def img_src(path):
    if not path:
        return url_for("static", filename="images/placeholder.png")
    if path.startswith(("http://", "https://")):
        return path
    return url_for("static", filename=path)


def dec(v, label, minimum=None):
    try:
        x = Decimal(str(v).strip())
    except (InvalidOperation, ValueError):
        raise FormError(f"{label} must be a number.")
    if not x.is_finite():
        raise FormError(f"{label} must be a number.")
    x = x.quantize(Decimal("0.01"))
    if minimum is not None and x < minimum:
        raise FormError(f"{label} must be at least {minimum}.")
    return x


def integer(v, label, minimum=None, maximum=None):
    try:
        x = int(str(v).strip())
    except (TypeError, ValueError):
        raise FormError(f"{label} must be a whole number.")
    if minimum is not None and x < minimum:
        raise FormError(f"{label} must be at least {minimum}.")
    if maximum is not None and x > maximum:
        raise FormError(f"{label} must be at most {maximum}.")
    return x


def form(name, default=""):
    return (request.form.get(name) or default).strip()


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "product"


def unique_slug(conn, vendor_id, name):
    base, slug, n = slugify(name), slugify(name), 1
    while conn.execute(text("SELECT 1 FROM products WHERE vendor_id=:v AND slug=:s"),
                       {"v": vendor_id, "s": slug}).first():
        n += 1
        slug = f"{base}-{n}"
    return slug


def save_upload(file, allowed, folder):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed:
        raise FormError("Unsupported file type: ." + ext)
    rel = f"uploads/{folder}/{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    full = os.path.join(current_app.static_folder, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    file.save(full)
    return rel


def actor_id():
    return session.get("user_id") or (g.vendor["user_id"] if getattr(g, "vendor", None) else None)


def resolve_vendor():
    """Vendor comes from the logged-in user (vendors.user_id). session['vendor_id'] and the
    optional DEV_VENDOR_ID env var are kept so your existing temporary setup keeps working."""
    uid, vid = session.get("user_id"), session.get("vendor_id") or os.getenv("DEV_VENDOR_ID")
    if not uid and not vid:
        return None
    where, p = ("user_id=:x", {"x": uid}) if uid else ("id=:x", {"x": int(vid)})
    with get_engine().connect() as c:
        row = c.execute(text(f"SELECT id, user_id, business_name, status, status_reason "
                             f"FROM vendors WHERE {where}"), p).mappings().first()
    return dict(row) if row else None


def vendor_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        g.vendor = resolve_vendor()
        if not g.vendor:
            if not session.get("user_id"):
                flash("Please log in to continue.", "warning")
                return redirect(url_for("vendor.login"))

            flash("Please register as a vendor first.", "warning")
            return redirect(url_for("vendor.register"))
        return fn(*a, **kw)
    return wrapper


@vendor_bp.context_processor
def inject_vendor():
    return {"vendor": getattr(g, "vendor", None)}


def db_error(e, what="Database error"):
    current_app.logger.exception(what)
    if isinstance(e, IntegrityError):
        msg = str(getattr(e, "orig", e))
        for key, human in (("sku", "That SKU already exists."), ("gst_number", "GST number already registered."),
                           ("pan_number", "PAN number already registered."), ("users_email", "Email already registered."),
                           ("email", "Email already registered."), ("phone", "Phone already registered."),
                           ("slug", "A product with this name already exists.")):
            if key in msg:
                flash(human, "danger")
                return
        flash("Data rejected by database rules: " + msg.splitlines()[0][:200], "danger")
    else:
        flash("Something went wrong while saving. Nothing was changed.", "danger")


# ---------------------------------------------------------------- legacy URLs -> canonical
LEGACY = {"/": "dashboard", "/add_product": "add_product", "/products/add": "add_product",
          "/dashboard/add_product": "add_product", "/products": "manage_products",
          "/manage_products": "manage_products", "/order": "orders",
          "/store_profile": "store_profile", "/profile": "store_profile", "/payout": "payouts"}
for _i, (_path, _ep) in enumerate(LEGACY.items()):
    vendor_bp.add_url_rule(_path, endpoint=f"legacy_{_i}",
                           view_func=(lambda ep=_ep: redirect(url_for("vendor." + ep), code=301)))
# ---------------------------------------------------------------- vendor login with OTP

@vendor_bp.route("/login", methods=["GET", "POST"])
def login():
    if resolve_vendor() and session.get("user_id"):
        return redirect(url_for("vendor.dashboard"))

    if request.method == "POST":
        identifier = form("identifier")

        if not identifier:
            flash("Please enter your registered email or phone number.", "danger")
            return render_template("vendor/login.html"), 400

        # Identify account using registered email or phone.
        if "@" in identifier:
            query = """
                SELECT u.id AS user_id, v.id AS vendor_id
                FROM users u
                JOIN vendors v ON v.user_id = u.id
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id
                WHERE LOWER(u.email) = LOWER(:identifier)
                  AND LOWER(r.name) = 'vendor'
            """
            params = {"identifier": identifier}
        else:
            phone = re.sub(r"\D", "", identifier)

            if len(phone) != 10:
                flash("Enter a valid 10-digit phone number.", "danger")
                return render_template(
                    "vendor/login.html", identifier=identifier
                ), 400

            query = """
                SELECT u.id AS user_id, v.id AS vendor_id
                FROM users u
                JOIN vendors v ON v.user_id = u.id
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id
                WHERE regexp_replace(COALESCE(u.phone, ''), '[^0-9]', '', 'g') = :phone
                  AND LOWER(r.name) = 'vendor'
            """
            params = {"phone": phone}

        with get_engine().connect() as c:
            users = c.execute(text(query), params).mappings().all()

        if len(users) != 1:
            flash("No matching vendor account found.", "danger")
            return render_template(
                "vendor/login.html", identifier=identifier
            ), 404

        user = users[0]

        # Generate a random 4-digit OTP.
        otp = f"{secrets.randbelow(10000):04d}"

        # Store an HMAC digest, not the plaintext OTP.
        secret = current_app.secret_key
        if isinstance(secret, str):
            secret = secret.encode()

        otp_hash = hmac.new(
            secret,
            f"{user['user_id']}:{otp}".encode(),
            hashlib.sha256
        ).hexdigest()
        current_app.logger.warning(
            "MarketHub vendor OTP for user %s: %s",
            user["user_id"],
            otp
        )

        session["vendor_otp"] = {
            "user_id": user["user_id"],
            "vendor_id": user["vendor_id"],
            "otp_hash": otp_hash,
            "expires_at": int(time.time()) + 300,
            "attempts": 0
        }

        # Development only: print OTP in the Flask terminal.
        current_app.logger.warning(
            "MarketHub vendor OTP for user %s: %s",
            user["user_id"], otp
        )

        return render_template(
            "vendor/login.html",
            identifier=identifier,
            otp_sent=True
        )

    return render_template("vendor/login.html")


@vendor_bp.route("/login/verify", methods=["POST"])
def login_verify():
    otp_data = session.get("vendor_otp")
    entered_otp = form("otp")

    if not otp_data:
        flash("Please request a new OTP.", "danger")
        return redirect(url_for("vendor.login"))

    if int(time.time()) > otp_data["expires_at"]:
        session.pop("vendor_otp", None)
        flash("OTP expired. Please request a new OTP.", "danger")
        return redirect(url_for("vendor.login"))

    if otp_data["attempts"] >= 5:
        session.pop("vendor_otp", None)
        flash("Too many incorrect attempts. Request a new OTP.", "danger")
        return redirect(url_for("vendor.login"))

    if not re.fullmatch(r"[0-9]{4}", entered_otp):
        otp_data["attempts"] += 1
        session["vendor_otp"] = otp_data
        flash("Enter a valid 4-digit OTP.", "danger")
        return render_template("vendor/login.html", otp_sent=True), 400

    secret = current_app.secret_key
    if isinstance(secret, str):
        secret = secret.encode()

    expected_hash = hmac.new(
        secret,
        f"{otp_data['user_id']}:{entered_otp}".encode(),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, otp_data["otp_hash"]):
        otp_data["attempts"] += 1
        session["vendor_otp"] = otp_data
        flash("Incorrect OTP. Please try again.", "danger")
        return render_template("vendor/login.html", otp_sent=True), 400

    # OTP verified: create authenticated session.
    user_id = otp_data["user_id"]
    vendor_id = otp_data["vendor_id"]

    session.pop("vendor_otp", None)
    session.clear()
    session["user_id"] = user_id
    session["vendor_id"] = vendor_id

    flash("Login successful. Welcome to MarketHub!", "success")
    return redirect(url_for("vendor.dashboard"))

# ---------------------------------------------------------------- 1. register
@vendor_bp.route("/register", methods=["GET", "POST"])
def register():
    logged_in = bool(session.get("user_id"))
    if resolve_vendor():
        return redirect(url_for("vendor.dashboard"))
    if request.method == "POST":
        try:
            f = {k: form(k) for k in ("full_name", "email", "password", "phone", "business_name", "legal_name",
                                       "gst_number", "pan_number", "support_email", "support_phone",
                                       "bank_account_holder", "bank_account_number", "bank_ifsc",
                                       "line1", "line2", "city", "state", "postal_code")}
            f["gst_number"], f["pan_number"], f["bank_ifsc"] = (f["gst_number"].upper() or None,
                                                                 f["pan_number"].upper() or None,
                                                                 f["bank_ifsc"].upper())
            for k in ("business_name", "legal_name", "support_email", "support_phone", "bank_account_holder",
                      "bank_ifsc", "line1", "city", "state", "postal_code"):
                if not f[k]:
                    raise FormError(k.replace("_", " ").capitalize() + " is required.")
            if not logged_in:
                for k in ("full_name", "email", "password"):
                    if not f[k]:
                        raise FormError(k.replace("_", " ").capitalize() + " is required.")
                if len(f["password"]) < 8:
                    raise FormError("Password must be at least 8 characters.")
            if f["gst_number"] and len(f["gst_number"]) != 15:
                raise FormError("GST number must be exactly 15 characters.")
            if f["pan_number"] and len(f["pan_number"]) != 10:
                raise FormError("PAN must be exactly 10 characters.")
            if len(f["bank_ifsc"]) != 11:
                raise FormError("IFSC must be exactly 11 characters.")
            if not re.fullmatch(r"[0-9]{6}", f["postal_code"]):
                raise FormError("Postal code must be 6 digits.")
            if not f["bank_account_number"].isdigit():
                raise FormError("Bank account number must contain digits only.")
        except FormError as e:
            flash(str(e), "danger")
            return render_template("vendor/register.html", logged_in=logged_in, f=request.form), 400

        try:
            with get_engine().begin() as c:
                if logged_in:
                    uid = session["user_id"]
                else:
                    if c.execute(text("SELECT 1 FROM users WHERE email=:e"), {"e": f["email"]}).first():
                        raise FormError("This email is already registered. Please log in first.")
                    uid = c.execute(text(
                        "INSERT INTO users(email, password_hash, full_name, phone) "
                        "VALUES (:e, :p, :n, :ph) RETURNING id"),
                        {"e": f["email"], "p": generate_password_hash(f["password"]),
                         "n": f["full_name"], "ph": f["phone"] or None}).scalar()
                vid = c.execute(text(
                    "INSERT INTO vendors(user_id, business_name, legal_name, gst_number, pan_number, "
                    "support_email, support_phone, bank_account_holder, bank_ifsc) "
                    "VALUES (:u,:bn,:ln,:gst,:pan,:se,:sp,:bah,:ifsc) RETURNING id"),
                    {"u": uid, "bn": f["business_name"], "ln": f["legal_name"], "gst": f["gst_number"],
                     "pan": f["pan_number"], "se": f["support_email"], "sp": f["support_phone"],
                     "bah": f["bank_account_holder"], "ifsc": f["bank_ifsc"]}).scalar()
                _store_bank_number(c, vid, f["bank_account_number"])
                for atype in ("registered", "pickup"):
                    c.execute(text(
                        "INSERT INTO vendor_addresses(vendor_id, address_type, line1, line2, city, state, "
                        "postal_code, is_default) VALUES (:v,:t,:l1,:l2,:c,:s,:p,true)"),
                        {"v": vid, "t": atype, "l1": f["line1"], "l2": f["line2"] or None,
                         "c": f["city"], "s": f["state"], "p": f["postal_code"]})
                c.execute(text("INSERT INTO vendor_status_history(vendor_id, old_status, new_status, reason, changed_by) "
                               "VALUES (:v, NULL, 'pending', 'Vendor registration', :u)"), {"v": vid, "u": uid})
                c.execute(text("INSERT INTO user_roles(user_id, role_id) SELECT :u, id FROM roles WHERE name='vendor' "
                               "ON CONFLICT DO NOTHING"), {"u": uid})
            session["user_id"], session["vendor_id"] = uid, vid
            flash("Registration submitted. Your store is pending admin approval.", "success")
            return redirect(url_for("vendor.dashboard"))
        except FormError as e:
            flash(str(e), "danger")
        except SQLAlchemyError as e:
            db_error(e, "vendor registration")
        return render_template("vendor/register.html", logged_in=logged_in, f=request.form), 400
    return render_template("vendor/register.html", logged_in=logged_in, f={})


def _store_bank_number(conn, vendor_id, number):
    """bank_account_number is BYTEA (pgcrypto, Phase 2). Needs BANK_ENC_KEY in .env; otherwise left NULL."""
    key = os.getenv("BANK_ENC_KEY")
    if not (key and number):
        return
    try:
        with conn.begin_nested():
            conn.execute(text("UPDATE vendors SET bank_account_number = pgp_sym_encrypt(:n, :k) WHERE id=:v"),
                         {"n": number, "k": key, "v": vendor_id})
    except SQLAlchemyError:
        current_app.logger.warning("pgcrypto not available; bank_account_number left NULL")


# ---------------------------------------------------------------- 2. dashboard
@vendor_bp.route("/dashboard")
@vendor_required
def dashboard():
    vid = g.vendor["id"]
    with get_engine().connect() as c:
        stats = c.execute(text("""
            SELECT (SELECT COUNT(*) FROM products WHERE vendor_id=:v) AS total_products,
                   (SELECT COUNT(*) FROM products WHERE vendor_id=:v AND status='active') AS active_products,
                   (SELECT COUNT(*) FROM sub_orders WHERE vendor_id=:v AND status='confirmed') AS new_orders,
                   (SELECT COUNT(*) FROM sub_orders WHERE vendor_id=:v AND status IN :paid) AS total_orders,
                   (SELECT COALESCE(SUM(subtotal_amount),0) FROM sub_orders WHERE vendor_id=:v AND status IN :paid) AS revenue
        """).bindparams(bindparam("paid", expanding=True)), {"v": vid, "paid": list(SALES_STATUSES)}).mappings().first()
        earnings = {r["status"]: r["amt"] for r in c.execute(text(
            "SELECT status, COALESCE(SUM(vendor_earning),0) AS amt FROM vendor_commissions "
            "WHERE vendor_id=:v GROUP BY status"), {"v": vid}).mappings()}
        low_stock = c.execute(text("""
            SELECT p.name, v.sku, i.quantity_on_hand - i.quantity_reserved AS available, i.low_stock_threshold
            FROM inventory i JOIN product_variants v ON v.id=i.variant_id JOIN products p ON p.id=v.product_id
            WHERE p.vendor_id=:v AND v.is_active AND i.quantity_on_hand - i.quantity_reserved <= i.low_stock_threshold
            ORDER BY available LIMIT 5"""), {"v": vid}).mappings().all()
        recent = c.execute(text("""
            SELECT s.id, s.sub_order_number, s.status, s.total_amount, o.placed_at, o.ship_name
            FROM sub_orders s JOIN orders o ON o.id=s.order_id
            WHERE s.vendor_id=:v ORDER BY s.created_at DESC LIMIT 5"""), {"v": vid}).mappings().all()
    return render_template("vendor/dashboard.html", stats=stats, earnings=earnings,
                           low_stock=low_stock, recent=recent)


# ---------------------------------------------------------------- 3. add product
def _lookups(c):
    cats = c.execute(text("SELECT id, name FROM categories WHERE is_active ORDER BY name")).mappings().all()
    brands = c.execute(text("SELECT id, name FROM brands WHERE is_active ORDER BY name")).mappings().all()
    return cats, brands


def _variant_fields():
    mrp, price = dec(form("mrp"), "MRP", Decimal("0.01")), dec(form("selling_price"), "Selling price", Decimal("0.01"))
    if price > mrp:
        raise FormError("Selling price cannot be more than MRP.")
    weight = integer(form("weight_grams"), "Weight", 1) if form("weight_grams") else None
    return mrp, price, weight


def _product_status(requested):
    if requested == "active" and g.vendor["status"] != "approved":
        flash("Only approved vendors can publish products. Saved as draft.", "warning")
        return "draft"
    return requested if requested in ("draft", "active", "inactive") else "draft"


@vendor_bp.route("/add-product", methods=["GET", "POST"])
@vendor_required
def add_product():
    vid = g.vendor["id"]
    with get_engine().connect() as c:
        cats, brands = _lookups(c)
    if request.method == "POST":
        try:
            name = form("name")
            if not 3 <= len(name) <= 200:
                raise FormError("Product name must be 3 to 200 characters.")
            category_id = integer(form("category_id"), "Category", 1)
            brand_id = integer(form("brand_id"), "Brand", 1) if form("brand_id") else None
            sku = form("sku").upper()
            if not sku:
                raise FormError("SKU is required.")
            mrp, price, weight = _variant_fields()
            qty = integer(form("quantity", "0"), "Opening stock", 0)
            threshold = integer(form("low_stock_threshold", "5"), "Low stock threshold", 0)
            attrs = {k: form(k) for k in ("color", "size") if form(k)}
            status = _product_status(form("status", "draft"))
            image_path = save_upload(request.files.get("image"), ALLOWED_IMG, "products") or form("image_url") or None
        except FormError as e:
            flash(str(e), "danger")
            return render_template("vendor/add_product.html", cats=cats, brands=brands, f=request.form, mode="add"), 400
        try:
            with get_engine().begin() as c:
                slug = unique_slug(c, vid, name)
                pid = c.execute(text(
                    "INSERT INTO products(vendor_id, category_id, brand_id, name, slug, description, status) "
                    "VALUES (:v,:c,:b,:n,:s,:d,:st) RETURNING id"),
                    {"v": vid, "c": category_id, "b": brand_id, "n": name, "s": slug,
                     "d": form("description") or None, "st": status}).scalar()
                variant_id = c.execute(text(
                    "INSERT INTO product_variants(product_id, sku, attributes, mrp, selling_price, weight_grams) "
                    "VALUES (:p,:sku, CAST(:a AS jsonb), :mrp, :sp, :w) RETURNING id"),
                    {"p": pid, "sku": sku, "a": json.dumps(attrs), "mrp": mrp, "sp": price, "w": weight}).scalar()
                c.execute(text("INSERT INTO inventory(variant_id, quantity_on_hand, quantity_reserved, low_stock_threshold) "
                               "VALUES (:v,:q,0,:t)"), {"v": variant_id, "q": qty, "t": threshold})
                if qty > 0:
                    c.execute(text(
                        "INSERT INTO inventory_transactions(variant_id, txn_type, on_hand_delta, reserved_delta, "
                        "on_hand_after, reserved_after, reason, created_by) "
                        "VALUES (:v,'initial',:q,0,:q,0,'Opening stock',:u)"),
                        {"v": variant_id, "q": qty, "u": actor_id()})
                if image_path:
                    c.execute(text("INSERT INTO product_images(product_id, storage_path, alt_text, is_primary) "
                                   "VALUES (:p,:path,:alt,true)"), {"p": pid, "path": image_path, "alt": name})
            flash("Product added successfully.", "success")
            return redirect(url_for("vendor.manage_products"))
        except SQLAlchemyError as e:
            db_error(e, "add product")
            return render_template("vendor/add_product.html", cats=cats, brands=brands, f=request.form, mode="add"), 400
    return render_template("vendor/add_product.html", cats=cats, brands=brands, f={}, mode="add")


# ---------------------------------------------------------------- 4. manage products
@vendor_bp.route("/manage-products")
@vendor_required
def manage_products():
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    page = max(request.args.get("page", 1, type=int), 1)
    where, p = ["p.vendor_id=:v"], {"v": g.vendor["id"], "lim": PAGE_SIZE + 1, "off": (page - 1) * PAGE_SIZE}
    if q:
        where.append("(p.name ILIKE :q OR v.sku ILIKE :q)")
        p["q"] = f"%{q}%"
    if status in ("draft", "active", "inactive", "suspended"):
        where.append("p.status=:st")
        p["st"] = status
    with get_engine().connect() as c:
        rows = c.execute(text(f"""
            SELECT p.id AS product_id, p.name, p.status, p.suspended_reason, cat.name AS category, b.name AS brand,
                   v.id AS variant_id, v.sku, v.mrp, v.selling_price, v.is_active,
                   COALESCE(i.quantity_on_hand,0) AS on_hand, COALESCE(i.quantity_reserved,0) AS reserved,
                   (SELECT storage_path FROM product_images pi WHERE pi.product_id=p.id
                    ORDER BY is_primary DESC, sort_order, id LIMIT 1) AS image
            FROM products p JOIN categories cat ON cat.id=p.category_id LEFT JOIN brands b ON b.id=p.brand_id
            JOIN product_variants v ON v.product_id=p.id LEFT JOIN inventory i ON i.variant_id=v.id
            WHERE {' AND '.join(where)} ORDER BY p.id DESC, v.id LIMIT :lim OFFSET :off"""), p).mappings().all()
    return render_template("vendor/manage_products.html", rows=rows[:PAGE_SIZE], has_next=len(rows) > PAGE_SIZE,
                           page=page, q=q, status=status)


@vendor_bp.route("/products/<int:variant_id>/edit", methods=["GET", "POST"])
@vendor_required
def edit_product(variant_id):
    vid = g.vendor["id"]
    with get_engine().connect() as c:
        cats, brands = _lookups(c)
        row = c.execute(text("""
            SELECT p.id AS product_id, p.name, p.description, p.status, p.category_id, p.brand_id,
                   v.id AS variant_id, v.sku, v.mrp, v.selling_price, v.weight_grams, v.is_active, v.attributes
            FROM product_variants v JOIN products p ON p.id=v.product_id
            WHERE v.id=:x AND p.vendor_id=:v"""), {"x": variant_id, "v": vid}).mappings().first()
    if not row:
        flash("Product not found.", "danger")
        return redirect(url_for("vendor.manage_products"))
    if request.method == "POST":
        try:
            name = form("name")
            if not 3 <= len(name) <= 200:
                raise FormError("Product name must be 3 to 200 characters.")
            category_id = integer(form("category_id"), "Category", 1)
            brand_id = integer(form("brand_id"), "Brand", 1) if form("brand_id") else None
            mrp, price, weight = _variant_fields()
            attrs = {k: form(k) for k in ("color", "size") if form(k)}
            status = row["status"] if row["status"] == "suspended" else _product_status(form("status", row["status"]))
        except FormError as e:
            flash(str(e), "danger")
            return render_template("vendor/add_product.html", cats=cats, brands=brands, f=request.form,
                                   mode="edit", item=row), 400
        try:
            with get_engine().begin() as c:
                c.execute(text("UPDATE products SET name=:n, description=:d, category_id=:c, brand_id=:b, status=:s "
                               "WHERE id=:p AND vendor_id=:v"),
                          {"n": name, "d": form("description") or None, "c": category_id, "b": brand_id,
                           "s": status, "p": row["product_id"], "v": vid})
                c.execute(text("UPDATE product_variants SET mrp=:m, selling_price=:sp, weight_grams=:w, "
                               "attributes=CAST(:a AS jsonb) WHERE id=:x"),
                          {"m": mrp, "sp": price, "w": weight, "a": json.dumps(attrs), "x": variant_id})
                new_img = save_upload(request.files.get("image"), ALLOWED_IMG, "products") or form("image_url")
                if new_img:
                    c.execute(text("UPDATE product_images SET is_primary=false WHERE product_id=:p"), {"p": row["product_id"]})
                    c.execute(text("INSERT INTO product_images(product_id, storage_path, alt_text, is_primary) "
                                   "VALUES (:p,:path,:alt,true)"), {"p": row["product_id"], "path": new_img, "alt": name})
            flash("Product updated.", "success")
            return redirect(url_for("vendor.manage_products"))
        except SQLAlchemyError as e:
            db_error(e, "edit product")
            return render_template("vendor/add_product.html", cats=cats, brands=brands, f=request.form,
                                   mode="edit", item=row), 400
    attrs = row["attributes"] or {}
    f = {**row, "color": attrs.get("color", ""), "size": attrs.get("size", "")}
    return render_template("vendor/add_product.html", cats=cats, brands=brands, f=f, mode="edit", item=row)


@vendor_bp.route("/products/<int:product_id>/status", methods=["POST"])
@vendor_required
def product_status(product_id):
    action = form("action")
    if action == "activate" and g.vendor["status"] != "approved":
        flash("Only approved vendors can activate products.", "danger")
        return redirect(url_for("vendor.manage_products"))
    new = {"activate": "active", "deactivate": "inactive"}.get(action)
    if not new:
        flash("Invalid action.", "danger")
        return redirect(url_for("vendor.manage_products"))
    try:
        with get_engine().begin() as c:
            n = c.execute(text("UPDATE products SET status=:s WHERE id=:p AND vendor_id=:v AND status<>'suspended'"),
                          {"s": new, "p": product_id, "v": g.vendor["id"]}).rowcount
        flash("Product " + ("activated." if new == "active" else "deactivated.") if n
              else "Product not found or suspended by admin.", "success" if n else "danger")
    except SQLAlchemyError as e:
        db_error(e, "product status")
    return redirect(request.referrer or url_for("vendor.manage_products"))


# ---------------------------------------------------------------- 5. inventory
@vendor_bp.route("/inventory", endpoint="inventory")
@vendor_required
def inventory_page():
    low_only = request.args.get("low") == "1"
    with get_engine().connect() as c:
        rows = c.execute(text(f"""
            SELECT v.id AS variant_id, p.name, v.sku, v.is_active, COALESCE(i.quantity_on_hand,0) AS on_hand,
                   COALESCE(i.quantity_reserved,0) AS reserved, COALESCE(i.low_stock_threshold,5) AS threshold,
                   COALESCE(i.quantity_on_hand,0) - COALESCE(i.quantity_reserved,0) AS available
            FROM product_variants v JOIN products p ON p.id=v.product_id LEFT JOIN inventory i ON i.variant_id=v.id
            WHERE p.vendor_id=:v {"AND COALESCE(i.quantity_on_hand,0)-COALESCE(i.quantity_reserved,0) <= COALESCE(i.low_stock_threshold,5)" if low_only else ""}
            ORDER BY available, p.name"""), {"v": g.vendor["id"]}).mappings().all()
        history = c.execute(text("""
            SELECT t.created_at, p.name, v.sku, t.txn_type, t.on_hand_delta, t.reserved_delta, t.on_hand_after, t.reason
            FROM inventory_transactions t JOIN product_variants v ON v.id=t.variant_id JOIN products p ON p.id=v.product_id
            WHERE p.vendor_id=:v ORDER BY t.created_at DESC, t.id DESC LIMIT 15"""), {"v": g.vendor["id"]}).mappings().all()
    return render_template("vendor/inventory.html", rows=rows, history=history, low_only=low_only)


@vendor_bp.route("/inventory/adjust", methods=["POST"])
@vendor_required
def inventory_adjust():
    try:
        variant_id = integer(form("variant_id"), "Variant", 1)
        mode = form("mode")
        reason = form("reason")
        with get_engine().begin() as c:
            if not c.execute(text("SELECT 1 FROM product_variants v JOIN products p ON p.id=v.product_id "
                                  "WHERE v.id=:x AND p.vendor_id=:v"), {"x": variant_id, "v": g.vendor["id"]}).first():
                raise FormError("Product variant not found.")
            c.execute(text("INSERT INTO inventory(variant_id) VALUES (:x) ON CONFLICT DO NOTHING"), {"x": variant_id})
            inv = c.execute(text("SELECT quantity_on_hand, quantity_reserved FROM inventory WHERE variant_id=:x FOR UPDATE"),
                            {"x": variant_id}).mappings().first()
            if mode == "threshold":
                c.execute(text("UPDATE inventory SET low_stock_threshold=:t, updated_at=now() WHERE variant_id=:x"),
                          {"t": integer(form("threshold"), "Threshold", 0), "x": variant_id})
                flash("Low-stock threshold updated.", "success")
                return redirect(url_for("vendor.inventory"))
            qty = integer(form("quantity"), "Quantity")
            if mode == "restock":
                if qty <= 0:
                    raise FormError("Restock quantity must be positive.")
                delta = qty
            elif mode == "write_off":
                if qty <= 0:
                    raise FormError("Write-off quantity must be positive.")
                delta = -qty
            elif mode == "adjustment":
                delta = qty
            else:
                raise FormError("Invalid adjustment type.")
            if delta == 0:
                raise FormError("Quantity cannot be zero.")
            if mode in ("adjustment", "write_off") and not reason:
                raise FormError("A reason is required for adjustments and write-offs.")
            new_on_hand = inv["quantity_on_hand"] + delta
            if new_on_hand < inv["quantity_reserved"]:
                raise FormError(f"Cannot reduce stock below reserved units ({inv['quantity_reserved']}).")
            c.execute(text("UPDATE inventory SET quantity_on_hand=:q, updated_at=now() WHERE variant_id=:x"),
                      {"q": new_on_hand, "x": variant_id})
            c.execute(text(
                "INSERT INTO inventory_transactions(variant_id, txn_type, on_hand_delta, reserved_delta, on_hand_after, "
                "reserved_after, reason, created_by) VALUES (:x,:t,:d,0,:oa,:ra,:r,:u)"),
                {"x": variant_id, "t": mode, "d": delta, "oa": new_on_hand, "ra": inv["quantity_reserved"],
                 "r": reason or None, "u": actor_id()})
        flash("Stock updated.", "success")
    except FormError as e:
        flash(str(e), "danger")
    except SQLAlchemyError as e:
        db_error(e, "inventory adjust")
    return redirect(url_for("vendor.inventory"))


# ---------------------------------------------------------------- 6. orders
@vendor_bp.route("/orders")
@vendor_required
def orders():
    status = request.args.get("status", "")
    page = max(request.args.get("page", 1, type=int), 1)
    p = {"v": g.vendor["id"], "lim": PAGE_SIZE + 1, "off": (page - 1) * PAGE_SIZE}
    cond = ""
    if status in ORDER_FLOW or status in ("delivered", "cancelled", "returned", "refunded", "return_requested"):
        cond, p["st"] = "AND s.status=:st", status
    with get_engine().connect() as c:
        subs = c.execute(text(f"""
            SELECT s.id, s.sub_order_number, s.status, s.subtotal_amount, s.total_amount, s.created_at,
                   o.order_number, o.placed_at, o.ship_name, o.ship_phone, o.ship_line1, o.ship_line2,
                   o.ship_city, o.ship_state, o.ship_postal_code
            FROM sub_orders s JOIN orders o ON o.id=s.order_id
            WHERE s.vendor_id=:v AND s.status <> 'pending_payment' {cond}
            ORDER BY s.created_at DESC LIMIT :lim OFFSET :off"""), p).mappings().all()
        has_next, subs = len(subs) > PAGE_SIZE, subs[:PAGE_SIZE]
        items = {}
        if subs:
            for r in c.execute(text("SELECT sub_order_id, product_name, sku, quantity, unit_price, line_total, status "
                                    "FROM order_items WHERE sub_order_id IN :ids ORDER BY id")
                               .bindparams(bindparam("ids", expanding=True)), {"ids": [s["id"] for s in subs]}).mappings():
                items.setdefault(r["sub_order_id"], []).append(r)
    return render_template("vendor/orders.html", subs=subs, items=items, flow=ORDER_FLOW, status=status,
                           page=page, has_next=has_next)


@vendor_bp.route("/orders/<int:sub_order_id>/status", methods=["POST"])
@vendor_required
def order_status(sub_order_id):
    new = form("new_status")
    try:
        with get_engine().begin() as c:
            so = c.execute(text("SELECT id, status FROM sub_orders WHERE id=:s AND vendor_id=:v FOR UPDATE"),
                           {"s": sub_order_id, "v": g.vendor["id"]}).mappings().first()
            if not so:
                raise FormError("Order not found.")
            if new not in ORDER_FLOW.get(so["status"], ()):
                raise FormError(f"Cannot move order from {so['status']} to {new}.")
            note = form("note") or None
            if new == "cancelled" and not note:
                raise FormError("Please give a reason for cancelling.")
            if new == "shipped":
                carrier, tracking = form("carrier"), form("tracking_number")
                if not carrier or not tracking:
                    raise FormError("Carrier and tracking number are required to ship.")
                sid = c.execute(text("INSERT INTO shipments(sub_order_id, carrier, tracking_number, status, shipped_at) "
                                     "VALUES (:s,:c,:t,'in_transit',now()) RETURNING id"),
                                {"s": sub_order_id, "c": carrier, "t": tracking}).scalar()
                c.execute(text("INSERT INTO shipment_items(shipment_id, order_item_id, quantity) "
                               "SELECT :sh, id, quantity FROM order_items WHERE sub_order_id=:s AND status<>'cancelled'"),
                          {"sh": sid, "s": sub_order_id})
                note = note or f"{carrier} {tracking}"
            if new == "out_for_delivery":
                c.execute(text("UPDATE shipments SET status='out_for_delivery' WHERE sub_order_id=:s"), {"s": sub_order_id})
            if new == "delivered":
                c.execute(text("UPDATE sub_orders SET delivered_at=now(), return_window_ends_at = now() + make_interval("
                               "days => COALESCE((SELECT MAX(return_window_days) FROM order_items WHERE sub_order_id=:s),7)) "
                               "WHERE id=:s"), {"s": sub_order_id})
                c.execute(text("UPDATE order_items SET status='delivered' WHERE sub_order_id=:s AND status='ordered'"),
                          {"s": sub_order_id})
                c.execute(text("UPDATE shipments SET status='delivered', delivered_at=now() WHERE sub_order_id=:s"),
                          {"s": sub_order_id})
            if new == "cancelled":
                c.execute(text("UPDATE order_items SET status='cancelled' WHERE sub_order_id=:s AND status='ordered'"),
                          {"s": sub_order_id})
            c.execute(text("UPDATE sub_orders SET status=:n WHERE id=:s"), {"n": new, "s": sub_order_id})
            if WRITE_HISTORY_IN_APP:
                c.execute(text("INSERT INTO sub_order_status_history(sub_order_id, old_status, new_status, note, changed_by) "
                               "VALUES (:s,:o,:n,:note,:u)"),
                          {"s": sub_order_id, "o": so["status"], "n": new, "note": note, "u": actor_id()})
        flash(f"Order marked as {new.replace('_', ' ')}.", "success")
    except FormError as e:
        flash(str(e), "danger")
    except SQLAlchemyError as e:
        db_error(e, "order status")
    return redirect(url_for("vendor.orders"))


# ---------------------------------------------------------------- 7. sales
@vendor_bp.route("/sales")
@vendor_required
def sales():
    days = request.args.get("days", 30, type=int)
    days = days if days in (7, 30, 90, 365) else 30
    p = {"v": g.vendor["id"], "d": days, "paid": list(SALES_STATUSES)}
    paid = bindparam("paid", expanding=True)
    with get_engine().connect() as c:
        summary = c.execute(text("""
            SELECT COUNT(*) AS orders, COALESCE(SUM(subtotal_amount),0) AS sales, COALESCE(SUM(tax_amount),0) AS tax,
                   COALESCE(SUM(total_amount),0) AS total
            FROM sub_orders WHERE vendor_id=:v AND status IN :paid
              AND created_at >= now() - make_interval(days => :d)""").bindparams(paid), p).mappings().first()
        daily = c.execute(text("""
            SELECT created_at::date AS day, COUNT(*) AS orders, SUM(subtotal_amount) AS sales
            FROM sub_orders WHERE vendor_id=:v AND status IN :paid AND created_at >= now() - make_interval(days => :d)
            GROUP BY 1 ORDER BY 1 DESC""").bindparams(paid), p).mappings().all()
        top = c.execute(text("""
            SELECT oi.product_name, oi.sku, SUM(oi.quantity) AS units, SUM(oi.quantity*oi.unit_price) AS revenue
            FROM order_items oi JOIN sub_orders s ON s.id=oi.sub_order_id
            WHERE s.vendor_id=:v AND s.status IN :paid AND oi.status<>'cancelled'
              AND s.created_at >= now() - make_interval(days => :d)
            GROUP BY oi.product_name, oi.sku ORDER BY revenue DESC LIMIT 10""").bindparams(paid), p).mappings().all()
        ledger = c.execute(text("""
            SELECT COALESCE(SUM(gross_amount),0) AS gross, COALESCE(SUM(commission_amount),0) AS commission,
                   COALESCE(SUM(vendor_earning),0) AS earning FROM vendor_commissions WHERE vendor_id=:v"""),
                           {"v": g.vendor["id"]}).mappings().first()
    return render_template("vendor/sales.html", summary=summary, daily=daily, top=top, ledger=ledger, days=days)


# ---------------------------------------------------------------- 8. store profile
@vendor_bp.route("/store-profile", methods=["GET", "POST"])
@vendor_required
def store_profile():
    vid = g.vendor["id"]
    if request.method == "POST":
        action = form("action")
        try:
            with get_engine().begin() as c:
                if action == "profile":
                    gst, pan, ifsc = form("gst_number").upper() or None, form("pan_number").upper() or None, form("bank_ifsc").upper()
                    for k in ("business_name", "legal_name", "support_email", "support_phone", "bank_account_holder"):
                        if not form(k):
                            raise FormError(k.replace("_", " ").capitalize() + " is required.")
                    if gst and len(gst) != 15:
                        raise FormError("GST number must be exactly 15 characters.")
                    if pan and len(pan) != 10:
                        raise FormError("PAN must be exactly 10 characters.")
                    if len(ifsc) != 11:
                        raise FormError("IFSC must be exactly 11 characters.")
                    c.execute(text("""UPDATE vendors SET business_name=:bn, legal_name=:ln, gst_number=:g, pan_number=:p,
                                      support_email=:se, support_phone=:sp, bank_account_holder=:bah, bank_ifsc=:i WHERE id=:v"""),
                              {"bn": form("business_name"), "ln": form("legal_name"), "g": gst, "p": pan,
                               "se": form("support_email"), "sp": form("support_phone"),
                               "bah": form("bank_account_holder"), "i": ifsc, "v": vid})
                    if form("bank_account_number"):
                        if not form("bank_account_number").isdigit():
                            raise FormError("Bank account number must contain digits only.")
                        _store_bank_number(c, vid, form("bank_account_number"))
                    flash("Store profile saved.", "success")
                elif action == "address":
                    atype = form("address_type")
                    if atype not in ("registered", "pickup"):
                        raise FormError("Invalid address type.")
                    if not all(form(k) for k in ("line1", "city", "state")) or not re.fullmatch(r"[0-9]{6}", form("postal_code")):
                        raise FormError("Address line 1, city, state and a 6-digit postal code are required.")
                    args = {"v": vid, "t": atype, "l1": form("line1"), "l2": form("line2") or None, "c": form("city"),
                            "s": form("state"), "p": form("postal_code")}
                    n = c.execute(text("UPDATE vendor_addresses SET line1=:l1, line2=:l2, city=:c, state=:s, postal_code=:p "
                                       "WHERE vendor_id=:v AND address_type=:t AND is_default"), args).rowcount
                    if not n:
                        c.execute(text("INSERT INTO vendor_addresses(vendor_id, address_type, line1, line2, city, state, "
                                       "postal_code, is_default) VALUES (:v,:t,:l1,:l2,:c,:s,:p,true)"), args)
                    flash("Address saved.", "success")
                elif action == "document":
                    if form("doc_type") not in ("gst_certificate", "pan_card", "bank_proof", "business_license", "id_proof"):
                        raise FormError("Choose a valid document type.")
                    path = save_upload(request.files.get("document"), ALLOWED_DOC, "vendor_docs")
                    if not path:
                        raise FormError("Please choose a file to upload.")
                    c.execute(text("INSERT INTO vendor_documents(vendor_id, doc_type, file_path) VALUES (:v,:t,:f)"),
                              {"v": vid, "t": form("doc_type"), "f": path})
                    flash("Document uploaded for verification.", "success")
                else:
                    raise FormError("Unknown action.")
        except FormError as e:
            flash(str(e), "danger")
        except SQLAlchemyError as e:
            db_error(e, "store profile")
        return redirect(url_for("vendor.store_profile"))
    with get_engine().connect() as c:
        profile = c.execute(text("""SELECT id, business_name, legal_name, gst_number, pan_number, support_email::text AS support_email,
                support_phone, bank_account_holder, bank_ifsc, (bank_account_number IS NOT NULL) AS has_bank_number,
                status, status_reason, approved_at, created_at FROM vendors WHERE id=:v"""), {"v": vid}).mappings().first()
        addresses = {r["address_type"]: r for r in c.execute(text(
            "SELECT * FROM vendor_addresses WHERE vendor_id=:v AND is_default"), {"v": vid}).mappings()}
        documents = c.execute(text("SELECT doc_type, status, rejection_reason, uploaded_at FROM vendor_documents "
                                   "WHERE vendor_id=:v ORDER BY uploaded_at DESC"), {"v": vid}).mappings().all()
    return render_template("vendor/store_profile.html", profile=profile, addresses=addresses, documents=documents)


# ---------------------------------------------------------------- 9. payouts
@vendor_bp.route("/payouts")
@vendor_required
def payouts():
    with get_engine().connect() as c:
        earnings = {r["status"]: r["amt"] for r in c.execute(text(
            "SELECT status, COALESCE(SUM(vendor_earning),0) AS amt FROM vendor_commissions WHERE vendor_id=:v GROUP BY status"),
            {"v": g.vendor["id"]}).mappings()}
        rows = c.execute(text("""
            SELECT vp.id, b.batch_number, b.period_start, b.period_end, vp.gross_amount, vp.commission_total,
                   vp.net_amount, vp.status, vp.transfer_reference, vp.paid_at
            FROM vendor_payouts vp JOIN payout_batches b ON b.id=vp.batch_id
            WHERE vp.vendor_id=:v ORDER BY b.period_end DESC, vp.id DESC"""), {"v": g.vendor["id"]}).mappings().all()
    return render_template("vendor/payouts.html", earnings=earnings, rows=rows)