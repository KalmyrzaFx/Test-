"""
MY SHOP - BACKEND (server.py)

This file is the "kitchen" of the shop:
  - it works with the database (shop.db),
  - it answers the website (frontend) through the API: /api/...,
  - it also opens your website files (index.html, css, js).

Start the server:   python3 server.py
Open the shop:      http://localhost:8000
See the database:   python3 server.py show
Stop the server:    Ctrl + C

Only Python 3 is needed. Nothing to install.
"""

import hashlib
import json
import os
import secrets
import sqlite3
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote


# =====================================================
# 1. SETTINGS - change the shop name and the products
# =====================================================

SHOP_NAME = "My Shop"
PORT = 8000
DB_FILE = "shop.db"

# Your products: (name, price in som, image file, description)
# They go into the database the FIRST time the server starts.
# Changed the list? Stop the server, delete shop.db, start again.
# (Deleting shop.db also deletes all users and orders.)
PRODUCTS = [
    ("Wireless Mouse", 900, "images/mouse.jpg", "Quiet mouse with a USB receiver"),
    ("Keyboard", 1500, "images/keyboard.jpg", "Keyboard for school and home"),
    ("Headphones", 2500, "images/headphones.jpg", "Headphones with a microphone"),
    ("USB Flash Drive 64 GB", 700, "images/flash.jpg", "Small and fast USB drive"),
    ("Power Bank", 1800, "images/powerbank.jpg", "Battery to charge your phone"),
    ("Webcam", 2200, "images/webcam.jpg", "HD camera for video calls"),
]


# =====================================================
# 2. DATABASE - tables and data (SQLite)
# =====================================================

def get_db():
    """Open the database file."""
    db = sqlite3.connect(DB_FILE)
    db.row_factory = sqlite3.Row  # rows work like dictionaries
    return db


def create_tables():
    """Create the tables if they do not exist. Add products if the table is empty."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            price       INTEGER NOT NULL,
            image       TEXT,
            description TEXT
        );
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt          TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token   TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity   INTEGER NOT NULL,
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        );
    """)
    count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        db.executemany(
            "INSERT INTO products (name, price, image, description) VALUES (?, ?, ?, ?)",
            PRODUCTS,
        )
    db.commit()
    db.close()


def show_database():
    """Print all tables in the Terminal: python3 server.py show"""
    db = get_db()
    for table in ["products", "users", "sessions", "orders"]:
        rows = db.execute("SELECT * FROM " + table).fetchall()
        print("\n=== " + table.upper() + " (" + str(len(rows)) + " rows) ===")
        for row in rows:
            data = dict(row)
            for key in ("password_hash", "salt", "token"):
                if key in data:
                    data[key] = data[key][:12] + "..."
            print(data)
    db.close()


# =====================================================
# 3. PASSWORDS - we never save a password, only its hash
# =====================================================

def make_hash(password, salt):
    """Turn a password into a hash. The same password + salt = the same hash."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()


# =====================================================
# 4. API - the frontend asks, the backend answers (JSON)
# =====================================================
#   GET  /api/products   -> all products
#   POST /api/register   -> new user    {"username": "...", "password": "..."}
#   POST /api/login      -> token       {"username": "...", "password": "..."}
#   GET  /api/me         -> who am I?   (needs login)
#   POST /api/logout     -> log out     (needs login)
#   POST /api/orders     -> buy         {"product_id": 1, "quantity": 2} (needs login)
#   GET  /api/orders     -> my orders   (needs login)

class ShopHandler(SimpleHTTPRequestHandler):

    # ---------- helpers ----------

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # always show the newest files
        super().end_headers()

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length == 0:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def get_token(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[len("Bearer "):]
        return None

    def current_user(self, db):
        """Find the user by the token. No token or wrong token -> None."""
        token = self.get_token()
        if token is None:
            return None
        return db.execute(
            "SELECT users.id, users.username FROM sessions "
            "JOIN users ON users.id = sessions.user_id WHERE sessions.token = ?",
            (token,),
        ).fetchone()

    # ---------- GET requests ----------

    def do_GET(self):
        path = unquote(self.path.split("?")[0])

        if not path.startswith("/api/"):
            # Website files. The database and Python files are private!
            if path.lower().endswith((".db", ".py")) or "/." in path:
                self.send_error(404, "Not found")
            else:
                super().do_GET()
            return

        db = get_db()
        try:
            if path == "/api/products":
                rows = db.execute("SELECT * FROM products").fetchall()
                self.send_json(200, [dict(row) for row in rows])

            elif path == "/api/me":
                user = self.current_user(db)
                if user is None:
                    self.send_json(401, {"error": "Please log in"})
                else:
                    self.send_json(200, {"username": user["username"]})

            elif path == "/api/orders":
                user = self.current_user(db)
                if user is None:
                    self.send_json(401, {"error": "Please log in"})
                    return
                rows = db.execute(
                    "SELECT orders.id, products.name, products.price, orders.quantity, "
                    "products.price * orders.quantity AS total, orders.created_at "
                    "FROM orders JOIN products ON products.id = orders.product_id "
                    "WHERE orders.user_id = ? ORDER BY orders.id DESC",
                    (user["id"],),
                ).fetchall()
                self.send_json(200, [dict(row) for row in rows])

            else:
                self.send_json(404, {"error": "Unknown API address"})
        finally:
            db.close()

    # ---------- POST requests ----------

    def do_POST(self):
        path = unquote(self.path.split("?")[0])
        data = self.read_json()
        db = get_db()
        try:
            if path == "/api/register":
                self.register(db, data)
            elif path == "/api/login":
                self.login(db, data)
            elif path == "/api/logout":
                self.logout(db)
            elif path == "/api/orders":
                self.create_order(db, data)
            else:
                self.send_json(404, {"error": "Unknown API address"})
        finally:
            db.close()

    def register(self, db, data):
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))
        if not 3 <= len(username) <= 20:
            self.send_json(400, {"error": "Username: 3-20 characters"})
            return
        if len(password) < 8:
            self.send_json(400, {"error": "Password: at least 8 characters"})
            return
        salt = secrets.token_hex(16)
        try:
            db.execute(
                "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                (username, make_hash(password, salt), salt),
            )
            db.commit()
        except sqlite3.IntegrityError:
            self.send_json(409, {"error": "This username is taken"})
            return
        self.send_json(201, {"message": "Account created. Now log in."})

    def login(self, db, data):
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None or not secrets.compare_digest(
            make_hash(password, user["salt"]), user["password_hash"]
        ):
            self.send_json(401, {"error": "Wrong username or password"})
            return
        token = secrets.token_hex(16)
        db.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user["id"]))
        db.commit()
        self.send_json(200, {"token": token, "username": user["username"]})

    def logout(self, db):
        token = self.get_token()
        if token:
            db.execute("DELETE FROM sessions WHERE token = ?", (token,))
            db.commit()
        self.send_json(200, {"message": "You are logged out"})

    def create_order(self, db, data):
        user = self.current_user(db)
        if user is None:
            self.send_json(401, {"error": "Please log in to buy"})
            return
        try:
            product_id = int(data.get("product_id"))
            quantity = int(data.get("quantity", 1))
        except (TypeError, ValueError):
            self.send_json(400, {"error": "Send product_id and quantity as numbers"})
            return
        if not 1 <= quantity <= 99:
            self.send_json(400, {"error": "Quantity: from 1 to 99"})
            return
        product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            self.send_json(404, {"error": "No product with this id"})
            return
        cursor = db.execute(
            "INSERT INTO orders (user_id, product_id, quantity) VALUES (?, ?, ?)",
            (user["id"], product_id, quantity),
        )
        db.commit()
        self.send_json(201, {
            "message": "Order saved",
            "order_id": cursor.lastrowid,
            "product": product["name"],
            "total": product["price"] * quantity,
        })


# =====================================================
# 5. START
# =====================================================

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))  # work in the folder of this file
    create_tables()

    if len(sys.argv) > 1 and sys.argv[1] == "show":
        show_database()
        sys.exit(0)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), ShopHandler)
    except OSError:
        print("Port " + str(PORT) + " is busy. Stop the other server (Ctrl + C) or change PORT.")
        sys.exit(1)

    print(SHOP_NAME + " is running!  Open: http://localhost:" + str(PORT))
    print("Stop the server: Ctrl + C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
