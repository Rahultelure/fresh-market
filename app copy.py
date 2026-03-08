"""
FreshBasket — Flask Backend
Run: python app.py
API docs at http://localhost:5000/api
"""

from flask import Flask, request, jsonify, render_template, send_from_directory
import sqlite3, json, os, hashlib, uuid
from datetime import datetime

app = Flask(__name__)
app.secret_key = "freshbasket-secret-2026"
DB = "instance/freshbasket.db"

# ─────────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    os.makedirs("instance", exist_ok=True)
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            name     TEXT NOT NULL,
            email    TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            address  TEXT,
            phone    TEXT,
            created  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS categories (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            icon TEXT,
            slug TEXT UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS products (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            category_id INTEGER REFERENCES categories(id),
            emoji       TEXT,
            description TEXT,
            weight      TEXT,
            price       REAL NOT NULL,
            old_price   REAL,
            stock       INTEGER DEFAULT 100,
            badge       TEXT,
            rating      REAL DEFAULT 4.5,
            reviews     INTEGER DEFAULT 0,
            active      INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS orders (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER REFERENCES users(id),
            guest_name TEXT,
            guest_email TEXT,
            address    TEXT NOT NULL,
            phone      TEXT NOT NULL,
            items      TEXT NOT NULL,  -- JSON
            subtotal   REAL NOT NULL,
            delivery   REAL DEFAULT 0,
            total      REAL NOT NULL,
            status     TEXT DEFAULT 'placed',  -- placed/confirmed/shipped/delivered/cancelled
            payment    TEXT DEFAULT 'cod',
            created    TEXT DEFAULT (datetime('now')),
            updated    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS cart (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            product_id INTEGER REFERENCES products(id),
            qty        INTEGER DEFAULT 1,
            added      TEXT DEFAULT (datetime('now')),
            UNIQUE(session_id, product_id)
        );

        CREATE TABLE IF NOT EXISTS wishlist (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            product_id INTEGER REFERENCES products(id),
            UNIQUE(session_id, product_id)
        );
    """)
    db.commit()
    _seed(db)
    db.close()

def _seed(db):
    if db.execute("SELECT COUNT(*) FROM products").fetchone()[0] > 0:
        return

    cats = [
        ("Vegetables", "🥦", "vegetables"),
        ("Fruits",     "🍎", "fruits"),
        ("Dairy",      "🥛", "dairy"),
        ("Meat & Fish","🥩", "meat-fish"),
        ("Bakery",     "🍞", "bakery"),
        ("Pantry",     "🧴", "pantry"),
    ]
    db.executemany("INSERT OR IGNORE INTO categories(name,icon,slug) VALUES(?,?,?)", cats)

    cid = {r["name"]: r["id"] for r in db.execute("SELECT id,name FROM categories")}

    products = [
        ("Organic Avocado",    cid["Fruits"],     "🥑", "Creamy, ripe Hass avocados",    "Pack of 2",  149,  199,  "organic", 4.8, 234),
        ("Fresh Strawberries", cid["Fruits"],     "🍓", "Sun-ripened sweet strawberries", "500g",        89,  None, "new",     4.7, 189),
        ("Broccoli Crown",     cid["Vegetables"], "🥦", "Fresh green broccoli crowns",    "400g",        55,   70,  "sale",    4.6, 156),
        ("Full Cream Milk",    cid["Dairy"],      "🥛", "Farm-fresh full-fat milk",       "1 Litre",     68,  None, None,      4.9, 521),
        ("Lemon (6 pcs)",      cid["Fruits"],     "🍋", "Juicy Eureka lemons",            "300g",        35,  None, "organic", 4.5,  98),
        ("Baby Carrots",       cid["Vegetables"], "🥕", "Tender baby carrots",            "500g",        45,   60,  "sale",    4.7, 210),
        ("Cheddar Cheese",     cid["Dairy"],      "🧀", "Aged sharp cheddar",             "200g",       185,  None, "new",     4.8, 143),
        ("Cherry Tomatoes",    cid["Vegetables"], "🍅", "Sweet vine cherry tomatoes",     "250g",        65,  None, None,      4.6, 177),
        ("Bananas",            cid["Fruits"],     "🍌", "Organic Cavendish bananas",      "6 pcs",       49,  None, "organic", 4.7, 302),
        ("Free Range Eggs",    cid["Dairy"],      "🥚", "Farm-fresh free range eggs",     "12 pcs",      95,  None, None,      4.9, 489),
        ("Blueberries",        cid["Fruits"],     "🫐", "Plump antioxidant blueberries",  "200g",       129,  159,  "sale",    4.8, 265),
        ("Red Onions",         cid["Vegetables"], "🧅", "Pungent red onions",             "1 kg",        38,  None, None,      4.4,  87),
        ("Whole Wheat Bread",  cid["Bakery"],     "🍞", "Stone-ground whole wheat loaf",  "400g",        65,   80,  "organic", 4.7, 198),
        ("Greek Yogurt",       cid["Dairy"],      "🫙", "Thick & creamy plain yogurt",    "400g",        89,  None, "new",     4.8, 312),
        ("Spinach",            cid["Vegetables"], "🥬", "Baby spinach leaves",            "200g",        45,  None, "organic", 4.6, 145),
        ("Mango",              cid["Fruits"],     "🥭", "Alphonso mangoes",               "2 pcs",      120,  150,  "sale",    4.9, 422),
    ]
    db.executemany("""
        INSERT INTO products(name,category_id,emoji,description,weight,price,old_price,badge,rating,reviews)
        VALUES(?,?,?,?,?,?,?,?,?,?)
    """, products)
    db.commit()

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def rows_to_list(rows):
    return [dict(r) for r in rows]

def ok(data=None, **kwargs):
    resp = {"success": True}
    if data is not None:
        resp["data"] = data
    resp.update(kwargs)
    return jsonify(resp)

def err(msg, code=400):
    return jsonify({"success": False, "error": msg}), code

# CORS headers (manual, no flask-cors needed)
@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
    return response

@app.route("/api/<path:p>", methods=["OPTIONS"])
def options(p):
    return "", 204

# ─────────────────────────────────────────────
# FRONTEND SERVE
# ─────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("static", "index.html")

# ─────────────────────────────────────────────
# CATEGORIES
# ─────────────────────────────────────────────
@app.route("/api/categories")
def get_categories():
    db = get_db()
    cats = rows_to_list(db.execute("""
        SELECT c.*, COUNT(p.id) as product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id AND p.active=1
        GROUP BY c.id
        ORDER BY c.name
    """))
    db.close()
    return ok(cats)

# ─────────────────────────────────────────────
# PRODUCTS
# ─────────────────────────────────────────────
@app.route("/api/products")
def get_products():
    db = get_db()
    q  = request.args.get("q", "").strip()
    cat = request.args.get("category", "").strip()
    badge = request.args.get("badge", "").strip()
    sort  = request.args.get("sort", "id")   # id | price_asc | price_desc | rating
    limit = min(int(request.args.get("limit", 50)), 100)
    offset = int(request.args.get("offset", 0))

    sql = """
        SELECT p.*, c.name AS category_name, c.icon AS category_icon
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.active = 1
    """
    params = []
    if q:
        sql += " AND (p.name LIKE ? OR p.description LIKE ? OR c.name LIKE ?)"
        params += [f"%{q}%", f"%{q}%", f"%{q}%"]
    if cat:
        sql += " AND (c.slug = ? OR c.name = ?)"
        params += [cat, cat]
    if badge:
        sql += " AND p.badge = ?"
        params.append(badge)

    order_map = {
        "price_asc":  "p.price ASC",
        "price_desc": "p.price DESC",
        "rating":     "p.rating DESC",
        "newest":     "p.id DESC",
    }
    sql += f" ORDER BY {order_map.get(sort, 'p.id')} LIMIT ? OFFSET ?"
    params += [limit, offset]

    products = rows_to_list(db.execute(sql, params))
    total = db.execute(
        "SELECT COUNT(*) FROM products p JOIN categories c ON c.id=p.category_id WHERE p.active=1"
    ).fetchone()[0]
    db.close()
    return ok(products, total=total)

@app.route("/api/products/<int:pid>")
def get_product(pid):
    db = get_db()
    p = db.execute("""
        SELECT p.*, c.name AS category_name
        FROM products p JOIN categories c ON c.id=p.category_id
        WHERE p.id=? AND p.active=1
    """, [pid]).fetchone()
    db.close()
    if not p:
        return err("Product not found", 404)
    return ok(dict(p))

# ─────────────────────────────────────────────
# CART  (session-based, no login needed)
# ─────────────────────────────────────────────
@app.route("/api/cart/<session_id>")
def get_cart(session_id):
    db = get_db()
    items = rows_to_list(db.execute("""
        SELECT c.product_id, c.qty,
               p.name, p.emoji, p.price, p.old_price, p.weight, p.stock
        FROM cart c JOIN products p ON p.id=c.product_id
        WHERE c.session_id=?
    """, [session_id]))
    subtotal = sum(i["price"] * i["qty"] for i in items)
    delivery = 0 if subtotal >= 499 else 49
    db.close()
    return ok(items, subtotal=round(subtotal, 2),
              delivery=delivery, total=round(subtotal + delivery, 2))

@app.route("/api/cart/<session_id>/add", methods=["POST"])
def add_to_cart(session_id):
    data = request.get_json() or {}
    pid  = data.get("product_id")
    qty  = int(data.get("qty", 1))
    if not pid:
        return err("product_id required")
    db = get_db()
    # check stock
    p = db.execute("SELECT stock FROM products WHERE id=? AND active=1", [pid]).fetchone()
    if not p:
        db.close(); return err("Product not found", 404)
    db.execute("""
        INSERT INTO cart(session_id, product_id, qty)
        VALUES(?,?,?)
        ON CONFLICT(session_id, product_id)
        DO UPDATE SET qty = qty + excluded.qty
    """, [session_id, pid, qty])
    db.commit()
    db.close()
    return ok(message="Added to cart")

@app.route("/api/cart/<session_id>/update", methods=["POST"])
def update_cart(session_id):
    data = request.get_json() or {}
    pid  = data.get("product_id")
    qty  = int(data.get("qty", 0))
    db   = get_db()
    if qty <= 0:
        db.execute("DELETE FROM cart WHERE session_id=? AND product_id=?", [session_id, pid])
    else:
        db.execute("UPDATE cart SET qty=? WHERE session_id=? AND product_id=?", [qty, session_id, pid])
    db.commit()
    db.close()
    return ok(message="Cart updated")

@app.route("/api/cart/<session_id>/clear", methods=["DELETE"])
def clear_cart(session_id):
    db = get_db()
    db.execute("DELETE FROM cart WHERE session_id=?", [session_id])
    db.commit(); db.close()
    return ok(message="Cart cleared")

# ─────────────────────────────────────────────
# WISHLIST
# ─────────────────────────────────────────────
@app.route("/api/wishlist/<session_id>")
def get_wishlist(session_id):
    db = get_db()
    items = rows_to_list(db.execute("""
        SELECT w.product_id, p.name, p.emoji, p.price, p.weight, p.rating
        FROM wishlist w JOIN products p ON p.id=w.product_id
        WHERE w.session_id=?
    """, [session_id]))
    db.close()
    return ok(items)

@app.route("/api/wishlist/<session_id>/toggle", methods=["POST"])
def toggle_wishlist(session_id):
    pid = (request.get_json() or {}).get("product_id")
    if not pid:
        return err("product_id required")
    db = get_db()
    existing = db.execute("SELECT id FROM wishlist WHERE session_id=? AND product_id=?", [session_id, pid]).fetchone()
    if existing:
        db.execute("DELETE FROM wishlist WHERE session_id=? AND product_id=?", [session_id, pid])
        action = "removed"
    else:
        db.execute("INSERT OR IGNORE INTO wishlist(session_id, product_id) VALUES(?,?)", [session_id, pid])
        action = "added"
    db.commit(); db.close()
    return ok(action=action)

# ─────────────────────────────────────────────
# ORDERS
# ─────────────────────────────────────────────
@app.route("/api/orders", methods=["POST"])
def place_order():
    data = request.get_json() or {}
    required = ["address", "phone", "items"]
    for f in required:
        if not data.get(f):
            return err(f"{f} is required")

    items = data["items"]
    if not isinstance(items, list) or not items:
        return err("items must be a non-empty list")

    # Recalculate total server-side
    db = get_db()
    subtotal = 0.0
    verified_items = []
    for item in items:
        pid = item.get("product_id")
        qty = int(item.get("qty", 1))
        p = db.execute("SELECT id,name,price,stock FROM products WHERE id=? AND active=1", [pid]).fetchone()
        if not p:
            db.close(); return err(f"Product {pid} not found")
        if p["stock"] < qty:
            db.close(); return err(f"Insufficient stock for {p['name']}")
        subtotal += p["price"] * qty
        verified_items.append({"product_id": pid, "name": p["name"], "price": p["price"], "qty": qty})

    delivery = 0 if subtotal >= 499 else 49
    total = subtotal + delivery

    # Deduct stock
    for item in verified_items:
        db.execute("UPDATE products SET stock = stock - ? WHERE id=?", [item["qty"], item["product_id"]])

    order_id = db.execute("""
        INSERT INTO orders(user_id, guest_name, guest_email, address, phone, items, subtotal, delivery, total, payment)
        VALUES(?,?,?,?,?,?,?,?,?,?)
    """, [
        data.get("user_id"),
        data.get("name", "Guest"),
        data.get("email", ""),
        data["address"],
        data["phone"],
        json.dumps(verified_items),
        round(subtotal, 2),
        delivery,
        round(total, 2),
        data.get("payment", "cod"),
    ]).lastrowid

    # Clear cart if session given
    if data.get("session_id"):
        db.execute("DELETE FROM cart WHERE session_id=?", [data["session_id"]])

    db.commit()
    order = dict(db.execute("SELECT * FROM orders WHERE id=?", [order_id]).fetchone())
    order["items"] = json.loads(order["items"])
    db.close()
    return ok(order, message="Order placed successfully!"), 201

@app.route("/api/orders/<int:oid>")
def get_order(oid):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id=?", [oid]).fetchone()
    db.close()
    if not order:
        return err("Order not found", 404)
    o = dict(order)
    o["items"] = json.loads(o["items"])
    return ok(o)

@app.route("/api/orders/<int:oid>/status", methods=["PUT"])
def update_status(oid):
    status = (request.get_json() or {}).get("status")
    valid = ["placed","confirmed","shipped","delivered","cancelled"]
    if status not in valid:
        return err(f"Status must be one of {valid}")
    db = get_db()
    db.execute("UPDATE orders SET status=?, updated=datetime('now') WHERE id=?", [status, oid])
    db.commit(); db.close()
    return ok(message=f"Order {oid} marked as {status}")

# ─────────────────────────────────────────────
# USER AUTH
# ─────────────────────────────────────────────
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    name  = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    pw    = data.get("password", "")
    if not all([name, email, pw]):
        return err("name, email, and password are required")
    if len(pw) < 6:
        return err("Password must be at least 6 characters")
    db = get_db()
    if db.execute("SELECT id FROM users WHERE email=?", [email]).fetchone():
        db.close(); return err("Email already registered")
    uid = db.execute(
        "INSERT INTO users(name,email,password,phone,address) VALUES(?,?,?,?,?)",
        [name, email, hash_pw(pw), data.get("phone",""), data.get("address","")]
    ).lastrowid
    db.commit()
    user = dict(db.execute("SELECT id,name,email,phone,address,created FROM users WHERE id=?", [uid]).fetchone())
    db.close()
    return ok(user, message="Registration successful!"), 201

@app.route("/api/auth/login", methods=["POST"])
def login():
    data  = request.get_json() or {}
    email = data.get("email","").strip().lower()
    pw    = data.get("password","")
    db    = get_db()
    user  = db.execute("SELECT * FROM users WHERE email=? AND password=?", [email, hash_pw(pw)]).fetchone()
    db.close()
    if not user:
        return err("Invalid email or password", 401)
    u = dict(user)
    del u["password"]
    return ok(u, message="Login successful!")

# ─────────────────────────────────────────────
# ADMIN / STATS
# ─────────────────────────────────────────────
@app.route("/api/admin/stats")
def stats():
    db = get_db()
    s = {
        "total_products":  db.execute("SELECT COUNT(*) FROM products WHERE active=1").fetchone()[0],
        "total_orders":    db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "total_users":     db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "total_revenue":   db.execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status!='cancelled'").fetchone()[0],
        "orders_by_status": rows_to_list(db.execute("SELECT status, COUNT(*) as count FROM orders GROUP BY status")),
        "low_stock":       rows_to_list(db.execute("SELECT id,name,stock FROM products WHERE stock<10 AND active=1")),
        "recent_orders":   rows_to_list(db.execute("SELECT id,guest_name,total,status,created FROM orders ORDER BY id DESC LIMIT 5")),
    }
    db.close()
    return ok(s)

@app.route("/api/admin/products", methods=["POST"])
def add_product():
    data = request.get_json() or {}
    required = ["name","category_id","price"]
    for f in required:
        if not data.get(f):
            return err(f"{f} is required")
    db = get_db()
    pid = db.execute("""
        INSERT INTO products(name,category_id,emoji,description,weight,price,old_price,stock,badge)
        VALUES(?,?,?,?,?,?,?,?,?)
    """, [data["name"], data["category_id"], data.get("emoji","🛒"),
          data.get("description",""), data.get("weight",""), data["price"],
          data.get("old_price"), data.get("stock",100), data.get("badge")]).lastrowid
    db.commit()
    p = dict(db.execute("SELECT * FROM products WHERE id=?", [pid]).fetchone())
    db.close()
    return ok(p), 201

@app.route("/api/admin/products/<int:pid>", methods=["PUT"])
def update_product(pid):
    data = request.get_json() or {}
    db   = get_db()
    fields = ["name","price","old_price","stock","badge","description","weight","active"]
    sets   = ", ".join(f"{f}=?" for f in fields if f in data)
    vals   = [data[f] for f in fields if f in data]
    if not sets:
        return err("No fields to update")
    db.execute(f"UPDATE products SET {sets} WHERE id=?", vals + [pid])
    db.commit(); db.close()
    return ok(message="Product updated")

# ─────────────────────────────────────────────
# API DOCS
# ─────────────────────────────────────────────
@app.route("/api")
def api_docs():
    docs = {
        "name": "FreshBasket API",
        "version": "1.0",
        "base_url": "http://localhost:5000",
        "endpoints": {
            "Categories":  ["GET /api/categories"],
            "Products":    ["GET /api/products?q=&category=&badge=&sort=&limit=&offset=",
                            "GET /api/products/<id>"],
            "Cart":        ["GET  /api/cart/<session_id>",
                            "POST /api/cart/<session_id>/add  {product_id, qty}",
                            "POST /api/cart/<session_id>/update {product_id, qty}",
                            "DELETE /api/cart/<session_id>/clear"],
            "Wishlist":    ["GET  /api/wishlist/<session_id>",
                            "POST /api/wishlist/<session_id>/toggle {product_id}"],
            "Orders":      ["POST /api/orders {name,email,address,phone,items,session_id}",
                            "GET  /api/orders/<id>",
                            "PUT  /api/orders/<id>/status {status}"],
            "Auth":        ["POST /api/auth/register {name,email,password}",
                            "POST /api/auth/login {email,password}"],
            "Admin":       ["GET  /api/admin/stats",
                            "POST /api/admin/products",
                            "PUT  /api/admin/products/<id>"],
        }
    }
    return jsonify(docs)

if __name__ == "__main__":
    init_db()
    print("\n🛒 FreshBasket backend running at http://localhost:5000")
    print("📖 API docs at            http://localhost:5000/api\n")
    app.run(debug=True, port=5000)
