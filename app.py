import os
import sys
from dotenv import load_dotenv
from flask_mail import Mail, Message
load_dotenv()
print("MAIL_SERVER:", os.getenv("MAIL_SERVER"))
print("MAIL_PORT:", os.getenv("MAIL_PORT"))
print("MAIL_USERNAME configured:", bool(os.getenv("MAIL_USERNAME")))
print("MAIL_PASSWORD configured:", bool(os.getenv("MAIL_PASSWORD")))
print("MAIL_DEFAULT_SENDER configured:", bool(os.getenv("MAIL_DEFAULT_SENDER")))
import sqlite3
import razorpay
import json
import getpass
from werkzeug.utils import secure_filename
from functools import wraps
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from flask import (
    Flask, send_from_directory, request, jsonify,
    session, redirect, url_for, render_template
)
from werkzeug.security import generate_password_hash, check_password_hash


BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

FRONTEND_FOLDER = os.path.join(BASE_DIR, "frontend")
STATIC_FOLDER = os.path.join(BASE_DIR, "static")
DATABASE = os.path.join(os.path.dirname(__file__), "ecommerce.db")
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "frontend"),
    static_folder=STATIC_FOLDER,
    static_url_path="/static"
)
# --------------------------------------------------
# CUSTOMER CHANGE PASSWORD API
# --------------------------------------------------

@app.route("/api/change-password", methods=["POST"])
def change_customer_password_api():

    if "customer_id" not in session:
        return jsonify({
            "message": "Please login first."
        }), 401

    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")
    confirm_password = data.get("confirm_password", "")

    if not all(isinstance(value, str) for value in [
        current_password,
        new_password,
        confirm_password
    ]):
        return jsonify({
            "message": "Invalid password details."
        }), 400

    if not current_password:
        return jsonify({
            "message": "Current password is required."
        }), 400

    if len(new_password) < 12 or len(new_password) > 128:
        return jsonify({
            "message": "New password must be 12 to 128 characters."
        }), 400

    if new_password != confirm_password:
        return jsonify({
            "message": "New passwords do not match."
        }), 400

    if current_password == new_password:
        return jsonify({
            "message": "New password must be different from current password."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:
        customer = connection.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (session["customer_id"],)
        ).fetchone()

        if customer is None:
            return jsonify({
                "message": "Customer not found."
            }), 404

        if not check_password_hash(
            customer[0], current_password
        ):
            return jsonify({
                "message": "Current password is incorrect."
            }), 401

        new_password_hash = generate_password_hash(new_password)

        connection.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_password_hash, session["customer_id"])
        )

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Password changed successfully!"
        }), 200

    finally:
        connection.close()
# Customer Profile Picture Upload Folder

PROFILE_UPLOAD_FOLDER = os.path.join(
    STATIC_FOLDER,
    "profile_pictures"
)

os.makedirs(PROFILE_UPLOAD_FOLDER, exist_ok=True)

ALLOWED_PROFILE_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "webp"
}

app.config["PROFILE_UPLOAD_FOLDER"] = PROFILE_UPLOAD_FOLDER
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"] = os.getenv(
    "MAIL_USE_TLS", "True"
).lower() == "true"
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER")

mail = Mail(app)
# Set FLASK_SECRET_KEY in your environment before deploying.
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "local-development-key-change-before-deployment"
)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
    PERMANENT_SESSION_LIFETIME=1800
)
# --------------------------------------------------
# RAZORPAY PAYMENT GATEWAY CONFIGURATION
# --------------------------------------------------

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

razorpay_client = None

if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
    razorpay_client = razorpay.Client(
        auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
    )


# --------------------------------------------------
# DATABASE: Preserve existing orders
# --------------------------------------------------

def create_database():
    connection = sqlite3.connect(DATABASE)

    try:
        # Existing customer orders table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                total REAL NOT NULL,
                products TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT NOT NULL DEFAULT 'Pending'
            )
        """)

        # Ensure existing orders table has status column
        columns = [
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(orders)"
            ).fetchall()
        ]

        if "status" not in columns:
            connection.execute("""
                ALTER TABLE orders
                ADD COLUMN status TEXT NOT NULL DEFAULT 'Pending'
            """)
# Link orders to customer accounts
        if "user_id" not in columns:
            connection.execute("""
                ALTER TABLE orders
                ADD COLUMN user_id INTEGER REFERENCES users(id)
            """)
            # Track when an order is delivered
        if "delivered_at" not in columns:
            connection.execute("""
                ALTER TABLE orders
                ADD COLUMN delivered_at TIMESTAMP
            """)
# Create order tracking history table
        connection.execute("""
    CREATE TABLE IF NOT EXISTS order_tracking (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        note TEXT,
        changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders(id)
    )
""")
        # Create customer return requests table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS return_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                product_id INTEGER,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                reason TEXT NOT NULL,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'Return Requested',
                admin_note TEXT,
                refund_status TEXT NOT NULL DEFAULT 'Not Started',
                requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        # Existing admin accounts table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)
# Customer accounts table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Add customer block status column if it does not exist
        columns = connection.execute(
            "PRAGMA table_info(users)"
        ).fetchall()

        column_names = [column[1] for column in columns]

        if "is_blocked" not in column_names:
            connection.execute("""
                ALTER TABLE users
                ADD COLUMN is_blocked INTEGER NOT NULL DEFAULT 0
            """)
            # Abandoned Cart Recovery Table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS abandoned_carts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL UNIQUE,
                cart_data TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reminder_sent_at TIMESTAMP,
                recovered_at TIMESTAMP,

                FOREIGN KEY (customer_id)
                REFERENCES users(id)
                ON DELETE CASCADE
            )
        """)
# Product Reviews and Ratings Table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS product_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                review TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id),

                UNIQUE(user_id, product_id)
            )
        """)
        connection.commit()
        # Customer addresses table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS customer_addresses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                address_type TEXT NOT NULL,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                pincode TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        # Product Reviews Table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS product_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                review TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id),
                UNIQUE(user_id, product_id)
            )
        """)
 # Add profile image column if it does not exist
        user_columns = connection.execute(
            "PRAGMA table_info(users)"
        ).fetchall()

        if "profile_image" not in [column[1] for column in user_columns]:
            connection.execute("""
                ALTER TABLE users
                ADD COLUMN profile_image TEXT DEFAULT ''
            """)

        print("Profile image column is ready.")       
        # NEW: Products table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL CHECK(price >= 0),
                description TEXT DEFAULT '',
                stock INTEGER NOT NULL DEFAULT 0
                    CHECK(stock >= 0),
                image_url TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Inventory Stock History Table
        connection.execute("""
    CREATE TABLE IF NOT EXISTS inventory_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        previous_stock INTEGER NOT NULL,
        changed_stock INTEGER NOT NULL,
        new_stock INTEGER NOT NULL,
        change_type TEXT NOT NULL,
        note TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
""")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                link TEXT DEFAULT '/my-orders',
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)
        # Password reset tokens
        connection.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TIMESTAMP NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)
        # Wishlist table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS wishlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, product_id),
                FOREIGN KEY (user_id) REFERENCES users(id)
                    ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id)
                    ON DELETE CASCADE
            )
        """)
        # Coupon Management Table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS coupons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                discount_percentage REAL NOT NULL
                    CHECK(discount_percentage > 0 AND discount_percentage <= 100),
                expiry_date TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Razorpay Payments Table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                razorpay_order_id TEXT NOT NULL UNIQUE,
                razorpay_payment_id TEXT UNIQUE,

                amount INTEGER NOT NULL,
                currency TEXT NOT NULL DEFAULT 'INR',

                status TEXT NOT NULL DEFAULT 'Created',

                checkout_data TEXT NOT NULL,

                order_id INTEGER,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                paid_at TIMESTAMP,

                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        """)
# Sales Conversion Funnel Analytics Events
        connection.execute("""
            CREATE TABLE IF NOT EXISTS analytics_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visitor_id TEXT NOT NULL,
                user_id INTEGER,
                event_type TEXT NOT NULL,
                product_id INTEGER,
                session_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_analytics_events_type_date
            ON analytics_events(event_type, created_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_analytics_events_visitor
            ON analytics_events(visitor_id)
        """)
        print("Payments table is ready.")
        connection.commit()
        print("Database is ready.")
        print("Products table is ready.")

    finally:
        connection.close()
# --------------------------------------------------
# PROFILE IMAGE FORMAT VALIDATION
# --------------------------------------------------

def allowed_profile_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_PROFILE_EXTENSIONS
    )

# --------------------------------------------------
# CREATE OR RESET ADMIN CREDENTIALS FROM TERMINAL
# --------------------------------------------------

def create_admin_account():
    create_database()

    username = input("Enter admin username: ").strip()

    if not username:
        print("Username cannot be empty.")
        return

    password = getpass.getpass("Create admin password: ")
    confirm_password = getpass.getpass("Confirm password: ")

    if len(password) < 12:
        print("Use a password with at least 12 characters.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    password_hash = generate_password_hash(password)

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            INSERT INTO admin_users (username, password_hash)
            VALUES (?, ?)
            ON CONFLICT(username)
            DO UPDATE SET password_hash = excluded.password_hash
        """, (username, password_hash))

        connection.commit()
        print("Admin account created/updated successfully.")

    finally:
        connection.close()


# --------------------------------------------------
# ADMIN SECURITY
# --------------------------------------------------

def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "admin_user" not in session:
            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Please log in as admin."
                }), 401

            return redirect(url_for("admin_login_page"))

        return function(*args, **kwargs)

    return wrapper
# --------------------------------------------------
# CUSTOMER PROFILE IMAGE UPLOAD API
# --------------------------------------------------

@app.route("/api/upload-profile-image", methods=["POST"])
def upload_profile_image_api():

    if "customer_id" not in session:
        return jsonify({
            "message": "Please login first."
        }), 401

    if "profile_image" not in request.files:
        return jsonify({
            "message": "Please select an image."
        }), 400

    image = request.files["profile_image"]

    if image.filename == "":
        return jsonify({
            "message": "No image selected."
        }), 400

    if not allowed_profile_file(image.filename):
        return jsonify({
            "message": "Only JPG, JPEG, PNG and WEBP images are allowed."
        }), 400

    extension = image.filename.rsplit(".", 1)[1].lower()

    filename = secure_filename(
        f"customer_{session['customer_id']}.{extension}"
    )

    image_path = os.path.join(
        PROFILE_UPLOAD_FOLDER,
        filename
    )

    image.save(image_path)

    relative_path = f"profile_pictures/{filename}"

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            UPDATE users
            SET profile_image = ?
            WHERE id = ?
        """, (relative_path, session["customer_id"]))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Profile picture uploaded successfully!",
            "image_url": f"/static/{relative_path}"
        }), 200

    finally:
        connection.close()
 # --------------------------------------------------
# CUSTOMER PROFILE IMAGE REMOVE API
# --------------------------------------------------

@app.route("/api/remove-profile-image", methods=["POST"])
def remove_profile_image_api():

    if "customer_id" not in session:
        return jsonify({
            "message": "Please login first."
        }), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        customer = connection.execute(
            "SELECT profile_image FROM users WHERE id = ?",
            (session["customer_id"],)
        ).fetchone()

        if customer is None:
            return jsonify({
                "message": "Customer not found."
            }), 404

        image_path = customer["profile_image"]

        connection.execute(
            "UPDATE users SET profile_image = '' WHERE id = ?",
            (session["customer_id"],)
        )

        connection.commit()

        if image_path:
            filename = os.path.basename(image_path)
            full_path = os.path.join(
                PROFILE_UPLOAD_FOLDER,
                filename
            )

            if os.path.isfile(full_path):
                os.remove(full_path)

        return jsonify({
            "success": True,
            "message": "Profile picture removed successfully!"
        }), 200

    finally:
        connection.close()       
# --------------------------------------------------
# CUSTOMER REGISTRATION
# --------------------------------------------------

@app.route("/register")
def customer_register_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "register.html"
    )


@app.route("/api/customer-register", methods=["POST"])
def customer_register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "")
    email = data.get("email", "")
    password = data.get("password", "")

    if not all(
        isinstance(value, str)
        for value in (name, email, password)
    ):
        return jsonify({"error": "Invalid input."}), 400

    name = name.strip()
    email = email.strip().lower()

    if not name or len(name) > 100:
        return jsonify({
            "error": "Enter a valid name."
        }), 400

    if (
        not email
        or len(email) > 254
        or "@" not in email
        or email.startswith("@")
        or email.endswith("@")
    ):
        return jsonify({
            "error": "Enter a valid email address."
        }), 400

    if len(password) < 12 or len(password) > 128:
        return jsonify({
            "error": "Password must be 12 to 128 characters."
        }), 400

    password_hash = generate_password_hash(password)

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
        """, (name, email, password_hash))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Account created successfully. You can now log in."
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "This email may already be registered."
        }), 409

    finally:
        connection.close()
        # --------------------------------------------------
# CUSTOMER LOGIN
@app.route("/api/forgot-password", methods=["POST"])
def forgot_password_api():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip().lower()

    if not email or len(email) > 254:
        return jsonify({
            "message": "If that email is registered, reset instructions will be sent."
        }), 200

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        user = connection.execute(
            "SELECT id FROM users WHERE LOWER(email) = ?",
            (email,)
        ).fetchone()
        if user:
            # Remove any older unused reset tokens for this user.
            connection.execute(
                """
                DELETE FROM password_reset_tokens
                WHERE user_id = ? AND used = 0
                """,
                (user["id"],)
            )

            # Generate a secure, random token.
            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(
                token.encode("utf-8")
            ).hexdigest()

            expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=20)
            ).isoformat()

            connection.execute(
                """
                INSERT INTO password_reset_tokens
                (user_id, token_hash, expires_at)
                VALUES (?, ?, ?)
                """,
                (user["id"], token_hash, expires_at)
            )

            connection.commit()
# Build the reset link.
            reset_link = url_for(
                "reset_password_page",
                token=token,
                _external=True
            )

            message = Message(
                subject="Reset Your E-commerce Account Password",
                recipients=[email],
                body=(
                    "Hello,\n\n"
                    "We received a request to reset your password.\n\n"
                    f"Open this link to choose a new password:\n{reset_link}\n\n"
                    "This link expires in 20 minutes and can only be used once.\n"
                    "If you did not request this, you can ignore this email.\n"
                )
            )

            mail.send(message)

        return jsonify({
            "message": "If that email is registered, reset instructions will be sent."
        }), 200

    except Exception:
        connection.rollback()
        app.logger.exception("Forgot-password failed")
        return jsonify({
            "message": "Unable to process the request right now."
        }), 500

    finally:
        connection.close()


# Show the Reset Password page
@app.route("/reset-password", methods=["GET"])
def reset_password_page():
    token = request.args.get("token", "").strip()

    if not token:
        return "Invalid or missing password reset link.", 400

    return send_from_directory(
        FRONTEND_FOLDER,
        "reset-password.html"
    )

# Reset Password API
@app.route("/api/reset-password", methods=["POST"])
def reset_password_api():
    data = request.get_json(silent=True) or {}

    token = data.get("token", "").strip()
    new_password = data.get("password", "")

    if not token or not isinstance(new_password, str):
        return jsonify({"message": "Invalid reset request."}), 400

    if len(new_password) < 12 or len(new_password) > 128:
        return jsonify({
            "message": "Password must be 12 to 128 characters long."
        }), 400

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute("""
            SELECT id, user_id, expires_at, used
            FROM password_reset_tokens
            WHERE token_hash = ?
        """, (token_hash,)).fetchone()

        if row is None or row["used"]:
            return jsonify({
                "message": "Invalid or already used reset link."
            }), 400

        try:
            expires_at = datetime.fromisoformat(row["expires_at"])
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            return jsonify({
                "message": "Invalid reset link. Please request a new one."
            }), 400

        if datetime.now(timezone.utc) >= expires_at:
            return jsonify({
                "message": "Reset link expired. Please request a new one."
            }), 400

        password_hash = generate_password_hash(new_password)

        connection.execute("BEGIN IMMEDIATE")

        # Recheck token inside the transaction to prevent reuse.
        current = connection.execute("""
            SELECT id FROM password_reset_tokens
            WHERE id = ? AND used = 0
        """, (row["id"],)).fetchone()

        if current is None:
            connection.rollback()
            return jsonify({
                "message": "This reset link has already been used."
            }), 400

        connection.execute("""
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
        """, (password_hash, row["user_id"]))

        connection.execute("""
            UPDATE password_reset_tokens
            SET used = 1
            WHERE id = ?
        """, (row["id"],))

        connection.commit()

        return jsonify({
            "message": "Password reset successfully. You can now log in."
        }), 200

    except Exception:
        connection.rollback()
        app.logger.exception("Password reset failed")
        return jsonify({
            "message": "Something went wrong. Please try again."
        }), 500

    finally:
        
        connection.close()
@app.route("/login")
def customer_login_page():
    if "customer_id" in session:
        return redirect(url_for("my_orders_page"))

    return send_from_directory(
        FRONTEND_FOLDER,
        "login.html"
    )
@app.route("/logout")
def customer_logout_page():

    session.pop("customer_id", None)

    return redirect("/")
# Show Forgot Password page
@app.route("/forgot-password", methods=["GET"])
def forgot_password_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "forgot-password.html"
    )
@app.route("/notifications")
def customer_notifications_page():
    if "customer_id" not in session:
        return redirect(url_for("customer_login_page"))

    return send_from_directory(
        FRONTEND_FOLDER,
        "notifications.html"
    )

@app.route("/api/customer-login", methods=["POST"])
def customer_login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({
            "error": "Invalid email or password."
        }), 400

    email = email.strip().lower()

    connection = sqlite3.connect(DATABASE)

    try:
        customer = connection.execute("""
            SELECT id, name, email, password_hash, is_blocked
            FROM users
            WHERE email = ?
        """, (email,)).fetchone()

    finally:
        connection.close()

    if not customer or not check_password_hash(
        customer[3], password
    ):
        return jsonify({
            "error": "Incorrect email or password."
        }), 401

    # Check whether customer account is blocked
    if customer[4] == 1:
        return jsonify({
            "error": "Your account has been blocked. Please contact the administrator."
        }), 403

    # Start a separate customer session.
    # Do not clear or overwrite the admin session.
    session["customer_id"] = customer[0]
    session["customer_name"] = customer[1]
    session.permanent = True

    return jsonify({
        "success": True,
        "message": "Login successful."
    }), 200
# --------------------------------------------------
# SAVE CUSTOMER CART FOR ABANDONED CART RECOVERY
# --------------------------------------------------

@app.route("/api/save-abandoned-cart", methods=["POST"])
def save_abandoned_cart():

    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify({
            "error": "Please login to save your cart."
        }), 401

    data = request.get_json(silent=True) or {}
    cart = data.get("cart")

    if not isinstance(cart, list) or len(cart) > 50:
        return jsonify({
            "error": "Invalid cart data."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:
        # Empty cart: remove saved abandoned cart
        if not cart:
            connection.execute("""
                DELETE FROM abandoned_carts
                WHERE customer_id = ?
            """, (customer_id,))

            connection.commit()

            return jsonify({
                "success": True,
                "message": "Empty cart saved."
            }), 200

        validated_cart = []

        for item in cart:

            if not isinstance(item, dict):
                return jsonify({
                    "error": "Invalid cart item."
                }), 400

            product_id = item.get("id")
            quantity = item.get("quantity")

            if (
                isinstance(product_id, bool)
                or not isinstance(product_id, int)
                or product_id <= 0
                or isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity <= 0
                or quantity > 99
            ):
                return jsonify({
                    "error": "Invalid product or quantity."
                }), 400

            product = connection.execute("""
                SELECT id, name, price
                FROM products
                WHERE id = ?
            """, (product_id,)).fetchone()

            if not product:
                return jsonify({
                    "error": "Product not found."
                }), 400

            validated_cart.append({
                "id": product[0],
                "name": product[1],
                "price": float(product[2]),
                "quantity": quantity
            })

        cart_json = json.dumps(validated_cart)

        cursor = connection.execute("""
            UPDATE abandoned_carts
            SET cart_data = ?,
                status = 'Pending',
                last_updated = CURRENT_TIMESTAMP,
                reminder_sent_at = NULL,
                recovered_at = NULL
            WHERE customer_id = ?
        """, (cart_json, customer_id))

        if cursor.rowcount == 0:
            connection.execute("""
                INSERT INTO abandoned_carts
                (customer_id, cart_data)
                VALUES (?, ?)
            """, (customer_id, cart_json))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Cart saved successfully."
        }), 200

    except (sqlite3.Error, TypeError, ValueError):
        connection.rollback()

        app.logger.exception("Unable to save abandoned cart")

        return jsonify({
            "error": "Unable to save cart."
        }), 500

    finally:
        connection.close()
# --------------------------------------------------
# CUSTOMER ORDER HISTORY AND LOGOUT
# --------------------------------------------------

@app.route("/my-orders")
def my_orders_page():
    if "customer_id" not in session:
        return redirect(url_for("customer_login_page"))

    return send_from_directory(
        FRONTEND_FOLDER,
        "my-orders.html"
    )


@app.route("/api/customer-orders", methods=["GET"])
def get_customer_orders():
    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify({
            "error": "Please log in to view your orders."
        }), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT id, customer_name, total, products,
       created_at, status, delivered_at
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
        """, (customer_id,)).fetchall()

        orders = []

        for row in rows:
            try:
                products = json.loads(row["products"])
            except (ValueError, TypeError):
                products = []
# Fetch tracking history for this order
            tracking_rows = connection.execute("""
                SELECT status, note, changed_at
                FROM order_tracking
                WHERE order_id = ?
                ORDER BY id ASC
            """, (row["id"],)).fetchall()

            tracking_history = [
                {
                    "status": item["status"],
                    "note": item["note"],
                    "changed_at": item["changed_at"]
                }
                for item in tracking_rows
            ]
            orders.append({
                "id": row["id"],
                "customer_name": row["customer_name"],
                "total": row["total"],
                "products": products,
                "created_at": row["created_at"],
           "status": row["status"],
"delivered_at": row["delivered_at"],   
   "tracking_history": tracking_history        
            })

        return jsonify({
            "customer_name": session.get("customer_name", "Customer"),
            "orders": orders
        }), 200

    finally:
        connection.close()

@app.route("/api/customer-returns", methods=["POST"])
def create_return_request():
    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}

    try:
        order_id = int(data.get("order_id", 0))
        product_id = int(data.get("product_id", 0))
        quantity = int(data.get("quantity", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid order or product details."}), 400

    reason = str(data.get("reason", "")).strip()
    description = str(data.get("description", "")).strip()

    if order_id < 1 or product_id < 1 or quantity < 1:
        return jsonify({"error": "Invalid return details."}), 400

    if not reason or len(reason) > 100:
        return jsonify({"error": "Please select a valid return reason."}), 400

    if len(description) > 1000:
        return jsonify({"error": "Description is too long."}), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("BEGIN")
        cursor = connection.cursor()

        order = cursor.execute("""
            SELECT id, products, status, delivered_at
            FROM orders
            WHERE id = ? AND user_id = ?
        """, (order_id, customer_id)).fetchone()

        if order is None:
            connection.rollback()
            return jsonify({"error": "Order not found."}), 404

        if order["status"] != "Delivered":
            connection.rollback()
            return jsonify({
                "error": "Only delivered orders can be returned."
            }), 400

        if not order["delivered_at"]:
            connection.rollback()
            return jsonify({
                "error": "Delivery date is unavailable for this order."
            }), 400

        eligible = cursor.execute("""
            SELECT
                datetime(?) >= datetime('now', '-7 days')
                AND datetime(?) <= datetime('now')
        """, (order["delivered_at"], order["delivered_at"])).fetchone()[0]

        if not eligible:
            connection.rollback()
            return jsonify({
                "error": "Return period of 7 days has expired."
            }), 400

        products = json.loads(order["products"])

        purchased_quantity = sum(
            int(item.get("quantity", 0) or 0)
            for item in products
            if isinstance(item, dict)
            and str(item.get("id", "")) == str(product_id)
        )

        if purchased_quantity < 1:
            connection.rollback()
            return jsonify({
                "error": "Product not found in this order."
            }), 400

        already_requested = cursor.execute("""
            SELECT COALESCE(SUM(quantity), 0)
            FROM return_requests
            WHERE order_id = ?
              AND user_id = ?
              AND product_id = ?
              AND status != 'Rejected'
        """, (order_id, customer_id, product_id)).fetchone()[0]

        if quantity + already_requested > purchased_quantity:
            connection.rollback()
            return jsonify({
                "error": "Return quantity exceeds purchased quantity."
            }), 400

        product_name = next(
            (
                item.get("name") or item.get("title")
                or item.get("product_name") or "Product"
                for item in products
                if isinstance(item, dict)
                and str(item.get("id", "")) == str(product_id)
            ),
            "Product"
        )

        cursor.execute("""
            INSERT INTO return_requests (
                order_id, user_id, product_id, product_name,
                quantity, reason, description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            order_id, customer_id, product_id, product_name,
            quantity, reason, description
        ))

        connection.commit()
        return jsonify({
            "message": "Return request submitted successfully.",
            "return_id": cursor.lastrowid
        }), 201

    except (sqlite3.Error, ValueError, TypeError):
        connection.rollback()
        app.logger.exception("Return request failed")
        return jsonify({
            "error": "Could not submit return request."
        }), 500

    finally:
        connection.close()
@app.route("/api/customer-returns", methods=["GET"])
def get_customer_returns():
    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify({"error": "Please log in first."}), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT
                id, order_id, product_id, product_name,
                quantity, reason, description, status,
                admin_note, refund_status, requested_at, updated_at
            FROM return_requests
            WHERE user_id = ?
            ORDER BY id DESC
        """, (customer_id,)).fetchall()

        return jsonify({
            "returns": [dict(row) for row in rows]
        }), 200

    finally:
        connection.close() 
@app.route("/api/admin/returns", methods=["GET"])
@admin_required
def get_admin_return_requests():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT
                id,
                order_id,
                user_id,
                product_id,
                product_name,
                quantity,
                reason,
                description,
                status,
                admin_note,
                refund_status,
                requested_at,
                updated_at
            FROM return_requests
            ORDER BY id DESC
        """).fetchall()

        return jsonify({
            "returns": [dict(row) for row in rows]
        }), 200

    except sqlite3.Error:
        app.logger.exception("Could not load admin return requests.")

        return jsonify({
            "error": "Could not load return requests."
        }), 500

    finally:
        connection.close() 
@app.route("/api/admin/returns/<int:return_id>/status", methods=["POST"])
@admin_required
def update_return_status(return_id):

    data = request.get_json(silent=True) or {}
    new_status = data.get("status")

    allowed_transitions = {
        "Return Requested": ["Approved", "Rejected"],
        "Approved": ["Product Received"],
        "Product Received": ["Refund Processed"]
    }

    if new_status not in [
        "Approved",
        "Rejected",
        "Product Received",
        "Refund Processed"
    ]:
        return jsonify({
            "error": "Invalid return status."
        }), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("BEGIN")
        cursor = connection.cursor()

        return_request = cursor.execute("""
            SELECT id, status
            FROM return_requests
            WHERE id = ?
        """, (return_id,)).fetchone()

        if return_request is None:
            connection.rollback()
            return jsonify({
                "error": "Return request not found."
            }), 404

        current_status = return_request["status"]

        allowed_next = allowed_transitions.get(
            current_status, []
        )

        if new_status not in allowed_next:
            connection.rollback()
            return jsonify({
                "error": (
                    "Invalid status change. Current status: "
                    + current_status
                )
            }), 400

        if new_status == "Product Received":
            cursor.execute("""
                UPDATE return_requests
                SET status = ?,
                    refund_status = 'Pending',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_status, return_id))

        elif new_status == "Refund Processed":
            cursor.execute("""
                UPDATE return_requests
                SET status = ?,
                    refund_status = 'Processed',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_status, return_id))

        else:
            cursor.execute("""
                UPDATE return_requests
                SET status = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_status, return_id))

        connection.commit()

        return jsonify({
            "message": "Return request updated successfully.",
            "status": new_status
        }), 200

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Return status update failed.")

        return jsonify({
            "error": "Could not update return status."
        }), 500

    finally:
        connection.close()              
@app.route("/api/customer-logout", methods=["POST"])
def customer_logout():
    # Remove customer session fields without logging out an admin
    session.pop("customer_id", None)
    session.pop("customer_name", None)

    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    }), 200
@app.route("/api/notifications", methods=["GET"])
def get_notifications():
    customer_id = session.get("customer_id")

    if customer_id is None:
        return jsonify({
            "error": "Please log in first."
        }), 401

    connection = None

    try:
        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row

        rows = connection.execute("""
            SELECT id, title, message, link, is_read, created_at
            FROM notifications
            WHERE user_id = ?
            ORDER BY id DESC
        """, (customer_id,)).fetchall()

        notifications = [dict(row) for row in rows]
        unread_count = sum(
            1 for notification in notifications
            if notification["is_read"] == 0
        )

        return jsonify({
            "success": True,
            "unread_count": unread_count,
            "notifications": notifications
        }), 200

    except sqlite3.Error:
        app.logger.exception("Could not load notifications")
        return jsonify({
            "error": "Could not load notifications."
        }), 500

    finally:
        if connection is not None:
            connection.close()
@app.route("/api/notifications/<int:notification_id>/read", methods=["POST"])
def mark_notification_read(notification_id):
    customer_id = session.get("customer_id")

    if customer_id is None:
        return jsonify({"error": "Please log in first."}), 401

    connection = None

    try:
        connection = sqlite3.connect(DATABASE)

        cursor = connection.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE id = ? AND user_id = ?
        """, (notification_id, customer_id))

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Notification not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Notification marked as read."
        }), 200

    except sqlite3.Error:
        if connection is not None:
            connection.rollback()

        app.logger.exception("Could not mark notification as read")
        return jsonify({
            "error": "Could not update notification."
        }), 500

    finally:
        if connection is not None:
            connection.close()          
@app.route("/admin-login", methods=["GET"])
def admin_login_page():
    if "admin_user" in session:
        return redirect(url_for("admin_page"))      
    return send_from_directory(
        FRONTEND_FOLDER,
        "admin-login.html"
    )


@app.route("/api/admin-login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "")
    password = data.get("password", "")

    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Invalid login details."}), 400

    connection = sqlite3.connect(DATABASE)

    try:
        user = connection.execute("""
            SELECT username, password_hash
            FROM admin_users
            WHERE username = ?
        """, (username.strip(),)).fetchone()

    finally:
        connection.close()

    if not user or not check_password_hash(user[1], password):
        return jsonify({
            "error": "Incorrect username or password."
        }), 401

    session.clear()
    session["admin_user"] = user[0]
    session.permanent = True

    return jsonify({
        "success": True,
        "message": "Login successful."
    })


@app.route("/api/admin-logout", methods=["POST"])

def admin_logout():
    session.clear()

    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    })


# --------------------------------------------------
# HOME AND ADMIN DASHBOARD
# --------------------------------------------------

@app.route("/")
def home():
    return send_from_directory(FRONTEND_FOLDER, "index.html")
# PUBLIC API: Show database products on Home Page

@app.route("/product/<int:product_id>")
def product_details(product_id):
    return send_from_directory(FRONTEND_FOLDER, "product-details.html")


@app.route("/compare")
def compare_products_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "compare.html"
    )
@app.route("/api/store-products", methods=["GET"])
def get_store_products():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT id, name, price, description, stock, image_url
            FROM products
            ORDER BY id DESC
        """).fetchall()

        return jsonify([dict(row) for row in rows]), 200

    finally:
        connection.close()
@app.route("/api/wishlist", methods=["GET"])
def get_wishlist():
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    user_id = session["customer_id"]

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        products = connection.execute("""
            SELECT p.id, p.name, p.price, p.description,
                   p.stock, p.image_url, w.created_at
            FROM wishlist w
            JOIN products p ON p.id = w.product_id
            WHERE w.user_id = ?
            ORDER BY w.id DESC
        """, (user_id,)).fetchall()

        return jsonify([dict(product) for product in products])

    finally:
        connection.close()


@app.route("/api/wishlist", methods=["POST"])
def add_to_wishlist():
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")

    try:
        product_id = int(product_id)
        if product_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"message": "Invalid product ID."}), 400

    user_id = session["customer_id"]
    connection = sqlite3.connect(DATABASE)

    try:
        product = connection.execute(
            "SELECT id FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()

        if not product:
            return jsonify({"message": "Product not found."}), 404

        connection.execute("""
            INSERT OR IGNORE INTO wishlist (user_id, product_id)
            VALUES (?, ?)
        """, (user_id, product_id))

        connection.commit()
        return jsonify({"message": "Product added to wishlist."}), 200

    finally:
        connection.close()


@app.route("/api/wishlist/<int:product_id>", methods=["DELETE"])
def remove_from_wishlist(product_id):
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            DELETE FROM wishlist
            WHERE user_id = ? AND product_id = ?
        """, (session["customer_id"], product_id))

        connection.commit()
        return jsonify({"message": "Wishlist item removed."}), 200

    finally:
        connection.close()
@app.route("/wishlist")
def wishlist_page():
    if "customer_id" not in session:
        return redirect("/login")

    return send_from_directory(
        os.path.join(app.root_path, "..", "frontend"),
        "wishlist.html"
    )
@app.route("/customer-dashboard")
def customer_dashboard():
    if "customer_id" not in session:
        return redirect("/login")

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        customer = connection.execute(
            "SELECT name, email FROM users WHERE id = ?",
            (session["customer_id"],)
        ).fetchone()

        if customer is None:
            session.pop("customer_id", None)
            return redirect("/login")

        return send_from_directory(
            os.path.join(app.root_path, "..", "frontend"),
            "customer-dashboard.html"
        )

    finally:
        connection.close() 
@app.route("/api/customer-profile")
def customer_profile_api():
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        customer = connection.execute(
            """
            SELECT name, email, profile_image
            FROM users
            WHERE id = ?
            """,
            (session["customer_id"],)
        ).fetchone()

        if customer is None:
            return jsonify({"message": "Customer not found."}), 404

        return jsonify(dict(customer))

    finally:
        connection.close()
        # Get Product Reviews
@app.route("/api/products/<int:product_id>/reviews", methods=["GET"])
def get_product_reviews(product_id):
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        reviews = connection.execute(
            """
            SELECT
                product_reviews.id,
                product_reviews.rating,
                product_reviews.review,
                product_reviews.created_at,
                users.name AS customer_name
            FROM product_reviews
            JOIN users
                ON product_reviews.user_id = users.id
            WHERE product_reviews.product_id = ?
            ORDER BY product_reviews.id DESC
            """,
            (product_id,)
        ).fetchall()

        summary = connection.execute(
            """
            SELECT
                COUNT(*) AS total_reviews,
                COALESCE(AVG(rating), 0) AS average_rating
            FROM product_reviews
            WHERE product_id = ?
            """,
            (product_id,)
        ).fetchone()

        return jsonify({
            "reviews": [dict(row) for row in reviews],
            "total_reviews": summary["total_reviews"],
            "average_rating": round(summary["average_rating"], 1)
        })

    finally:
        connection.close()               
@app.route("/api/customer-addresses", methods=["GET"])
def get_customer_addresses():
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        addresses = connection.execute(
            """
            SELECT id, address_type, full_name, phone,
                   address, city, state, pincode
            FROM customer_addresses
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (session["customer_id"],)
        ).fetchall()

        return jsonify([dict(row) for row in addresses])

    finally:
        connection.close()  
@app.route("/api/customer-addresses", methods=["POST"])
def add_customer_address():
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    data = request.get_json(silent=True) or {}

    required_fields = [
        "address_type",
        "full_name",
        "phone",
        "address",
        "city",
        "state",
        "pincode"
    ]

    for field in required_fields:
        if not isinstance(data.get(field), str) or not data[field].strip():
            return jsonify({
                "message": f"{field} is required."
            }), 400

    address_type = data["address_type"].strip()
    full_name = data["full_name"].strip()
    phone = data["phone"].strip()
    address = data["address"].strip()
    city = data["city"].strip()
    state = data["state"].strip()
    pincode = data["pincode"].strip()

    if address_type not in ["Home", "Office", "Other"]:
        return jsonify({"message": "Invalid address type."}), 400

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute(
            """
            INSERT INTO customer_addresses
            (user_id, address_type, full_name, phone,
             address, city, state, pincode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["customer_id"],
                address_type,
                full_name,
                phone,
                address,
                city,
                state,
                pincode
            )
        )

        connection.commit()

        return jsonify({
            "message": "Address saved successfully."
        }), 201

    finally:
        connection.close()  
@app.route("/api/customer-addresses/<int:address_id>", methods=["PUT"])
def update_customer_address(address_id):
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    data = request.get_json(silent=True) or {}

    required_fields = [
        "address_type", "full_name", "phone",
        "address", "city", "state", "pincode"
    ]

    for field in required_fields:
        if not isinstance(data.get(field), str) or not data[field].strip():
            return jsonify({"message": f"{field} is required."}), 400

    if data["address_type"].strip() not in ["Home", "Office", "Other"]:
        return jsonify({"message": "Invalid address type."}), 400

    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute(
            """
            UPDATE customer_addresses
            SET address_type = ?, full_name = ?, phone = ?,
                address = ?, city = ?, state = ?, pincode = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                data["address_type"].strip(),
                data["full_name"].strip(),
                data["phone"].strip(),
                data["address"].strip(),
                data["city"].strip(),
                data["state"].strip(),
                data["pincode"].strip(),
                address_id,
                session["customer_id"]
            )
        )

        if cursor.rowcount == 0:
            return jsonify({"message": "Address not found."}), 404

        connection.commit()

        return jsonify({"message": "Address updated successfully."})

    finally:
        connection.close() 
@app.route("/api/customer-addresses/<int:address_id>", methods=["DELETE"])
def delete_customer_address(address_id):
    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute(
            """
            DELETE FROM customer_addresses
            WHERE id = ? AND user_id = ?
            """,
            (address_id, session["customer_id"])
        )

        if cursor.rowcount == 0:
            return jsonify({"message": "Address not found."}), 404

        connection.commit()

        return jsonify({
            "message": "Address deleted successfully."
        })

    finally:
        connection.close()                 
@app.route("/api/customer-order-summary")
def customer_order_summary_api():

    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        summary = connection.execute("""
            SELECT
                COUNT(*) AS total_orders,

                SUM(CASE
                    WHEN status = 'Pending' THEN 1
                    ELSE 0
                END) AS pending_orders,

                SUM(CASE
                    WHEN status = 'Delivered' THEN 1
                    ELSE 0
                END) AS delivered_orders,

                COALESCE(SUM(CASE
                    WHEN status != 'Cancelled' THEN total
                    ELSE 0
                END), 0) AS total_spending

            FROM orders
            WHERE user_id = ?
        """, (session["customer_id"],)).fetchone()

        return jsonify({
            "total_orders": summary["total_orders"] or 0,
            "pending_orders": summary["pending_orders"] or 0,
            "delivered_orders": summary["delivered_orders"] or 0,
            "total_spending": summary["total_spending"] or 0
        })

    finally:
        connection.close()
@app.route("/api/customer-recent-orders")
def customer_recent_orders_api():

    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        orders = connection.execute("""
            SELECT id, total, created_at, status
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 5
        """, (session["customer_id"],)).fetchall()

        result = []

        for order in orders:
            result.append({
                "id": order["id"],
                "total": order["total"],
                "created_at": order["created_at"],
                "status": order["status"]
            })

        return jsonify(result)

    finally:
        connection.close()        
@app.route("/api/update-customer-profile", methods=["POST"])
def update_customer_profile_api():

    if "customer_id" not in session:
        return jsonify({"message": "Please login first."}), 401

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()

    if not name or not email:
        return jsonify({
            "message": "Name and email are required."
        }), 400

    if len(name) > 100 or len(email) > 254:
        return jsonify({
            "message": "Name or email is too long."
        }), 400

    if "@" not in email or "." not in email:
        return jsonify({
            "message": "Please enter a valid email."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            UPDATE users
            SET name = ?, email = ?
            WHERE id = ?
        """, (name, email, session["customer_id"]))

        if connection.total_changes == 0:
            return jsonify({
                "message": "Customer not found."
            }), 404

        connection.commit()

        return jsonify({
            "message": "Profile updated successfully!"
        })

    except sqlite3.IntegrityError:
        return jsonify({
            "message": "This email is already registered."
        }), 409

    finally:
        connection.close()          
@app.route("/admin")
@admin_required
def admin_page():
    return send_from_directory(FRONTEND_FOLDER, "admin.html")
@app.route("/api/admin/payments", methods=["GET"])
@admin_required
def admin_payments():
    connection = None

    try:
        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        payments = cursor.execute("""
            SELECT
                id,
                razorpay_order_id,
                razorpay_payment_id,
                amount,
                currency,
                status,
                order_id,
                created_at,
                paid_at
            FROM payments
            ORDER BY id DESC
        """).fetchall()

        return jsonify({
            "success": True,
            "payments": [dict(payment) for payment in payments]
        }), 200

    except Exception:
        app.logger.exception("Admin payment history error")
        return jsonify({
            "success": False,
            "error": "Could not load payment history."
        }), 500

    finally:
        if connection is not None:
            connection.close()

@app.route("/order-details")
@admin_required
def order_details_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "order-details.html"
    )
@app.route("/test-order-details")
def test_order_details():
    return "Order Details route test is working!"
@admin_required
def order_details_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "order-details.html"
    )

# --------------------------------------------------
# PROTECTED ORDER APIs
# --------------------------------------------------

@app.route("/api/orders")
@admin_required
def get_orders():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        orders = connection.execute(
            "SELECT * FROM orders ORDER BY id DESC"
        ).fetchall()

        result = []

        for order in orders:
            try:
                products = json.loads(order["products"])
            except (ValueError, TypeError):
                products = []

            result.append({
                "id": order["id"],
                "customer_name": order["customer_name"],
                "email": order["email"],
                "phone": order["phone"],
                "address": order["address"],
                "total": order["total"],
                "products": products,
                "created_at": order["created_at"],
                "status": order["status"]
            })

        return jsonify(result)

    finally:
        connection.close()

@app.route("/api/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order_status(order_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")

    allowed_statuses = [
        "Pending", "Shipped", "Delivered", "Cancelled"
    ]

    if status not in allowed_statuses:
        return jsonify({"error": "Invalid order status."}), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("BEGIN")
        cursor = connection.cursor()

        order = cursor.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()

        if order is None:
            connection.rollback()
            return jsonify({"error": "Order not found."}), 404

        old_status = order["status"]

        if old_status == "Cancelled":
            connection.rollback()
            return jsonify({
                "error": "This order is already cancelled and cannot be changed."
            }), 400

        if status == "Cancelled" and old_status != "Pending":
            connection.rollback()
            return jsonify({
                "error": "Only Pending orders can be cancelled."
            }), 400

        # Update order status and delivery timestamp
        cursor.execute(
            """
            UPDATE orders
            SET status = ?,
                delivered_at = CASE
                    WHEN ? = 'Delivered'
                    THEN COALESCE(delivered_at, CURRENT_TIMESTAMP)
                    ELSE NULL
                END
            WHERE id = ?
            """,
            (status, status, order_id)
        )
# Save order status tracking history
        if status != old_status:
            tracking_notes = {
                "Pending": "Your order is pending.",
                "Shipped": "Your order has been shipped.",
                "Delivered": "Your order has been delivered successfully.",
                "Cancelled": "Your order has been cancelled."
            }

            cursor.execute("""
                INSERT INTO order_tracking (
                    order_id,
                    status,
                    note
                )
                VALUES (?, ?, ?)
            """, (
                order_id,
                status,
                tracking_notes[status]
            ))
        # Restore stock if order is cancelled
        if status == "Cancelled":
            products = json.loads(order["products"])

            if any(
                not isinstance(item, dict)
                or not str(item.get("id", "")).isdigit()
                or int(item.get("id", 0)) < 1
                for item in products
            ):
                connection.rollback()
                return jsonify({
                    "error": (
                        "This old order has no product IDs. "
                        "Stock cannot be restored safely."
                    )
                }), 400

            for item in products:
                product_id = int(item.get("id", 0))
                quantity = int(item.get("quantity", 0))

                if product_id < 1 or quantity < 1:
                    connection.rollback()
                    return jsonify({
                        "error": "Invalid product data in order."
                    }), 400

                product = cursor.execute("""
                    SELECT stock
                    FROM products
                    WHERE id = ?
                """, (product_id,)).fetchone()

                if product is None:
                    connection.rollback()
                    return jsonify({
                        "error": "Product not found."
                    }), 400

                previous_stock = int(product["stock"])

                cursor.execute("""
                    UPDATE products
                    SET stock = stock + ?
                    WHERE id = ?
                """, (quantity, product_id))

                if cursor.rowcount != 1:
                    connection.rollback()
                    return jsonify({
                        "error": "Stock was not restored."
                    }), 400

                cursor.execute("""
                    INSERT INTO inventory_history (
                        product_id,
                        previous_stock,
                        changed_stock,
                        new_stock,
                        change_type,


note
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    product_id,
                    previous_stock,
                    quantity,
                    previous_stock + quantity,
                    "Order Cancelled",
                    "Stock restored from order #" + str(order_id)
                ))

        # Create customer notification
        if status != old_status and order["user_id"] is not None:
            notification_details = {
                "Pending": (
                    "Order Status Updated",
                    f"Your order #{order_id} is now Pending."
                ),
                "Shipped": (
                    "Your Order Has Shipped",
                    f"Good news! Your order #{order_id} has been shipped."
                ),
                "Delivered": (
                    "Your Order Has Been Delivered",
                    f"Your order #{order_id} has been delivered successfully."
                ),
                "Cancelled": (
                    "Your Order Has Been Cancelled",
                    f"Your order #{order_id} has been cancelled."
                )
            }

            title, message = notification_details[status]

            cursor.execute("""
                INSERT INTO notifications
                (user_id, title, message, link)
                VALUES (?, ?, ?, ?)
            """, (
                order["user_id"],
                title,
                message,
                "/my-orders"
            ))

        connection.commit()

        # Send order status update email
        if status != old_status:
            try:
                status_messages = {
                    "Pending": "Your order is now Pending.",
                    "Shipped": "Good news! Your order has been shipped.",
                    "Delivered": "Your order has been delivered successfully.",
                    "Cancelled": "Your order has been cancelled."
                }

                customer_email = order["email"]

                if customer_email:
                    message = Message(
                        subject=f"Order #{order_id} Status Update: {status}",
                        recipients=[customer_email],
                        body=(
                            f"Hello {order['customer_name']},\n\n"
                            f"Your order #{order_id} status has been updated.\n\n"
                            f"Previous Status: {old_status}\n"
                            f"New Status: {status}\n\n"
                            f"{status_messages[status]}\n\n"
                            "Thank you for shopping with us!"
                        )
                    )

                    mail.send(message)

            except Exception:
                app.logger.exception(
                    "Status update email failed for order %s",
                    order_id
                )

        return jsonify({
            "message": "Order status updated successfully.",
            "id": order_id,
            "status": status
        })

    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        connection.rollback()
        app.logger.exception("Order status update failed")

        return jsonify({
            "error": "Could not update order status."
        }), 500

    finally:
        connection.close()
# Admin Dashboard Analytics API
@app.route("/api/admin/analytics", methods=["GET"])
@admin_required
def admin_analytics():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        # Monthly Revenue
        monthly_revenue = connection.execute("""
            SELECT
                strftime('%Y-%m', created_at) AS month,
                SUM(total) AS revenue
            FROM orders
            WHERE status != 'Cancelled'
            GROUP BY strftime('%Y-%m', created_at)
            ORDER BY month DESC
            LIMIT 12
        """).fetchall()

        # Top Selling Products
        orders = connection.execute("""
            SELECT products
            FROM orders
            WHERE status != 'Cancelled'
        """).fetchall()

        product_sales = {}

        for order in orders:
            items = json.loads(order["products"] or "[]")

            for item in items:
                product_name = item.get("name", "Unknown Product")
                quantity = int(item.get("quantity", 0))

                if product_name not in product_sales:
                    product_sales[product_name] = 0

                product_sales[product_name] += quantity

        top_products = sorted(
            product_sales.items(),
            key=lambda item: item[1],
            reverse=True
        )[:5]

        return jsonify({
            "monthly_revenue": [
                dict(row) for row in monthly_revenue
            ],
            "top_products": [
                {
                    "product_name": name,
                    "total_sold": quantity
                }
                for name, quantity in top_products
            ]
        })

    except (ValueError, TypeError, json.JSONDecodeError):
        return jsonify({
            "error": "Unable to calculate analytics."
        }), 500

    finally:
        connection.close() 
  # Sales Conversion Funnel: Track Analytics Events
@app.route("/api/analytics/track", methods=["POST"])
def track_analytics_event():
    data = request.get_json(silent=True) or {}

    allowed_events = [
        "product_view",
        "add_to_cart",
        "checkout_started"
    ]

    visitor_id = data.get("visitor_id")
    event_type = data.get("event_type")
    product_id = data.get("product_id")
    session_id = data.get("session_id")

    if not visitor_id or len(str(visitor_id)) > 100:
        return jsonify({"error": "Invalid visitor ID."}), 400

    if event_type not in allowed_events:
        return jsonify({"error": "Invalid event type."}), 400

    connection = sqlite3.connect(DATABASE)

    try:
        if product_id is not None:
            product = connection.execute(
                "SELECT id FROM products WHERE id = ?",
                (product_id,)
            ).fetchone()

            if not product:
                return jsonify({"error": "Invalid product."}), 400

        customer_id = session.get("customer_id")

        connection.execute("""
            INSERT INTO analytics_events
            (visitor_id, user_id, event_type, product_id, session_id)
            VALUES (?, ?, ?, ?, ?)
        """, (
            str(visitor_id),
            customer_id,
            event_type,
            product_id,
            str(session_id)[:100] if session_id else None
        ))

        connection.commit()

        return jsonify({"message": "Event tracked successfully."}), 200

    except (sqlite3.Error, TypeError, ValueError):
        connection.rollback()
        return jsonify({"error": "Unable to track event."}), 500

    finally:
        connection.close()  
# Admin Sales Conversion Funnel Analytics API
@app.route("/api/admin/conversion-funnel", methods=["GET"])
@admin_required
def admin_conversion_funnel():

    period = request.args.get("period", "all")

    date_filters = {
        "today": "date(created_at) = date('now')",
        "7days": "created_at >= datetime('now', '-7 days')",
        "30days": "created_at >= datetime('now', '-30 days')",
        "all": "1 = 1"
    }

    if period not in date_filters:
        return jsonify({"error": "Invalid date filter."}), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        result = connection.execute(f"""
            SELECT
                COUNT(DISTINCT CASE
                    WHEN event_type = 'product_view'
                    THEN visitor_id
                END) AS visitors,

                COUNT(DISTINCT CASE
                    WHEN event_type = 'add_to_cart'
                    THEN visitor_id
                END) AS add_to_cart,

                COUNT(DISTINCT CASE
                    WHEN event_type = 'checkout_started'
                    THEN visitor_id
                END) AS checkout_started,

                COUNT(DISTINCT CASE
                    WHEN event_type = 'purchase_completed'
                    THEN visitor_id
                END) AS purchases

            FROM analytics_events
            WHERE {date_filters[period]}
        """).fetchone()

        visitors = result["visitors"] or 0
        add_to_cart = result["add_to_cart"] or 0
        checkout_started = result["checkout_started"] or 0
        purchases = result["purchases"] or 0

        conversion_rate = (
            round((purchases / visitors) * 100, 2)
            if visitors > 0 else 0
        )

        return jsonify({
            "visitors": visitors,
            "add_to_cart": add_to_cart,
            "checkout_started": checkout_started,
            "purchases": purchases,
            "conversion_rate": conversion_rate,
            "period": period
        })

    except sqlite3.Error:
        app.logger.exception("Conversion funnel analytics failed")

        return jsonify({
            "error": "Unable to load conversion funnel."
        }), 500

    finally:
        connection.close()         
# Admin: Get All Product Reviews
@app.route("/api/admin/product-reviews", methods=["GET"])
@admin_required
def admin_get_product_reviews():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        reviews = connection.execute(
            """
            SELECT
                product_reviews.id,
                product_reviews.rating,
                product_reviews.review,
                product_reviews.created_at,
                users.name AS customer_name,
                products.name AS product_name
            FROM product_reviews
            JOIN users
                ON product_reviews.user_id = users.id
            JOIN products
                ON product_reviews.product_id = products.id
            ORDER BY product_reviews.id DESC
            """
        ).fetchall()

        return jsonify([dict(row) for row in reviews])

    finally:
        connection.close()
# Admin Inventory Overview API
@app.route("/api/admin/inventory", methods=["GET"])
@admin_required
def admin_inventory():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        total_products = connection.execute("""
            SELECT COUNT(*) AS total
            FROM products
        """).fetchone()["total"]

        total_stock = connection.execute("""
            SELECT COALESCE(SUM(stock), 0) AS total
            FROM products
        """).fetchone()["total"]

        low_stock = connection.execute("""
            SELECT COUNT(*) AS total
            FROM products
            WHERE stock > 0 AND stock <= 5
        """).fetchone()["total"]

        out_of_stock = connection.execute("""
            SELECT COUNT(*) AS total
            FROM products
            WHERE stock = 0
        """).fetchone()["total"]

        return jsonify({
            "total_products": total_products,
            "total_stock": total_stock,
            "low_stock": low_stock,
            "out_of_stock": out_of_stock
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()   
        # Admin Low Stock Products API
@app.route("/api/admin/low-stock-products", methods=["GET"])
@admin_required
def admin_low_stock_products():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        products = connection.execute("""
            SELECT id, name, stock
            FROM products
            WHERE stock <= 5
            ORDER BY stock ASC
        """).fetchall()

        return jsonify({
            "products": [dict(product) for product in products]
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()     
# Admin Stock Update API
@app.route("/api/admin/inventory/update", methods=["POST"])
@admin_required
def admin_update_inventory():

    data = request.get_json(silent=True) or {}

    product_id = data.get("product_id")
    action = data.get("action")
    quantity = data.get("quantity")
    note = data.get("note", "").strip()

    # Validate product ID
    try:
        product_id = int(product_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid product ID."}), 400

    # Validate quantity
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        return jsonify({"error": "Quantity must be a positive whole number."}), 400

    if action not in ("add", "reduce"):
        return jsonify({"error": "Invalid stock action."}), 400

    if not isinstance(note, str) or len(note) > 250:
        return jsonify({"error": "Reason must be under 250 characters."}), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        product = connection.execute("""
            SELECT id, name, stock
            FROM products
            WHERE id = ?
        """, (product_id,)).fetchone()

        if not product:
            return jsonify({"error": "Product not found."}), 404

        previous_stock = product["stock"]

        if action == "add":
            new_stock = previous_stock + quantity
            change_type = "Stock Added"
            changed_stock = quantity

        else:
            if quantity > previous_stock:
                return jsonify({
                    "error": "Cannot reduce more stock than available."
                }), 400

            new_stock = previous_stock - quantity
            change_type = "Stock Reduced"
            changed_stock = -quantity

        connection.execute("""
            UPDATE products
            SET stock = ?
            WHERE id = ?
        """, (new_stock, product_id))

        connection.execute("""
            INSERT INTO inventory_history (
                product_id,
                previous_stock,
                changed_stock,
                new_stock,
                change_type,
                note
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            product_id,
            previous_stock,
            changed_stock,
            new_stock,
            change_type,
            note
        ))

        connection.commit()

        return jsonify({
            "message": "Stock updated successfully.",
            "product_name": product["name"],
            "previous_stock": previous_stock,
            "changed_stock": changed_stock,
            "new_stock": new_stock
        }), 200

    except Exception as e:
        connection.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()
        # Admin: Delete Product Review
# Admin Inventory History API
@app.route("/api/admin/inventory-history", methods=["GET"])
@admin_required
def admin_inventory_history():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        history = connection.execute("""
            SELECT
                inventory_history.id,
                products.name AS product_name,
                inventory_history.previous_stock,
                inventory_history.changed_stock,
                inventory_history.new_stock,
                inventory_history.change_type,
                inventory_history.note,
                inventory_history.created_at
            FROM inventory_history
            LEFT JOIN products
                ON inventory_history.product_id = products.id
            ORDER BY inventory_history.id DESC
        """).fetchall()

        return jsonify({
            "history": [dict(row) for row in history]
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        connection.close()        
@app.route("/api/admin/product-reviews/<int:review_id>", methods=["DELETE"])
@admin_required
def admin_delete_product_review(review_id):
    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute(
            """
            DELETE FROM product_reviews
            WHERE id = ?
            """,
            (review_id,)
        )

        if cursor.rowcount == 0:
            return jsonify({
                "message": "Review not found."
            }), 404

        connection.commit()

        return jsonify({
            "message": "Review deleted successfully."
        })

    finally:
        connection.close()
# --------------------------------------------------
# SHOPPING CART AND CHECKOUT
# --------------------------------------------------

@app.route("/cart")
def cart():
    return send_from_directory(FRONTEND_FOLDER, "cart.html")
@app.route("/checkout")
def checkout_page():
    return send_from_directory(FRONTEND_FOLDER, "checkout.html")


@app.route("/order-success")
def order_success():
    return send_from_directory(
        FRONTEND_FOLDER,
        "order-success.html"
    )


@app.route("/confirmation")
def confirmation_page():
    return send_from_directory(
        FRONTEND_FOLDER,
        "confirmation.html"
    )

# ===== Apply Coupon API =====

@app.route("/api/apply-coupon", methods=["POST"])
def apply_coupon():

    data = request.get_json(silent=True) or {}

    coupon_code = data.get("coupon_code", "")
    products = data.get("products", [])

    if not isinstance(coupon_code, str):
        return jsonify({"error": "Invalid coupon code."}), 400

    coupon_code = coupon_code.strip().upper()

    if not coupon_code or len(coupon_code) > 30:
        return jsonify({"error": "Invalid coupon code."}), 400

    if not isinstance(products, list) or not products:
        return jsonify({"error": "Your cart is empty."}), 400

    connection = None

    try:
        quantities = {}

        for item in products:

            if not isinstance(item, dict):
                return jsonify({
                    "error": "Invalid cart details."
                }), 400

            product_id = int(item.get("id", 0))
            quantity = int(item.get("quantity", 1))

            if product_id < 1 or quantity < 1:
                return jsonify({
                    "error": "Invalid cart details."
                }), 400

            quantities[product_id] = (
                quantities.get(product_id, 0) + quantity
            )

        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row

        coupon = connection.execute("""
            SELECT code, discount_percentage, expiry_date, is_active
            FROM coupons
            WHERE code = ?
        """, (coupon_code,)).fetchone()

        if coupon is None:
            return jsonify({
                "error": "Invalid coupon code."
            }), 400

        if coupon["is_active"] != 1:
            return jsonify({
                "error": "This coupon is inactive."
            }), 400

        today = datetime.now().date().isoformat()

        if coupon["expiry_date"] < today:
            return jsonify({
                "error": "This coupon has expired."
            }), 400

        subtotal = 0

        for product_id, quantity in quantities.items():

            product = connection.execute("""
                SELECT price
                FROM products
                WHERE id = ?
            """, (product_id,)).fetchone()

            if product is None:
                return jsonify({
                    "error": "Product not found."
                }), 400

            subtotal += float(product["price"]) * quantity

        discount_percentage = float(
            coupon["discount_percentage"]
        )

        discount = round(
            subtotal * discount_percentage / 100, 2
        )

        final_total = round(subtotal - discount, 2)

        return jsonify({
            "success": True,
            "coupon_code": coupon["code"],
            "discount": discount,
            "discount_percentage": discount_percentage,
            "subtotal": round(subtotal, 2),
            "final_total": final_total,
            "message": (
                str(discount_percentage)
                + "% discount applied successfully!"
            )
        }), 200

    except (sqlite3.Error, TypeError, ValueError):
        app.logger.exception("Coupon validation failed")

        return jsonify({
            "error": "Could not apply coupon."
        }), 500

    finally:
        if connection is not None:
            connection.close()

@app.route("/api/create-payment-order", methods=["POST"])
def create_payment_order():

    if razorpay_client is None:
        return jsonify({
            "error": "Payment gateway is not configured."
        }), 500

    data = request.get_json(silent=True) or {}

    name = data.get("name", "")
    email = data.get("email", "")
    phone = data.get("phone", "")
    address = data.get("address", "")
    products = data.get("products", [])
    coupon_code = data.get("coupon_code", "")
    customer_id = session.get("customer_id")

    if not all(
        isinstance(value, str) and value.strip()
        for value in [name, email, phone, address]
    ):
        return jsonify({
            "error": "Please fill all customer details."
        }), 400

    if not isinstance(products, list) or not products:
        return jsonify({
            "error": "Your cart is empty."
        }), 400

    if not isinstance(coupon_code, str):
        return jsonify({
            "error": "Invalid coupon code."
        }), 400

    coupon_code = coupon_code.strip().upper()

    connection = None

    try:
        quantities = {}

        for item in products:
            if not isinstance(item, dict):
                return jsonify({
                    "error": "Invalid cart details."
                }), 400

            product_id = int(item.get("id", 0))
            quantity = int(item.get("quantity", 1))

            if product_id < 1 or quantity < 1:
                return jsonify({
                    "error": "Invalid cart details."
                }), 400

            quantities[product_id] = (
                quantities.get(product_id, 0) + quantity
            )

        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row

        cursor = connection.cursor()

        subtotal = 0
        order_products = []

        for product_id, quantity in quantities.items():

            product = cursor.execute("""
                SELECT id, name, price, stock
                FROM products
                WHERE id = ?
            """, (product_id,)).fetchone()

            if product is None:
                return jsonify({
                    "error": "Product not found."
                }), 400

            if int(product["stock"]) < quantity:
                return jsonify({
                    "error": (
                        "Not enough stock for "
                        + product["name"]
                        + ". Available stock: "
                        + str(product["stock"])
                    )
                }), 400

            price = float(product["price"])
            subtotal += price * quantity

            order_products.append({
                "id": product["id"],
                "name": product["name"],
                "price": price,
                "quantity": quantity
            })

        subtotal = round(subtotal, 2)
        discount = 0
        discount_percentage = 0

        if coupon_code:

            coupon = cursor.execute("""
                SELECT code, discount_percentage,
                       expiry_date, is_active
                FROM coupons
                WHERE code = ?
            """, (coupon_code,)).fetchone()

            if coupon is None:
                return jsonify({
                    "error": "Invalid coupon code."
                }), 400

            if coupon["is_active"] != 1:
                return jsonify({
                    "error": "This coupon is inactive."
                }), 400

            today = datetime.now().date().isoformat()

            if coupon["expiry_date"] < today:
                return jsonify({
                    "error": "This coupon has expired."
                }), 400

            discount_percentage = float(
                coupon["discount_percentage"]
            )

            discount = round(
                subtotal * discount_percentage / 100, 2
            )

        total = round(subtotal - discount, 2)

        if total <= 0:
            return jsonify({
                "error": "Invalid payment amount."
            }), 400

        amount_paise = int(round(total * 100))

        checkout_data = {
            "name": name.strip(),
            "email": email.strip(),
            "phone": phone.strip(),
            "address": address.strip(),
            "customer_id": customer_id,
            "products": order_products,
            "coupon_code": coupon_code,
            "subtotal": subtotal,
            "discount": discount,
            "discount_percentage": discount_percentage,
            "total": total
        }

        razorpay_order = razorpay_client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": "checkout_" + str(
                int(datetime.now().timestamp())
            )
        })

        razorpay_order_id = razorpay_order["id"]

        cursor.execute("""
            INSERT INTO payments (
                razorpay_order_id,
                amount,
                currency,
                status,
                checkout_data
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            razorpay_order_id,
            amount_paise,
            "INR",
            "Created",
            json.dumps(checkout_data)
        ))

        connection.commit()

        return jsonify({
            "success": True,
            "razorpay_order_id": razorpay_order_id,
            "amount": amount_paise,
            "currency": "INR",
            "key_id": RAZORPAY_KEY_ID
        }), 200 
    except (sqlite3.Error, TypeError, ValueError, KeyError):
        if connection is not None:
            connection.rollback()

        app.logger.exception(
            "Payment order creation failed"
        )

        return jsonify({
            "error": "Could not create payment order."
        }), 500

    except Exception:
        if connection is not None:
            connection.rollback()

        app.logger.exception(
            "Razorpay API error"
        )

        return jsonify({
            "error": "Payment gateway error. Please try again."
        }), 502

    finally:
        if connection is not None:
            connection.close() 

@app.route("/api/verify-payment", methods=["POST"])
def verify_payment():
    if razorpay_client is None:
        return jsonify({"error": "Payment gateway is not configured."}), 500

    data = request.get_json(silent=True) or {}

    payment_id = data.get("razorpay_payment_id")
    razorpay_order_id = data.get("razorpay_order_id")
    signature = data.get("razorpay_signature")

    if not all(
        isinstance(value, str) and value.strip()
        for value in [payment_id, razorpay_order_id, signature]
    ):
        return jsonify({"error": "Invalid payment details."}), 400

    connection = None

    try:
        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        payment_record = cursor.execute("""
            SELECT *
            FROM payments
            WHERE razorpay_order_id = ?
        """, (razorpay_order_id,)).fetchone()

        if payment_record is None:
            return jsonify({"error": "Payment order not found."}), 404

        # Verify Razorpay signature
        razorpay_client.utility.verify_payment_signature({
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        })

        # Confirm payment details directly with Razorpay
        payment_details = razorpay_client.payment.fetch(payment_id)

        if (
            payment_details.get("order_id") != razorpay_order_id
            or int(payment_details.get("amount", 0)) != int(payment_record["amount"])
            or payment_details.get("status") != "captured"
        ):
            return jsonify({
                "error": "Payment is not captured yet. Please contact support if money was deducted."
            }), 400

        connection.execute("BEGIN IMMEDIATE")

        # Prevent duplicate order creation
        payment_record = cursor.execute("""
            SELECT *
            FROM payments
            WHERE razorpay_order_id = ?
        """, (razorpay_order_id,)).fetchone()

        if payment_record["status"] == "Paid" and payment_record["order_id"]:
            return jsonify({
                "success": True,
                "order_id": payment_record["order_id"],
                "message": "Payment was already verified."
            }), 200

        if payment_record["status"] != "Created":
            return jsonify({"error": "This payment cannot be processed."}), 409

        checkout_data = json.loads(payment_record["checkout_data"])

        name = checkout_data["name"]
        email = checkout_data["email"]
        phone = checkout_data["phone"]
        address = checkout_data["address"]
        customer_id = checkout_data.get("customer_id")
        order_products = checkout_data["products"]
        subtotal = float(checkout_data["subtotal"])
        discount = float(checkout_data["discount"])
        discount_percentage = float(checkout_data["discount_percentage"])
        total = float(checkout_data["total"])
        coupon_code = checkout_data.get("coupon_code", "")

        # Check stock again before creating the order
        for item in order_products:
            product = cursor.execute("""
                SELECT id, name, stock
                FROM products
                WHERE id = ?
            """, (item["id"],)).fetchone()

            if product is None or int(product["stock"]) < int(item["quantity"]):
                cursor.execute("""
                    UPDATE payments
                    SET status = 'Refund Required'
                    WHERE razorpay_order_id = ?
                """, (razorpay_order_id,))
                connection.commit()

                return jsonify({
                    "error": "Payment received, but product stock is unavailable. Please contact support for a refund."
                }), 409


# Deduct stock and save inventory history
        for item in order_products:
            product = cursor.execute("""
                SELECT stock FROM products WHERE id = ?
            """, (item["id"],)).fetchone()

            previous_stock = int(product["stock"])
            quantity = int(item["quantity"])

            cursor.execute("""
                UPDATE products
                SET stock = stock - ?
                WHERE id = ? AND stock >= ?
            """, (quantity, item["id"], quantity))

            if cursor.rowcount != 1:
                raise ValueError("Stock changed. Please contact support.")

            cursor.execute("""
                INSERT INTO inventory_history (
                    product_id, previous_stock, changed_stock,
                    new_stock, change_type, note
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                item["id"],
                previous_stock,
                -quantity,
                previous_stock - quantity,
                "Order Placed",
                "Paid customer order"
            ))

        # Create the order only after payment verification
        cursor.execute("""
            INSERT INTO orders (
                customer_name, email, phone, address,
                total, products, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            name, email, phone, address,
            total, json.dumps(order_products), customer_id
        ))

        order_id = cursor.lastrowid

        # Initial order tracking
        cursor.execute("""
            INSERT INTO order_tracking (order_id, status, note)
            VALUES (?, ?, ?)
        """, (
            order_id,
            "Pending",
            "Your payment was successful and your order has been placed."
        ))

        # Customer notification
        if customer_id is not None:
            cursor.execute("""
                INSERT INTO notifications (user_id, title, message, link)
                VALUES (?, ?, ?, ?)
            """, (
                customer_id,
                "Order Placed Successfully",
                f"Your order #{order_id} has been placed successfully.",
                "/my-orders"
            ))

        # Mark payment as Paid and connect it to the local order
        cursor.execute("""
            UPDATE payments
            SET razorpay_payment_id = ?,
                status = 'Paid',
                order_id = ?,
                paid_at = CURRENT_TIMESTAMP
            WHERE razorpay_order_id = ?
              AND status = 'Created'
        """, (payment_id, order_id, razorpay_order_id))

        if cursor.rowcount != 1:
            raise ValueError("Payment record could not be updated.")
# Track Successful Purchase Event
        visitor_id = data.get("visitor_id")
        analytics_session_id = data.get("session_id")

        if (
            isinstance(visitor_id, str)
            and visitor_id.strip()
            and len(visitor_id) <= 100
        ):
            cursor.execute("""
                INSERT INTO analytics_events (
                    visitor_id,
                    user_id,
                    event_type,
                    session_id
                )
                VALUES (?, ?, ?, ?)
            """, (
                visitor_id,
                customer_id,
                "purchase_completed",
                str(analytics_session_id)[:100]
                if analytics_session_id else None
            ))
        connection.commit()
# Send confirmation email
        try:
            order_items = "\n".join(
                f"- {item['name']} x {item['quantity']} "
                f"@ ₹{float(item['price']):.2f}"
                for item in order_products
            )

            coupon_details = ""
            if coupon_code:
                coupon_details = (
                    f"\nCoupon Code: {coupon_code}\n"
                    f"Discount: {discount_percentage}% "
                    f"(₹{discount:.2f})\n"
                    f"Subtotal: ₹{subtotal:.2f}\n"
                )

            message = Message(
                subject=f"Order Confirmation - Order #{order_id}",
                recipients=[email],
                body=(
                    f"Hello {name},\n\n"
                    "Thank you for shopping with us!\n\n"
                    f"Your order #{order_id} has been placed successfully.\n\n"
                    f"Order Details:\n{order_items}\n\n"
                    f"{coupon_details}"
                    f"Total Amount: ₹{total:.2f}\n\n"
                    "Payment Status: Successful\n\n"
                    "Thank you for shopping with us!"
                )
            )

            mail.send(message)

        except Exception:
            app.logger.exception(
                "Order confirmation email failed for order %s",
                order_id
            )

        return jsonify({
            "success": True,
            "order_id": order_id,
            "message": "Payment verified and order placed successfully."
        }), 200

    except razorpay.errors.SignatureVerificationError:
        if connection is not None:
            connection.rollback()

        return jsonify({
            "error": "Payment signature verification failed."
        }), 400

    except (sqlite3.Error, TypeError, ValueError, KeyError, AttributeError):
        if connection is not None:
            connection.rollback()

        app.logger.exception("Payment verification failed")

        return jsonify({
            "error": "Could not complete payment verification."
        }), 500

    except Exception:
        if connection is not None:
            connection.rollback()

        app.logger.exception("Razorpay payment verification error")

        return jsonify({
            "error": "Payment verification failed. Please contact support."
        }), 500

    finally:
        if connection is not None:
            connection.close()
@app.route("/api/mark-payment-failed", methods=["POST"])
def mark_payment_failed():
    if razorpay_client is None:
        return jsonify({"error": "Payment gateway is not configured."}), 500

    data = request.get_json(silent=True) or {}

    payment_id = data.get("razorpay_payment_id")
    razorpay_order_id = data.get("razorpay_order_id")

    if not all(
        isinstance(value, str) and value.strip()
        for value in [payment_id, razorpay_order_id]
    ):
        return jsonify({"error": "Invalid payment details."}), 400

    connection = None

    try:
        # Confirm the failed payment directly with Razorpay
        payment_details = razorpay_client.payment.fetch(payment_id)

        if (
            payment_details.get("order_id") != razorpay_order_id
            or payment_details.get("status") != "failed"
        ):
            return jsonify({
                "error": "Payment failure could not be verified."
            }), 400

        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE payments
            SET razorpay_payment_id = ?,
                status = 'Failed'
            WHERE razorpay_order_id = ?
              AND status = 'Created'
        """, (payment_id, razorpay_order_id))

        if cursor.rowcount == 0:
            existing = cursor.execute("""
                SELECT status
                FROM payments
                WHERE razorpay_order_id = ?
            """, (razorpay_order_id,)).fetchone()

            if existing and existing["status"] == "Failed":
                return jsonify({
                    "success": True,
                    "message": "Payment already marked as failed."
                }), 200

            return jsonify({
                "error": "Payment record not found or already processed."
            }), 409

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Failed payment status saved."
        }), 200

    except razorpay.errors.BadRequestError:
        app.logger.exception("Razorpay payment lookup failed")
        return jsonify({
            "error": "Could not verify payment with Razorpay."
        }), 400

    except Exception:
        if connection is not None:
            connection.rollback()

        app.logger.exception("Failed payment status update failed")

        return jsonify({
            "error": "Could not update payment status."
        }), 500

    finally:
        if connection is not None:
            connection.close()                     
# ===== Submit Product Review API =====
@app.route("/place-order", methods=["POST"])
def place_order():
    return jsonify({
        "error": "Direct order placement is disabled. Please use online payment."
    }), 410
@app.route("/api/products/<int:product_id>/reviews", methods=["POST"])
def submit_product_review(product_id):

    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify({
            "error": "Please login to submit a review."
        }), 401

    data = request.get_json(silent=True) or {}

    rating = data.get("rating")
    review = data.get("review", "")

    if (
        isinstance(rating, bool)
        or not isinstance(rating, int)
        or rating < 1
        or rating > 5
    ):
        return jsonify({
            "error": "Rating must be between 1 and 5."
        }), 400

    if not isinstance(review, str):
        return jsonify({
            "error": "Invalid review."
        }), 400

    review = review.strip()

    if not review or len(review) > 1000:
        return jsonify({
            "error": "Review must contain 1 to 1000 characters."
        }), 400

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:

        product = connection.execute("""
            SELECT id
            FROM products
            WHERE id = ?
        """, (product_id,)).fetchone()

        if product is None:
            return jsonify({
                "error": "Product not found."
            }), 404

        orders = connection.execute("""
            SELECT products
            FROM orders
            WHERE user_id = ?
        """, (customer_id,)).fetchall()

        purchased = False

        for order in orders:

            try:
                order_products = json.loads(order["products"])
            except (TypeError, ValueError):
                continue

            if not isinstance(order_products, list):
                continue

            for item in order_products:

                if not isinstance(item, dict):
                    continue

                try:
                    if int(item.get("id", 0)) == product_id:
                        purchased = True
                        break
                except (TypeError, ValueError):
                    continue

            if purchased:
                break

        if not purchased:
            return jsonify({
                "error": "You can review only products you have purchased."
            }), 403

        connection.execute("""
            INSERT INTO product_reviews
                (user_id, product_id, rating, review)
            VALUES (?, ?, ?, ?)
        """, (
            customer_id,
            product_id,
            rating,
            review
        ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Your review has been submitted successfully."
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "You have already reviewed this product."
        }), 409

    finally:
        connection.close()
@app.route("/test-static")
def test_static():
    return {
        "static_folder": app.static_folder,
        "script_exists": os.path.isfile(
            os.path.join(STATIC_FOLDER, "script.js")
        ),
        "css_exists": os.path.isfile(
            os.path.join(STATIC_FOLDER, "style.css")
        )
    }


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------
# ===== Product Management API =====

@app.route("/api/products", methods=["GET"])
@admin_required
def get_products():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT id, name, price, description,
                   stock, image_url, created_at
            FROM products
            ORDER BY id DESC
        """).fetchall()

        return jsonify([dict(row) for row in rows]), 200

    finally:
        connection.close()


@app.route("/api/products", methods=["POST"])
@admin_required
def add_product():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    price = data.get("price")
    stock = data.get("stock")
    description = data.get("description", "")
    image_url = data.get("image_url", "")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "Product name is required."}), 400

    try:
        price = float(price)
        stock = int(stock)

        if price < 0 or stock < 0:
            raise ValueError

        if isinstance(data.get("stock"), bool):
            raise ValueError

        if stock != float(data.get("stock")):
            raise ValueError

        if not all(isinstance(value, str) for value in
                   [description, image_url]):
            raise ValueError

    except (TypeError, ValueError, OverflowError):
        return jsonify({
            "error": "Enter a valid price and whole-number stock quantity."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute("""
            INSERT INTO products
                (name, price, description, stock, image_url)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name.strip(),
            price,
            description.strip(),
            stock,
            image_url.strip()
        ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Product added successfully.",
            "product_id": cursor.lastrowid
        }), 201

    finally:
        connection.close()
        # ===== Edit Product =====

@app.route("/api/products/<int:product_id>", methods=["PUT"])
@admin_required
def update_product(product_id):
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    price = data.get("price")
    stock = data.get("stock")
    description = data.get("description", "")
    image_url = data.get("image_url", "")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "Product name is required."}), 400

    if not isinstance(description, str) or not isinstance(image_url, str):
        return jsonify({"error": "Invalid description or image URL."}), 400

    try:
        price = float(price)
        stock = int(stock)

        if price < 0 or stock < 0:
            raise ValueError

        if isinstance(data.get("stock"), bool):
            raise ValueError

        if stock != float(data.get("stock")):
            raise ValueError

    except (TypeError, ValueError, OverflowError):
        return jsonify({"error": "Enter a valid price and stock."}), 400

    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute("""
            UPDATE products
            SET name = ?, price = ?, stock = ?,
                description = ?, image_url = ?
            WHERE id = ?
        """, (
            name.strip(), price, stock,
            description.strip(), image_url.strip(), product_id
        ))

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({"error": "Product not found."}), 404

        return jsonify({
            "success": True,
            "message": "Product updated successfully."
        }), 200

    finally:
        connection.close()

# ===== Customer Management API =====

@app.route("/api/admin/customers", methods=["GET"])
@admin_required
def get_admin_customers():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        customers = connection.execute("""
            SELECT
                u.id,
                u.name,
                u.email,
                u.created_at,
                COUNT(o.id) AS total_orders,
                COALESCE(SUM(o.total), 0) AS total_spending,
                CASE
    WHEN COALESCE(u.is_blocked, 0) = 1
    THEN 'Blocked'
    ELSE 'Active'
END AS account_status
            FROM users u
            LEFT JOIN orders o
                ON LOWER(u.email) = LOWER(o.email)
            GROUP BY
                u.id, u.name, u.email, u.created_at
            ORDER BY u.id DESC
        """).fetchall()

        return jsonify([
            dict(customer) for customer in customers
        ]), 200

    finally:
        connection.close()
@app.route("/api/admin/sales-analytics", methods=["GET"])
@admin_required
def sales_analytics_api():

    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        # Date filter
        conditions = []
        params = []

        if start_date:
            conditions.append("DATE(created_at) >= DATE(?)")
            params.append(start_date)

        if end_date:
            conditions.append("DATE(created_at) <= DATE(?)")
            params.append(end_date)

        where_clause = ""
        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)

        # Get orders
        orders = connection.execute(
            "SELECT id, total, products, created_at, status FROM orders"
            + where_clause,
            params
        ).fetchall()

        total_orders = len(orders)
        revenue = 0
        status_counts = {
            "Pending": 0,
            "Shipped": 0,
            "Delivered": 0,
            "Cancelled": 0
        }

        best_products = {}

        for order in orders:
            status = order["status"] or "Pending"

            if status in status_counts:
                status_counts[status] += 1

            # Exclude cancelled orders from sales
            if status != "Cancelled":
                revenue += float(order["total"] or 0)

                # Calculate best-selling products
                try:
                    items = json.loads(order["products"])

                    if isinstance(items, list):
                        for item in items:
                            name = item.get("name", "Unknown Product")
                            quantity = int(item.get("quantity", 0) or 0)
                            price = float(item.get("price", 0) or 0)

                            if name not in best_products:
                                best_products[name] = {
                                    "product_name": name,
                                    "total_quantity": 0,
                                    "total_sales": 0
                                }

                            best_products[name]["total_quantity"] += quantity
                            best_products[name]["total_sales"] += price * quantity

                except (ValueError, TypeError, AttributeError):
                    pass

        # Monthly sales
        monthly_sales = connection.execute(
            """
            SELECT
                strftime('%Y-%m', created_at) AS period,
                SUM(total) AS sales
            FROM orders
            """ + where_clause +
            (" AND " if where_clause else " WHERE ") +
            "status != 'Cancelled' GROUP BY period ORDER BY period",
            params
        ).fetchall()

        # Daily sales
        daily_sales = connection.execute(
            """
            SELECT
                DATE(created_at) AS period,
                SUM(total) AS sales
            FROM orders
            """ + where_clause +
            (" AND " if where_clause else " WHERE ") +
            "status != 'Cancelled' GROUP BY period ORDER BY period",
            params
        ).fetchall()

        # Top 5 best-selling products
        top_products = sorted(
            best_products.values(),
            key=lambda x: x["total_quantity"],
            reverse=True
        )[:5]

        return jsonify({
            "total_orders": total_orders,
            "total_revenue": round(revenue, 2),
            "status_counts": status_counts,
            "monthly_sales": [
                dict(row) for row in monthly_sales
            ],
            "daily_sales": [
                dict(row) for row in daily_sales
            ],
            "best_selling_products": top_products
        }), 200

    finally:
        connection.close()
# ===== Admin Product Reviews API =====

@app.route("/api/admin/reviews", methods=["GET"])
@admin_required
def get_admin_reviews():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        reviews = connection.execute("""
            SELECT
                product_reviews.id,
                products.name AS product_name,
                users.name AS customer_name,
                product_reviews.rating,
                product_reviews.review,
                product_reviews.created_at

            FROM product_reviews

            JOIN products
                ON product_reviews.product_id = products.id

            JOIN users
                ON product_reviews.user_id = users.id

            ORDER BY product_reviews.id DESC
        """).fetchall()

        return jsonify([
            dict(review) for review in reviews
        ]), 200

    finally:
        connection.close()        
        # ===== Customer Order History API =====
# ===== Block / Unblock Customer API =====
# ===== Admin Delete Product Review API =====

@app.route("/api/admin/reviews/<int:review_id>", methods=["DELETE"])
@admin_required
def delete_product_review(review_id):

    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute("""
            DELETE FROM product_reviews
            WHERE id = ?
        """, (review_id,))

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Review not found."
            }), 404

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Review deleted successfully."
        }), 200

    finally:
        connection.close()
@app.route(
    "/api/admin/customers/<int:customer_id>/block",
    methods=["POST"]
)
@admin_required
def update_customer_block_status(customer_id):

    data = request.get_json(silent=True) or {}
    is_blocked = data.get("is_blocked")

    if not isinstance(is_blocked, bool):
        return jsonify({
            "error": "Invalid block status."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:

        customer = connection.execute("""
            SELECT id
            FROM users
            WHERE id = ?
        """, (customer_id,)).fetchone()

        if customer is None:
            return jsonify({
                "error": "Customer not found."
            }), 404

        connection.execute("""
            UPDATE users
            SET is_blocked = ?
            WHERE id = ?
        """, (1 if is_blocked else 0, customer_id))

        connection.commit()

        return jsonify({
            "success": True,
            "message": (
                "Customer blocked successfully."
                if is_blocked
                else "Customer unblocked successfully."
            )
        }), 200

    finally:
        connection.close()
@app.route(
    "/api/admin/customers/<int:customer_id>/orders",
    methods=["GET"]
)
@admin_required
def get_customer_order_history(customer_id):

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:

        customer = connection.execute("""
            SELECT id, name, email
            FROM users
            WHERE id = ?
        """, (customer_id,)).fetchone()

        if customer is None:
            return jsonify({
                "error": "Customer not found."
            }), 404

        orders = connection.execute("""
            SELECT
                id,
                customer_name,
                email,
                phone,
                address,
                total,
                products,
                created_at,
                status
            FROM orders
            WHERE LOWER(email) = LOWER(?)
            ORDER BY id DESC
        """, (customer["email"],)).fetchall()

        return jsonify({
            "customer": dict(customer),
            "orders": [dict(order) for order in orders]
        }), 200

    finally:
        connection.close()
# ===== Delete Product =====

@app.route("/api/products/<int:product_id>", methods=["DELETE"])
@admin_required
def delete_product(product_id):
    connection = sqlite3.connect(DATABASE)

    try:
        cursor = connection.execute(
            "DELETE FROM products WHERE id = ?",
            (product_id,)
        )

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({"error": "Product not found."}), 404

        return jsonify({
            "success": True,
            "message": "Product deleted successfully."
        }), 200

    finally:
        connection.close()
        print(app.url_map)
        print("APP FILE:", os.path.abspath(__file__))
@app.route("/test-email", methods=["POST"])
def test_email():
    recipient = os.getenv("MAIL_USERNAME")

    if not recipient:
        return jsonify({
            "message": "MAIL_USERNAME is not configured."
        }), 500

    try:
        message = Message(
            subject="E-commerce Website - Test Email",
            recipients=[recipient],
            body=(
                "Congratulations! "
                "Your Flask email configuration is working."
            )
        )

        mail.send(message)

        return jsonify({
            "message": "Test email sent. Check your Gmail inbox."
        }), 200

    except Exception:
        app.logger.exception("Test email failed")
        return jsonify({
            "message": (
                "Email could not be sent. "
                "Check the Flask terminal for the error."
            )
        }), 500 
    # ===== Admin Coupon Management APIs =====

@app.route("/api/admin/coupons", methods=["GET"])
@admin_required
def get_admin_coupons():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute("""
            SELECT
                id,
                code,
                discount_percentage,
                expiry_date,
                is_active,
                created_at
            FROM coupons
            ORDER BY id DESC
        """).fetchall()

        return jsonify({
            "coupons": [dict(row) for row in rows]
        }), 200

    except sqlite3.Error:
        app.logger.exception("Could not load coupons.")

        return jsonify({
            "error": "Could not load coupons."
        }), 500

    finally:
        connection.close()


@app.route("/api/admin/coupons", methods=["POST"])
@admin_required
def create_coupon():

    data = request.get_json(silent=True) or {}

    code = data.get("code", "")
    discount = data.get("discount_percentage")
    expiry_date = data.get("expiry_date", "")

    if not isinstance(code, str) or not isinstance(expiry_date, str):
        return jsonify({
            "error": "Invalid coupon details."
        }), 400

    code = code.strip().upper()
    expiry_date = expiry_date.strip()

    if not code or len(code) > 30:
        return jsonify({
            "error": "Coupon code must contain 1 to 30 characters."
        }), 400

    try:
        discount = float(discount)

        if not 0 < discount <= 100:
            raise ValueError

    except (TypeError, ValueError):
        return jsonify({
            "error": "Discount must be between 1 and 100."
        }), 400

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            INSERT INTO coupons (
                code,
                discount_percentage,
                expiry_date
            )
            VALUES (?, ?, ?)
        """, (code, discount, expiry_date))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Coupon created successfully!"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "This coupon code already exists."
        }), 409

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Could not create coupon.")

        return jsonify({
            "error": "Could not create coupon."
        }), 500

    finally:
        connection.close()  
@app.route("/api/admin/coupons/<int:coupon_id>/toggle", methods=["POST"])
@admin_required
def toggle_coupon(coupon_id):

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        coupon = connection.execute(
            "SELECT id, is_active FROM coupons WHERE id = ?",
            (coupon_id,)
        ).fetchone()

        if coupon is None:
            return jsonify({
                "error": "Coupon not found."
            }), 404

        new_status = 0 if coupon["is_active"] == 1 else 1

        connection.execute(
            "UPDATE coupons SET is_active = ? WHERE id = ?",
            (new_status, coupon_id)
        )

        connection.commit()

        return jsonify({
            "success": True,
            "is_active": new_status,
            "message": "Coupon status updated successfully."
        }), 200

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Could not update coupon status.")

        return jsonify({
            "error": "Could not update coupon status."
        }), 500

    finally:
        connection.close()          
if __name__ == "__main__":
    if "--create-admin" in sys.argv:
        create_admin_account()
    else:
        create_database()
        print("Starting e-commerce website...")
        print("REGISTERED ROUTES:")

        for rule in app.url_map.iter_rules():
            print(rule)

        app.run(debug=True)
