import os, re, uuid, secrets, logging
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
from flask import (Blueprint, render_template, request, redirect, url_for,
                   session, g, flash, abort)
from sqlalchemy import text, create_engine
from sqlalchemy.exc import IntegrityError

try:
    from database import engine            # same engine the vendor module uses
except Exception:
    engine = create_engine(os.getenv('DATABASE_URL'), pool_pre_ping=True)

customer_bp = Blueprint('customer', __name__, url_prefix='/customer')
log = logging.getLogger(__name__)
LOGIN_URL = '/login'            # <-- change to your real login route
WRITE_HISTORY_IN_APP = True     # set False if a DB trigger already writes sub_order_status_history
PER_PAGE = 12
D = Decimal
def money(x): return D(x).quantize(D('0.01'), ROUND_HALF_UP)

# ---------- db helpers ----------
def rows(sql, **p):
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(text(sql), p)]
def one(sql, **p):
    r = rows(sql, **p); return r[0] if r else None
def val(sql, **p):
    with engine.connect() as c: return c.execute(text(sql), p).scalar()
def run(sql, **p):
    with engine.begin() as c: return c.execute(text(sql), p).rowcount

# ---------- filters / globals ----------
@customer_bp.app_template_filter('c_dt')
def c_dt(v, fmt='%d %b %Y, %I:%M %p'):
    return v.strftime(fmt) if v else '-'
@customer_bp.app_template_filter('c_inr')
def c_inr(v):
    v = money(v or 0); s, d = f"{abs(v):.2f}".split('.')
    if len(s) > 3: s = re.sub(r'(\d)(?=(\d\d)+$)', r'\1,', s[:-3]) + ',' + s[-3:]
    return ('-' if v < 0 else '') + '₹' + s + '.' + d
@customer_bp.app_template_filter('c_status')
def c_status(v): return (v or '').replace('_', ' ').title()
@customer_bp.app_template_filter('c_discount')
def c_discount(mrp, price):
    try: return int(round((D(mrp) - D(price)) * 100 / D(mrp))) if D(mrp) > 0 else 0
    except Exception: return 0
@customer_bp.app_template_filter('c_img')
def c_img(path):
    if not path: return url_for('static', filename='images/placeholder.svg')
    if path.startswith(('http://', 'https://')): return path
    return url_for('static', filename=path.lstrip('/'))
@customer_bp.app_template_global('csrf_token')
def csrf_token():
    if '_csrf' not in session: session['_csrf'] = secrets.token_hex(16)
    return session['_csrf']

# ---------- auth ----------
@customer_bp.before_request
def load_user():
    g.user = None
    uid = session.get('user_id')
    if uid:
        u = one("SELECT id,email,full_name,phone,status,created_at FROM users WHERE id=:i", i=uid)
        g.user = u if u and u['status'] == 'active' else None
    if request.method == 'POST':
        if not secrets.compare_digest(session.get('_csrf', ''), request.form.get('csrf_token', '')):
            abort(400)

def customer_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.user: return redirect(LOGIN_URL)
        roles = {r['name'] for r in rows("SELECT r.name FROM user_roles ur JOIN roles r ON r.id=ur.role_id WHERE ur.user_id=:u", u=g.user['id'])}
        if roles and 'customer' not in roles: abort(403)
        return f(*a, **k)
    return w

@customer_bp.app_context_processor
def counts():
    if not getattr(g, 'user', None) or request.blueprint != 'customer': return {}
    return dict(cart_count=val("SELECT COALESCE(SUM(quantity),0) FROM cart_items WHERE user_id=:u", u=g.user['id']),
                unread_count=val("SELECT count(*) FROM notifications WHERE user_id=:u AND NOT is_read", u=g.user['id']))

def back(default='customer.products'):
    ref = request.referrer
    return redirect(ref if ref and ref.startswith(request.host_url) else url_for(default))

# ---------- dashboard ----------
@customer_bp.route('/')
@customer_bp.route('/dashboard')
@customer_required
def dashboard():
    u = g.user['id']
    st = one("""SELECT count(DISTINCT o.id) total,
        count(*) FILTER (WHERE so.status IN ('pending_payment','confirmed','packed','shipped','out_for_delivery')) pending,
        count(*) FILTER (WHERE so.status='delivered') completed
        FROM orders o LEFT JOIN sub_orders so ON so.order_id=o.id WHERE o.customer_id=:u""", u=u)
    recent = rows("SELECT id,order_number,status,total_amount,placed_at FROM orders WHERE customer_id=:u ORDER BY placed_at DESC LIMIT 5", u=u)
    wl = val("SELECT count(*) FROM wishlist_items WHERE user_id=:u", u=u)
    return render_template('customer/dashboard.html', st=st, recent=recent, wl=wl)

# ---------- profile ----------
@customer_bp.route('/profile', methods=['GET', 'POST'])
@customer_required
def profile():
    if request.method == 'POST':
        name = request.form.get('full_name', '').strip(); phone = request.form.get('phone', '').strip() or None
        if not 1 <= len(name) <= 120: flash('Name must be 1-120 characters.', 'error')
        elif phone and not re.fullmatch(r'[6-9]\d{9}', phone): flash('Enter a valid 10-digit mobile number.', 'error')
        else:
            try:
                run("UPDATE users SET full_name=:n, phone=:p, updated_at=now() WHERE id=:u", n=name, p=phone, u=g.user['id'])
                flash('Profile updated.', 'success')
            except IntegrityError: flash('That phone number is already in use.', 'error')
            except Exception: log.exception('profile'); flash('Could not update profile.', 'error')
        return redirect(url_for('customer.profile'))
    return render_template('customer/profile.html')

# ---------- addresses ----------
@customer_bp.route('/addresses')
@customer_required
def addresses():
    return render_template('customer/addresses.html', addrs=rows(
        "SELECT * FROM user_addresses WHERE user_id=:u ORDER BY is_default DESC, id", u=g.user['id']))

@customer_bp.route('/addresses/save', methods=['POST'])
@customer_required
def address_save():
    f = request.form; u = g.user['id']
    d = {k: f.get(k, '').strip() for k in ('label', 'recipient_name', 'phone', 'line1', 'line2', 'city', 'state', 'postal_code')}
    if not all(d[k] for k in ('recipient_name', 'phone', 'line1', 'city', 'state', 'postal_code')):
        flash('Please fill all required fields.', 'error'); return back('customer.addresses')
    if not re.fullmatch(r'\d{6}', d['postal_code']): flash('PIN code must be 6 digits.', 'error'); return back('customer.addresses')
    if not re.fullmatch(r'[6-9]\d{9}', d['phone']): flash('Enter a valid 10-digit phone.', 'error'); return back('customer.addresses')
    aid = f.get('id', type=int); make_default = bool(f.get('is_default'))
    try:
        with engine.begin() as c:
            if aid:
                if not c.execute(text("SELECT 1 FROM user_addresses WHERE id=:a AND user_id=:u"), dict(a=aid, u=u)).first(): abort(404)
            first = c.execute(text("SELECT count(*) FROM user_addresses WHERE user_id=:u"), dict(u=u)).scalar() == 0
            if make_default or first:
                c.execute(text("UPDATE user_addresses SET is_default=false WHERE user_id=:u AND is_default"), dict(u=u))
            dflt = make_default or first
            if aid:
                c.execute(text("""UPDATE user_addresses SET label=:label,recipient_name=:recipient_name,phone=:phone,line1=:line1,line2=:line2,
                    city=:city,state=:state,postal_code=:postal_code,updated_at=now() WHERE id=:a AND user_id=:u"""), dict(d, a=aid, u=u))
                if dflt: c.execute(text("UPDATE user_addresses SET is_default=true WHERE id=:a AND user_id=:u"), dict(a=aid, u=u))
            else:
                c.execute(text("""INSERT INTO user_addresses(user_id,label,recipient_name,phone,line1,line2,city,state,postal_code,is_default)
                    VALUES(:u,:label,:recipient_name,:phone,:line1,:line2,:city,:state,:postal_code,:df)"""), dict(d, u=u, df=dflt))
        flash('Address saved.', 'success')
    except Exception as e:
        if hasattr(e, 'code') and e.code == 404: raise
        log.exception('addr'); flash('Could not save address.', 'error')
    return redirect(url_for('customer.addresses'))

@customer_bp.route('/addresses/<int:aid>/default', methods=['POST'])
@customer_required
def address_default(aid):
    u = g.user['id']
    with engine.begin() as c:
        if not c.execute(text("SELECT 1 FROM user_addresses WHERE id=:a AND user_id=:u"), dict(a=aid, u=u)).first(): abort(404)
        c.execute(text("UPDATE user_addresses SET is_default=false WHERE user_id=:u AND is_default"), dict(u=u))
        c.execute(text("UPDATE user_addresses SET is_default=true WHERE id=:a AND user_id=:u"), dict(a=aid, u=u))
    flash('Default address updated.', 'success'); return redirect(url_for('customer.addresses'))

@customer_bp.route('/addresses/<int:aid>/delete', methods=['POST'])
@customer_required
def address_delete(aid):
    u = g.user['id']
    with engine.begin() as c:
        r = c.execute(text("DELETE FROM user_addresses WHERE id=:a AND user_id=:u RETURNING is_default"), dict(a=aid, u=u)).first()
        if not r: abort(404)
        if r[0]: c.execute(text("UPDATE user_addresses SET is_default=true WHERE id=(SELECT id FROM user_addresses WHERE user_id=:u ORDER BY id LIMIT 1)"), dict(u=u))
    flash('Address deleted.', 'success'); return redirect(url_for('customer.addresses'))

# ---------- browsing ----------
def wl_ids():
    return {r['product_id'] for r in rows("SELECT product_id FROM wishlist_items WHERE user_id=:u", u=g.user['id'])} if g.user else set()

SORTS = {'new': 'p.id DESC', 'low': 'bv.selling_price ASC', 'high': 'bv.selling_price DESC', 'rating': 'p.avg_rating DESC'}
@customer_bp.route('/products')
@customer_required
def products():
    a = request.args; page = max(a.get('page', 1, type=int), 1)
    where, p = ["p.status='active'"], {}
    if a.get('q', '').strip(): where.append("p.name ILIKE :q"); p['q'] = f"%{a['q'].strip()}%"
    if a.get('category', type=int): where.append("(c.id=:cat OR c.parent_id=:cat)"); p['cat'] = a.get('category', type=int)
    if a.get('min', type=float) is not None: where.append("bv.selling_price>=:mn"); p['mn'] = a.get('min', type=float)
    if a.get('max', type=float) is not None: where.append("bv.selling_price<=:mx"); p['mx'] = a.get('max', type=float)
    frm = """FROM products p JOIN vendors v ON v.id=p.vendor_id AND v.status='approved'
      JOIN categories c ON c.id=p.category_id AND c.is_active
      JOIN LATERAL (SELECT pv.selling_price,pv.mrp FROM product_variants pv JOIN inventory i ON i.variant_id=pv.id
          WHERE pv.product_id=p.id AND pv.is_active AND i.quantity_on_hand-i.quantity_reserved>0
          ORDER BY pv.selling_price LIMIT 1) bv ON true WHERE """ + " AND ".join(where)
    total = val("SELECT count(*) " + frm, **p)
    items = rows("""SELECT p.id,p.name,p.avg_rating,c.name category,v.business_name vendor,bv.selling_price price,bv.mrp,
        (SELECT storage_path FROM product_images im WHERE im.product_id=p.id ORDER BY im.is_primary DESC,im.sort_order LIMIT 1) img """
        + frm + f" ORDER BY {SORTS.get(a.get('sort'), SORTS['new'])} LIMIT :l OFFSET :o", l=PER_PAGE, o=(page - 1) * PER_PAGE, **p)
    cats = rows("SELECT id,name,parent_id FROM categories WHERE is_active ORDER BY name")
    return render_template('customer/products.html', items=items, cats=cats, page=page,
                           pages=max((total + PER_PAGE - 1) // PER_PAGE, 1), total=total, wl=wl_ids(), a=a)

@customer_bp.route('/products/<int:pid>')
@customer_required
def product_details(pid):
    p = one("""SELECT p.*,c.name category,v.business_name vendor,b.name brand FROM products p
        JOIN vendors v ON v.id=p.vendor_id AND v.status='approved' JOIN categories c ON c.id=p.category_id
        LEFT JOIN brands b ON b.id=p.brand_id WHERE p.id=:p AND p.status='active'""", p=pid)
    if not p: abort(404)
    variants = rows("""SELECT pv.id,pv.sku,pv.attributes,pv.mrp,pv.selling_price,i.quantity_on_hand-i.quantity_reserved avail
        FROM product_variants pv JOIN inventory i ON i.variant_id=pv.id WHERE pv.product_id=:p AND pv.is_active ORDER BY pv.selling_price""", p=pid)
    imgs = rows("SELECT storage_path,alt_text FROM product_images WHERE product_id=:p ORDER BY is_primary DESC,sort_order", p=pid)
    return render_template('customer/product_details.html', p=p, variants=variants, imgs=imgs, in_wl=pid in wl_ids())

# ---------- cart ----------
def cart_lines(c, uid, lock=False):
    sql = """SELECT ci.variant_id,ci.quantity,pv.sku,pv.selling_price,pv.mrp,pv.attributes,pv.is_active,
      p.id product_id,p.name,p.status pstatus,p.vendor_id,v.business_name,v.status vstatus,
      cat.id category_id,cat.tax_rate,cat.return_window_days,i.quantity_on_hand-i.quantity_reserved avail,
      (SELECT storage_path FROM product_images im WHERE im.product_id=p.id ORDER BY im.is_primary DESC,im.sort_order LIMIT 1) img
      FROM cart_items ci JOIN product_variants pv ON pv.id=ci.variant_id JOIN products p ON p.id=pv.product_id
      JOIN vendors v ON v.id=p.vendor_id JOIN categories cat ON cat.id=p.category_id JOIN inventory i ON i.variant_id=pv.id
      WHERE ci.user_id=:u ORDER BY ci.added_at""" + (" FOR UPDATE OF i" if lock else "")
    out = []
    for r in c.execute(text(sql), dict(u=uid)):
        l = dict(r._mapping)
        l['ok'] = l['pstatus'] == 'active' and l['vstatus'] == 'approved' and l['is_active'] and l['avail'] >= l['quantity']
        l['sub'] = money(l['selling_price'] * l['quantity'])
        l['tax'] = money(l['sub'] * l['tax_rate'] / 100)
        out.append(l)
    return out

def sellable(variant_id):
    return one("""SELECT pv.id,i.quantity_on_hand-i.quantity_reserved avail FROM product_variants pv JOIN products p ON p.id=pv.product_id
        JOIN vendors v ON v.id=p.vendor_id JOIN inventory i ON i.variant_id=pv.id
        WHERE pv.id=:v AND pv.is_active AND p.status='active' AND v.status='approved'""", v=variant_id)

@customer_bp.route('/cart')
@customer_required
def cart():
    with engine.connect() as c: lines = cart_lines(c, g.user['id'])
    return render_template('customer/cart.html', lines=lines, total=sum((l['sub'] for l in lines), D(0)))

@customer_bp.route('/cart/add', methods=['POST'])
@customer_required
def cart_add():
    vid = request.form.get('variant_id', type=int); qty = request.form.get('quantity', 1, type=int)
    s = sellable(vid) if vid else None
    if not s: flash('This product is unavailable.', 'error')
    elif not 1 <= qty <= 10: flash('Quantity must be between 1 and 10.', 'error')
    else:
        cur = val("SELECT quantity FROM cart_items WHERE user_id=:u AND variant_id=:v", u=g.user['id'], v=vid) or 0
        new = min(cur + qty, 10)
        if new > s['avail']: flash(f"Only {s['avail']} in stock.", 'error')
        else:
            run("""INSERT INTO cart_items(user_id,variant_id,quantity) VALUES(:u,:v,:q)
                   ON CONFLICT (user_id,variant_id) DO UPDATE SET quantity=:q, updated_at=now()""", u=g.user['id'], v=vid, q=new)
            flash('Added to cart.', 'success')
    return back()

@customer_bp.route('/cart/update', methods=['POST'])
@customer_required
def cart_update():
    vid = request.form.get('variant_id', type=int); qty = request.form.get('quantity', type=int)
    s = sellable(vid) if vid else None
    if qty is None or not 1 <= qty <= 10: flash('Quantity must be between 1 and 10.', 'error')
    elif not s or qty > s['avail']: flash('Requested quantity not available.', 'error')
    else: run("UPDATE cart_items SET quantity=:q,updated_at=now() WHERE user_id=:u AND variant_id=:v", q=qty, u=g.user['id'], v=vid)
    return redirect(url_for('customer.cart'))

@customer_bp.route('/cart/remove', methods=['POST'])
@customer_required
def cart_remove():
    run("DELETE FROM cart_items WHERE user_id=:u AND variant_id=:v", u=g.user['id'], v=request.form.get('variant_id', type=int))
    return redirect(url_for('customer.cart'))

# ---------- wishlist ----------
@customer_bp.route('/wishlist')
@customer_required
def wishlist():
    items = rows("""SELECT p.id,p.name,v.business_name vendor,bv.selling_price price,bv.mrp,bv.id variant_id,
        (SELECT storage_path FROM product_images im WHERE im.product_id=p.id ORDER BY im.is_primary DESC,im.sort_order LIMIT 1) img
        FROM wishlist_items w JOIN products p ON p.id=w.product_id JOIN vendors v ON v.id=p.vendor_id
        LEFT JOIN LATERAL (SELECT pv.id,pv.selling_price,pv.mrp FROM product_variants pv JOIN inventory i ON i.variant_id=pv.id
           WHERE pv.product_id=p.id AND pv.is_active AND i.quantity_on_hand-i.quantity_reserved>0 ORDER BY pv.selling_price LIMIT 1) bv ON true
        WHERE w.user_id=:u ORDER BY w.added_at DESC""", u=g.user['id'])
    return render_template('customer/wishlist.html', items=items)

@customer_bp.route('/wishlist/toggle', methods=['POST'])
@customer_required
def wishlist_toggle():
    pid = request.form.get('product_id', type=int); u = g.user['id']
    if not val("SELECT 1 FROM products WHERE id=:p AND status='active'", p=pid): abort(404)
    if run("DELETE FROM wishlist_items WHERE user_id=:u AND product_id=:p", u=u, p=pid): flash('Removed from wishlist.', 'success')
    else:
        run("INSERT INTO wishlist_items(user_id,product_id) VALUES(:u,:p) ON CONFLICT DO NOTHING", u=u, p=pid); flash('Added to wishlist.', 'success')
    return back()

@customer_bp.route('/wishlist/move', methods=['POST'])
@customer_required
def wishlist_move():
    pid = request.form.get('product_id', type=int); u = g.user['id']
    v = one("""SELECT pv.id FROM product_variants pv JOIN products p ON p.id=pv.product_id JOIN vendors vd ON vd.id=p.vendor_id
        JOIN inventory i ON i.variant_id=pv.id WHERE pv.product_id=:p AND pv.is_active AND p.status='active' AND vd.status='approved'
        AND i.quantity_on_hand-i.quantity_reserved>0 ORDER BY pv.selling_price LIMIT 1""", p=pid)
    if not v: flash('Out of stock right now.', 'error')
    else:
        with engine.begin() as c:
            c.execute(text("INSERT INTO cart_items(user_id,variant_id,quantity) VALUES(:u,:v,1) ON CONFLICT (user_id,variant_id) DO NOTHING"), dict(u=u, v=v['id']))
            c.execute(text("DELETE FROM wishlist_items WHERE user_id=:u AND product_id=:p"), dict(u=u, p=pid))
        flash('Moved to cart.', 'success')
    return redirect(url_for('customer.wishlist'))

# ---------- checkout ----------
class CheckoutError(Exception): pass

@customer_bp.route('/checkout', methods=['GET', 'POST'])
@customer_required
def checkout():
    u = g.user['id']
    if request.method == 'GET':
        with engine.connect() as c: lines = cart_lines(c, u)
        if not lines: flash('Your cart is empty.', 'error'); return redirect(url_for('customer.cart'))
        sub = sum((l['sub'] for l in lines), D(0)); tax = sum((l['tax'] for l in lines), D(0))
        addrs = rows("SELECT * FROM user_addresses WHERE user_id=:u ORDER BY is_default DESC,id", u=u)
        return render_template('customer/checkout.html', lines=lines, addrs=addrs, sub=sub, tax=tax, ship=D(0), total=sub + tax,
                               bad=[l for l in lines if not l['ok']])
    aid = request.form.get('address_id', type=int); method = request.form.get('method')
    if method not in ('card', 'upi', 'netbanking', 'wallet'): flash('Select a payment method.', 'error'); return redirect(url_for('customer.checkout'))
    try:
        with engine.begin() as c:
            lines = cart_lines(c, u, lock=True)
            if not lines: raise CheckoutError('Your cart is empty.')
            for l in lines:
                if not l['ok']: raise CheckoutError(f"'{l['name']}' is unavailable in the requested quantity.")
            a = c.execute(text("SELECT * FROM user_addresses WHERE id=:a AND user_id=:u"), dict(a=aid, u=u)).mappings().first()
            if not a: raise CheckoutError('Select a valid delivery address.')
            now = datetime.now().astimezone(); ono = f"ORD-{now:%Y%m%d}-{secrets.randbelow(10**6):06d}"
            sub = sum((l['sub'] for l in lines), D(0)); tax = sum((l['tax'] for l in lines), D(0)); ship = D(0); total = sub + tax + ship
            oid = c.execute(text("""INSERT INTO orders(order_number,customer_id,status,subtotal_amount,tax_amount,shipping_amount,total_amount,
                ship_name,ship_phone,ship_line1,ship_line2,ship_city,ship_state,ship_postal_code,payment_due_at)
                VALUES(:n,:u,'pending_payment',:s,:t,:sh,:tot,:nm,:ph,:l1,:l2,:ci,:st,:pc,:due) RETURNING id"""),
                dict(n=ono, u=u, s=sub, t=tax, sh=ship, tot=total, nm=a['recipient_name'], ph=a['phone'], l1=a['line1'], l2=a['line2'],
                     ci=a['city'], st=a['state'], pc=a['postal_code'], due=now + timedelta(minutes=30))).scalar()
            pay = c.execute(text("""INSERT INTO payments(order_id,amount,method,status,idempotency_key) VALUES(:o,:a,:m,'pending',:k) RETURNING id"""),
                            dict(o=oid, a=total, m=method, k=str(uuid.uuid4()))).scalar()
            by_vendor = {}
            for l in lines: by_vendor.setdefault(l['vendor_id'], []).append(l)
            subs = []
            for n, (vid, vl) in enumerate(by_vendor.items(), 1):
                vs = sum((l['sub'] for l in vl), D(0)); vt = sum((l['tax'] for l in vl), D(0))
                sid = c.execute(text("""INSERT INTO sub_orders(sub_order_number,order_id,vendor_id,status,subtotal_amount,tax_amount,shipping_amount,total_amount)
                    VALUES(:sn,:o,:v,'pending_payment',:s,:t,0,:tot) RETURNING id"""), dict(sn=f"{ono}-S{n}", o=oid, v=vid, s=vs, t=vt, tot=vs + vt)).scalar()
                subs.append(sid)
                if WRITE_HISTORY_IN_APP:
                    c.execute(text("INSERT INTO sub_order_status_history(sub_order_id,old_status,new_status,note,changed_by) VALUES(:s,NULL,'pending_payment','Order placed',:u)"), dict(s=sid, u=u))
                for l in vl:
                    oi = c.execute(text("""INSERT INTO order_items(sub_order_id,variant_id,product_name,sku,quantity,unit_price,tax_rate,tax_amount,line_total,return_window_days)
                        VALUES(:s,:v,:nm,:sku,:q,:p,:tr,:ta,:lt,:rw) RETURNING id"""),
                        dict(s=sid, v=l['variant_id'], nm=l['name'], sku=l['sku'], q=l['quantity'], p=l['selling_price'], tr=l['tax_rate'],
                             ta=l['tax'], lt=l['sub'] + l['tax'], rw=l['return_window_days'])).scalar()
                    l['oi'] = oi
                    r = c.execute(text("""UPDATE inventory SET quantity_reserved=quantity_reserved+:q,updated_at=now()
                        WHERE variant_id=:v AND quantity_on_hand-quantity_reserved>=:q RETURNING quantity_on_hand,quantity_reserved"""),
                        dict(q=l['quantity'], v=l['variant_id'])).first()
                    if not r: raise CheckoutError(f"'{l['name']}' just went out of stock.")
                    c.execute(text("""INSERT INTO inventory_transactions(variant_id,txn_type,on_hand_delta,reserved_delta,on_hand_after,reserved_after,order_item_id,created_by)
                        VALUES(:v,'reserve',0,:q,:oh,:rs,:oi,:u)"""), dict(v=l['variant_id'], q=l['quantity'], oh=r[0], rs=r[1], oi=oi, u=u))
            # simulated gateway: always succeeds
            c.execute(text("INSERT INTO payment_transactions(payment_id,txn_type,amount,status,gateway_txn_id) VALUES(:p,'authorize',:a,'success',:g)"),
                      dict(p=pay, a=total, g='SIM-' + uuid.uuid4().hex[:12]))
            ref = 'SIM-' + uuid.uuid4().hex[:16]
            c.execute(text("INSERT INTO payment_transactions(payment_id,txn_type,amount,status,gateway_txn_id) VALUES(:p,'capture',:a,'success',:g)"), dict(p=pay, a=total, g=ref))
            c.execute(text("UPDATE payments SET status='paid',gateway_reference=:g,paid_at=now(),updated_at=now() WHERE id=:p"), dict(g=ref, p=pay))
            c.execute(text("UPDATE orders SET status='paid',paid_at=now(),updated_at=now() WHERE id=:o"), dict(o=oid))
            for l in lines:   # confirm stock + commission snapshot
                r = c.execute(text("""UPDATE inventory SET quantity_on_hand=quantity_on_hand-:q,quantity_reserved=quantity_reserved-:q,updated_at=now()
                    WHERE variant_id=:v RETURNING quantity_on_hand,quantity_reserved"""), dict(q=l['quantity'], v=l['variant_id'])).first()
                c.execute(text("""INSERT INTO inventory_transactions(variant_id,txn_type,on_hand_delta,reserved_delta,on_hand_after,reserved_after,order_item_id,created_by)
                    VALUES(:v,'sale_confirm',:d,:d,:oh,:rs,:oi,:u)"""), dict(v=l['variant_id'], d=-l['quantity'], oh=r[0], rs=r[1], oi=l['oi'], u=u))
                rate = c.execute(text("""SELECT rate_percent FROM commission_policies WHERE effective_from<=current_date AND (effective_to IS NULL OR effective_to>current_date)
                    AND ((scope='vendor' AND vendor_id=:v) OR (scope='category' AND category_id=:c) OR scope='global')
                    ORDER BY CASE scope WHEN 'vendor' THEN 1 WHEN 'category' THEN 2 ELSE 3 END LIMIT 1"""), dict(v=l['vendor_id'], c=l['category_id'])).scalar() or D(0)
                comm = money(l['sub'] * rate / 100)
                c.execute(text("""INSERT INTO vendor_commissions(order_item_id,vendor_id,entry_type,gross_amount,commission_rate,commission_amount,vendor_earning,status)
                    VALUES(:oi,:v,'sale',:g,:r,:c,:e,'pending')"""), dict(oi=l['oi'], v=l['vendor_id'], g=l['sub'], r=rate, c=comm, e=l['sub'] - comm))
            for sid in subs:
                c.execute(text("UPDATE sub_orders SET status='confirmed',updated_at=now() WHERE id=:s"), dict(s=sid))
                if WRITE_HISTORY_IN_APP:
                    c.execute(text("INSERT INTO sub_order_status_history(sub_order_id,old_status,new_status,note,changed_by) VALUES(:s,'pending_payment','confirmed','Payment received',:u)"), dict(s=sid, u=u))
            c.execute(text("INSERT INTO notifications(user_id,type,title,body,entity_type,entity_id) VALUES(:u,'order_confirmed','Order confirmed',:b,'order',:o)"),
                      dict(u=u, b=f"Your order {ono} has been placed.", o=oid))
            for vid in by_vendor:
                c.execute(text("""INSERT INTO notifications(user_id,type,title,body,entity_type,entity_id)
                    SELECT user_id,'new_order','New order received',:b,'order',:o FROM vendors WHERE id=:v"""), dict(b=f"New order {ono}.", o=oid, v=vid))
            c.execute(text("DELETE FROM cart_items WHERE user_id=:u"), dict(u=u))
        flash('Order placed successfully!', 'success')
        return redirect(url_for('customer.order_details', oid=oid))
    except CheckoutError as e:
        flash(str(e), 'error')
    except Exception:
        log.exception('checkout failed'); flash('Could not place your order. Nothing was charged. Please try again.', 'error')
    return redirect(url_for('customer.checkout'))

# ---------- orders ----------
@customer_bp.route('/orders')
@customer_required
def orders():
    page = max(request.args.get('page', 1, type=int), 1)
    items = rows("""SELECT o.id,o.order_number,o.status,o.total_amount,o.placed_at,
        (SELECT string_agg(DISTINCT so.status,', ') FROM sub_orders so WHERE so.order_id=o.id) sub_statuses
        FROM orders o WHERE o.customer_id=:u ORDER BY o.placed_at DESC LIMIT 10 OFFSET :o""", u=g.user['id'], o=(page - 1) * 10)
    return render_template('customer/orders.html', items=items, page=page)

@customer_bp.route('/orders/<int:oid>')
@customer_required
def order_details(oid):
    o = one("SELECT * FROM orders WHERE id=:o AND customer_id=:u", o=oid, u=g.user['id'])
    if not o: abort(404)
    pay = one("SELECT method,status,paid_at,gateway_reference FROM payments WHERE order_id=:o ORDER BY id DESC LIMIT 1", o=oid)
    subs = rows("SELECT so.*,v.business_name vendor FROM sub_orders so JOIN vendors v ON v.id=so.vendor_id WHERE so.order_id=:o ORDER BY so.id", o=oid)
    for s in subs:
        s['items'] = rows("SELECT product_name,sku,quantity,unit_price,line_total,status FROM order_items WHERE sub_order_id=:s ORDER BY id", s=s['id'])
    return render_template('customer/order_details.html', o=o, pay=pay, subs=subs)

@customer_bp.route('/orders/sub/<int:sid>/cancel', methods=['POST'])
@customer_required
def sub_order_cancel(sid):
    u = g.user['id']
    with engine.begin() as c:
        s = c.execute(text("""SELECT so.id,so.status,so.order_id,so.vendor_id,so.sub_order_number FROM sub_orders so JOIN orders o ON o.id=so.order_id
            WHERE so.id=:s AND o.customer_id=:u FOR UPDATE OF so"""), dict(s=sid, u=u)).mappings().first()
        if not s: abort(404)
        if s['status'] not in ('pending_payment', 'confirmed'):
            flash('This order can no longer be cancelled (it has been packed or shipped).', 'error'); return back('customer.orders')
        for it in c.execute(text("SELECT id,variant_id,quantity FROM order_items WHERE sub_order_id=:s AND status='ordered'"), dict(s=sid)).mappings().all():
            r = c.execute(text("UPDATE inventory SET quantity_on_hand=quantity_on_hand+:q,updated_at=now() WHERE variant_id=:v RETURNING quantity_on_hand,quantity_reserved"),
                          dict(q=it['quantity'], v=it['variant_id'])).first()
            c.execute(text("""INSERT INTO inventory_transactions(variant_id,txn_type,on_hand_delta,reserved_delta,on_hand_after,reserved_after,order_item_id,created_by)
                VALUES(:v,'return_restock',:q,0,:oh,:rs,:oi,:u)"""), dict(v=it['variant_id'], q=it['quantity'], oh=r[0], rs=r[1], oi=it['id'], u=u))
        c.execute(text("UPDATE order_items SET status='cancelled' WHERE sub_order_id=:s"), dict(s=sid))
        c.execute(text("UPDATE sub_orders SET status='cancelled',updated_at=now() WHERE id=:s"), dict(s=sid))
        if WRITE_HISTORY_IN_APP:
            c.execute(text("INSERT INTO sub_order_status_history(sub_order_id,old_status,new_status,note,changed_by) VALUES(:s,:o,'cancelled','Cancelled by customer',:u)"), dict(s=sid, o=s['status'], u=u))
        c.execute(text("""INSERT INTO notifications(user_id,type,title,body,entity_type,entity_id)
            SELECT user_id,'order_cancelled','Order cancelled by customer',:b,'order',:o FROM vendors WHERE id=:v"""), dict(b=f"{s['sub_order_number']} was cancelled.", o=s['order_id'], v=s['vendor_id']))
    flash('Order cancelled. Stock released.', 'success')
    return redirect(url_for('customer.order_details', oid=s['order_id']))

# ---------- notifications ----------
@customer_bp.route('/notifications')
@customer_required
def notifications():
    return render_template('customer/notifications.html', items=rows(
        "SELECT * FROM notifications WHERE user_id=:u ORDER BY created_at DESC LIMIT 100", u=g.user['id']))

@customer_bp.route('/notifications/read', methods=['POST'])
@customer_required
def notifications_read():
    nid = request.form.get('id', type=int)
    if nid: run("UPDATE notifications SET is_read=true WHERE id=:i AND user_id=:u", i=nid, u=g.user['id'])
    else: run("UPDATE notifications SET is_read=true WHERE user_id=:u AND NOT is_read", u=g.user['id'])
    return redirect(url_for('customer.notifications'))