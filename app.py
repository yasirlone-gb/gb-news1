import os
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
import secrets
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, jsonify, session, redirect, url_for

# =====================================================================
# CONFIG & APP INIT
# =====================================================================
app = Flask(__name__)
app.secret_key = "gb-news-super-secret-key-2026"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "gbnews.db")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_BASE = os.path.join(BASE_DIR, "static", "uploads")
IMAGE_DIR = os.path.join(UPLOAD_BASE, "images")
VIDEO_DIR = os.path.join(UPLOAD_BASE, "videos")
DEV_DIR = os.path.join(UPLOAD_BASE, "developer")
AVATAR_DIR = os.path.join(UPLOAD_BASE, "avatars")

for d in [UPLOAD_BASE, IMAGE_DIR, VIDEO_DIR, DEV_DIR, AVATAR_DIR]:
    os.makedirs(d, exist_ok=True)

ALLOWED_IMAGES = {"jpg", "jpeg", "png", "webp"}
ALLOWED_VIDEOS = {"mp4", "webm", "mov"}
REACTION_TYPES = ("like", "love", "haha", "wow", "sad", "angry", "care")
ANNOUNCEMENT_TYPES = ("info", "warning", "success", "danger")

# =====================================================================
# DATABASE INIT & MIGRATION
# =====================================================================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS districts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            slug TEXT UNIQUE NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            color TEXT DEFAULT '#3b82f6'
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE,
            phone TEXT,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user','admin','super_admin')),
            district_id INTEGER,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (district_id) REFERENCES districts(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title_en TEXT NOT NULL,
            title_ur TEXT,
            content_en TEXT NOT NULL,
            content_ur TEXT,
            media_json TEXT DEFAULT '[]',
            category_id INTEGER NOT NULL,
            district_id INTEGER NOT NULL,
            author_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('draft','pending','approved','rejected','deleted')),
            rejection_reason TEXT,
            views INTEGER DEFAULT 0,
            like_count INTEGER DEFAULT 0,
            comment_count INTEGER DEFAULT 0,
            approved_by INTEGER,
            approved_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (district_id) REFERENCES districts(id),
            FOREIGN KEY (author_id) REFERENCES users(id),
            FOREIGN KEY (approved_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            district_id INTEGER,
            category_id INTEGER,
            assigned_by INTEGER NOT NULL,
            assigned_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (admin_id) REFERENCES users(id),
            FOREIGN KEY (district_id) REFERENCES districts(id),
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (assigned_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            district_id INTEGER NOT NULL,
            category_id INTEGER,
            reason TEXT NOT NULL,
            experience TEXT,
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
            reviewed_by INTEGER,
            review_reason TEXT,
            reviewed_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (district_id) REFERENCES districts(id),
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (reviewed_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS news_reactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            news_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            reaction TEXT NOT NULL CHECK(reaction IN ('like','love','haha','wow','sad','angry','care')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(news_id, user_id),
            FOREIGN KEY (news_id) REFERENCES news(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            news_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            parent_id INTEGER DEFAULT NULL,
            content TEXT NOT NULL,
            is_hidden INTEGER DEFAULT 0,
            hidden_by INTEGER DEFAULT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (news_id) REFERENCES news(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (parent_id) REFERENCES comments(id) ON DELETE CASCADE,
            FOREIGN KEY (hidden_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            news_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(news_id, user_id),
            FOREIGN KEY (news_id) REFERENCES news(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('like','comment','reply')),
            target_type TEXT DEFAULT 'news',
            target_id INTEGER,
            actor_id INTEGER,
            message TEXT,
            is_read INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (actor_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            target_type TEXT,
            target_id INTEGER,
            note TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS site_settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_by INTEGER,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (updated_by) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT DEFAULT 'info' CHECK(type IN ('info','warning','success','danger')),
            is_active INTEGER DEFAULT 1,
            dismissible INTEGER DEFAULT 1,
            priority INTEGER DEFAULT 0,
            start_at TEXT DEFAULT NULL,
            end_at TEXT DEFAULT NULL,
            created_by INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
    """)

    # ---- MIGRATION: forgot password columns (safe) ----
    cursor.execute("PRAGMA table_info(users)")
    user_cols = [c[1] for c in cursor.fetchall()]
    if "reset_code" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN reset_code TEXT DEFAULT NULL")
    if "reset_code_expiry" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN reset_code_expiry TEXT DEFAULT NULL")
    if "profile_pic" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN profile_pic TEXT DEFAULT NULL")

    # ---- SEED DISTRICTS ----
    cursor.execute("SELECT COUNT(*) FROM districts")
    if cursor.fetchone()[0] == 0:
        districts = [
            ("Gilgit", "gilgit"), ("Hunza", "hunza"), ("Nagar", "nagar"),
            ("Ghizer", "ghizer"), ("Astore", "astore"), ("Diamer", "diamer"),
            ("Skardu", "skardu"), ("Shigar", "shigar"), ("Kharmang", "kharmang"),
            ("Ghanche", "ghanche"), ("Darel", "darel"), ("Tangir", "tangir"),
            ("Roundu", "roundu"), ("Gupis-Yasin", "gupis-yasin")
        ]
        cursor.executemany("INSERT INTO districts (name, slug) VALUES (?, ?)", districts)

    # ---- SEED CATEGORIES ----
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] == 0:
        cats = [
            ("Sports", "sports", "#22c55e"), ("Health", "health", "#ef4444"),
            ("Education", "education", "#3b82f6"), ("Politics", "politics", "#8b5cf6"),
            ("Weather", "weather", "#0ea5e9"), ("Culture", "culture", "#f59e0b"),
            ("Local Issues", "local-issues", "#f97316"), ("Business", "business", "#10b981"),
            ("Technology", "technology", "#6366f1"), ("Events", "events", "#ec4899"),
            ("Crime", "crime", "#dc2626"), ("Others", "others", "#64748b")
        ]
        cursor.executemany("INSERT INTO categories (name, slug, color) VALUES (?, ?, ?)", cats)

    # ---- SEED USERS ----
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        gilgit_id = cursor.execute("SELECT id FROM districts WHERE slug='gilgit'").fetchone()[0]
        hunza_id = cursor.execute("SELECT id FROM districts WHERE slug='hunza'").fetchone()[0]
        astore_id = cursor.execute("SELECT id FROM districts WHERE slug='astore'").fetchone()[0]

        cursor.execute("""
            INSERT INTO users (full_name, username, email, password_hash, role, district_id)
            VALUES (?, ?, ?, ?, 'super_admin', ?)
        """, ("Super Admin", "superadmin", "super@gbnews.local", generate_password_hash("super123"), gilgit_id))

        cursor.execute("""
            INSERT INTO users (full_name, username, email, password_hash, role, district_id)
            VALUES (?, ?, ?, ?, 'admin', ?)
        """, ("Gilgit Sports Admin", "gilgit_sports", "gilgit@gbnews.local", generate_password_hash("admin123"), gilgit_id))
        gid = cursor.lastrowid
        sports_cat = cursor.execute("SELECT id FROM categories WHERE slug='sports'").fetchone()[0]
        cursor.execute("""
            INSERT INTO admin_assignments (admin_id, district_id, category_id, assigned_by)
            VALUES (?, ?, ?, 1)
        """, (gid, gilgit_id, sports_cat))

        cursor.execute("""
            INSERT INTO users (full_name, username, email, password_hash, role, district_id)
            VALUES (?, ?, ?, ?, 'admin', ?)
        """, ("Hunza Health Admin", "hunza_health", "hunza@gbnews.local", generate_password_hash("admin123"), hunza_id))
        hid = cursor.lastrowid
        health_cat = cursor.execute("SELECT id FROM categories WHERE slug='health'").fetchone()[0]
        cursor.execute("""
            INSERT INTO admin_assignments (admin_id, district_id, category_id, assigned_by)
            VALUES (?, ?, ?, 1)
        """, (hid, hunza_id, health_cat))

        cursor.execute("""
            INSERT INTO users (full_name, username, email, password_hash, role, district_id)
            VALUES (?, ?, ?, ?, 'user', ?)
        """, ("Demo Reporter", "reporter1", "reporter1@gbnews.local", generate_password_hash("user123"), astore_id))

    # ---- SEED SITE SETTINGS (ABOUT PAGE) ----
    cursor.execute("SELECT COUNT(*) FROM site_settings")
    if cursor.fetchone()[0] == 0:
        defaults = {
            "dev_name": "Muhammad Yasir Lone",
            "dev_photo": "",
            "dev_location": "Astore, Gilgit-Baltistan, Pakistan",
            "dev_role": "Founder & Lead Developer",
            "dev_bio": "Computer Science student aur full-stack developer. GB News mere liye sirf ek project nahi, apne ilaqe ki awaaz ko digital dunya tak pohanchane ka zariya hai.",
            "dev_motto": "Har Khabar, Har Ilaqay se — Sachi aur Mustanad",
            "dev_mission": "Gilgit-Baltistan ke har kone ki sachi, mustanad aur bar-waqt khabar samne laana — chahe wo kisi bade media outlet ne cover ki ho ya na ki ho. Ye ek community-driven platform hai jahan har shaks apni local khabar share kar sakta hai aur us district ka verified admin uski tasdeeq karta hai.",
            "dev_story": "GB News is liye banaya gaya kyunki hamare ilaqe ki local khabrein aksar bade media outlets tak nahi pohanchti. Main chahta tha ke har chhota bara waqia, har qasbe ki awaaz, ek mustanad platform par samne aaye — jahan community khud apni khabrein share kare aur usi ilaqe ke verified log uski tasdeeq karein.",
            "dev_tech_stack": "Flask, SQLite, HTML5, CSS3, Vanilla JavaScript, Chart.js",
            "dev_github": "https://github.com/yasirlone-gb",
            "dev_email": "",
            "dev_whatsapp": "",
            "dev_twitter": "",
            "dev_footer_note": "Made with ❤️ in Astore, Gilgit-Baltistan",
            "dev_version": "v1.0 (2026)"
        }
        for k, v in defaults.items():
            cursor.execute("INSERT INTO site_settings (key, value) VALUES (?, ?)", (k, v))

    # ---- SEED SAMPLE ANNOUNCEMENT ----
    cursor.execute("SELECT COUNT(*) FROM announcements")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO announcements (title, message, type, is_active, dismissible, priority, created_by)
            VALUES (?, ?, 'info', 1, 1, 1, 1)
        """, ("Welcome to GB News!",
              "Gilgit-Baltistan ki sachi aur mustanad khabrein ab ek hi platform par. Apni local khabar share karein!"))

    conn.commit()
    conn.close()

init_db()

def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# =====================================================================
# HELPERS
# =====================================================================
def log_activity(user_id, action, target_type=None, target_id=None, note=None):
    try:
        conn = get_conn()
        conn.execute("""
            INSERT INTO activity_log (user_id, action, target_type, target_id, note)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, action, target_type, target_id, note))
        conn.commit()
        conn.close()
    except Exception as e:
        print("Log error:", e)

def allowed_file(filename, allowed_set):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_set

def save_upload(file, folder, allowed_set):
    if not file or file.filename == "":
        return None
    if not allowed_file(file.filename, allowed_set):
        return None
    ext = file.filename.rsplit(".", 1)[1].lower()
    fname = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(folder, fname)
    file.save(path)
    rel = os.path.relpath(path, BASE_DIR).replace("\\", "/")
    return rel

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                return jsonify({"error": "Login required"}), 401
            if session.get("role") not in roles:
                return jsonify({"error": "Access denied"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

def page_role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login_page"))
            if session.get("role") != role:
                return render_template("errors/403.html"), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

def admin_can_moderate(admin_id, district_id, category_id):
    conn = get_conn()
    user = conn.execute("SELECT role FROM users WHERE id = ?", (admin_id,)).fetchone()
    if user and user["role"] == "super_admin":
        conn.close()
        return True
    rows = conn.execute(
        "SELECT district_id, category_id FROM admin_assignments WHERE admin_id = ?",
        (admin_id,)
    ).fetchall()
    conn.close()
    for r in rows:
        d_ok = (r["district_id"] is None) or (r["district_id"] == district_id)
        c_ok = (r["category_id"] is None) or (r["category_id"] == category_id)
        if d_ok and c_ok:
            return True
    return False

# =====================================================================
# PUBLIC PAGES
# =====================================================================
@app.route("/")
def home_page():
    return render_template("public/index.html")

@app.route("/news/<int:news_id>")
def news_detail_page(news_id):
    return render_template("public/news_detail.html", news_id=news_id)

@app.route("/about")
def about_page():
    return render_template("public/about.html")

@app.route("/login")
def login_page():
    if "user_id" in session:
        role = session.get("role")
        if role == "super_admin": return redirect("/super/dashboard")
        if role == "admin": return redirect("/admin/dashboard")
        return redirect("/user/dashboard")
    return render_template("public/login.html")

@app.route("/profile")
def profile_page():
    if "user_id" not in session:
        return redirect(url_for("login_page"))
    return render_template("shared/profile.html")

@app.route("/forgot-password")
def forgot_password_page():
    return render_template("public/forgot_password.html")

@app.route("/register")
def register_page():
    return render_template("public/register.html")

@app.route("/forbidden")
def forbidden_page():
    return render_template("errors/403.html"), 403

# =====================================================================
# USER PAGES
# =====================================================================
@app.route("/user/dashboard")
@page_role_required("user")
def user_dashboard_page():
    return render_template("user/dashboard.html")


@app.route("/user/upload")
def user_upload_page():
    if "user_id" not in session:
        return redirect(url_for("login_page"))
    return render_template("user/upload.html")


@app.route("/user/edit/<int:news_id>")
@page_role_required("user")
def user_edit_page(news_id):
    return render_template("user/edit_news.html", news_id=news_id)


@app.route("/user/my-news")
@page_role_required("user")
def user_my_news_page():
    return render_template("user/my_news.html")


@app.route("/user/apply-admin")
@page_role_required("user")
def user_apply_admin_page():
    return render_template("user/apply_admin.html")


@app.route("/user/profile")
@page_role_required("user")
def user_profile_page():
    return render_template("shared/profile.html")


@app.route("/user/bookmarks")
@page_role_required("user")
def user_bookmarks_page():
    return render_template("user/bookmarks.html")
# =====================================================================
# ADMIN PAGES
# =====================================================================
@app.route("/admin/dashboard")
@page_role_required("admin")
def admin_dashboard_page():
    return render_template("admin/dashboard.html")

@app.route("/admin/pending")
@page_role_required("admin")
def admin_pending_page():
    return render_template("admin/pending.html")

@app.route("/admin/approved")
@page_role_required("admin")
def admin_approved_page():
    return render_template("admin/approved.html")

@app.route("/admin/edit/<int:news_id>")
@page_role_required("admin")
def admin_edit_page(news_id):
    return render_template("admin/edit_news.html", news_id=news_id)

# =====================================================================
# SUPER ADMIN PAGES
# =====================================================================
@app.route("/super/dashboard")
@page_role_required("super_admin")
def super_dashboard_page():
    return render_template("super/dashboard.html")

@app.route("/super/admins")
@page_role_required("super_admin")
def super_admins_page():
    return render_template("super/admins.html")

@app.route("/super/applications")
@page_role_required("super_admin")
def super_applications_page():
    return render_template("super/applications.html")

@app.route("/super/categories")
@page_role_required("super_admin")
def super_categories_page():
    return render_template("super/categories.html")

@app.route("/super/news")
@page_role_required("super_admin")
def super_news_page():
    return render_template("super/news_all.html")

@app.route("/super/activity")
@page_role_required("super_admin")
def super_activity_page():
    return render_template("super/activity.html")

@app.route("/super/about")
@page_role_required("super_admin")
def super_about_page():
    return render_template("super/about_manage.html")

@app.route("/super/announcements")
@page_role_required("super_admin")
def super_announcements_page():
    return render_template("super/announcements.html")

# =====================================================================
# AUTH APIs
# =====================================================================
@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    full_name = (data.get("full_name") or "").strip()
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip() or None
    phone = (data.get("phone") or "").strip() or None
    password = data.get("password") or ""
    district_id = data.get("district_id") or None

    if not full_name or not username or not password:
        return jsonify({"error": "Full name, username aur password zaroori hain"}), 400
    if not email and not phone:
        return jsonify({"error": "Email ya phone mein se ek zaroori hai"}), 400
    if len(password) < 4:
        return jsonify({"error": "Password kam se kam 4 characters ka ho"}), 400

    conn = get_conn()
    if conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
        conn.close()
        return jsonify({"error": "Ye username pehle se mojood hai"}), 400
    if email and conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        conn.close()
        return jsonify({"error": "Ye email pehle se registered hai"}), 400

    cur = conn.execute("""
        INSERT INTO users (full_name, username, email, phone, password_hash, role, district_id)
        VALUES (?, ?, ?, ?, ?, 'user', ?)
    """, (full_name, username, email, phone, generate_password_hash(password), district_id))
    conn.commit()
    uid = cur.lastrowid
    conn.close()

    session["user_id"] = uid
    session["full_name"] = full_name
    session["username"] = username
    session["role"] = "user"

    return jsonify({
        "message": "Registration successful",
        "user": {"id": uid, "full_name": full_name, "username": username, "role": "user"}
    }), 201


# ---------- FORGOT PASSWORD ----------
@app.route("/api/forgot-password/request", methods=["POST"])
def api_forgot_password_request():
    data = request.get_json() or {}
    identifier = (data.get("identifier") or "").strip()

    if not identifier:
        return jsonify({"error": "Username, email ya phone daalo"}), 400

    conn = get_conn()
    user = conn.execute("""
        SELECT id, full_name, username, email, phone FROM users
        WHERE username = ? OR email = ? OR phone = ?
    """, (identifier, identifier, identifier)).fetchone()

    if not user:
        conn.close()
        return jsonify({"error": "Is username/email/phone se koi account nahi mila"}), 404

    code = str(secrets.randbelow(900000) + 100000)
    expiry = (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")

    conn.execute("""
        UPDATE users SET reset_code = ?, reset_code_expiry = ? WHERE id = ?
    """, (code, expiry, user["id"]))
    conn.commit()
    conn.close()

    return jsonify({
        "message": "Recovery code generate ho gaya (10 min valid)",
        "demo_code": code,
        "user_masked": {
            "full_name": user["full_name"],
            "username": user["username"]
        }
    }), 200


@app.route("/api/forgot-password/reset", methods=["POST"])
def api_forgot_password_reset():
    data = request.get_json() or {}
    identifier = (data.get("identifier") or "").strip()
    code = (data.get("code") or "").strip()
    new_password = data.get("new_password") or ""

    if not identifier or not code or not new_password:
        return jsonify({"error": "Saari fields zaroori hain"}), 400
    if len(new_password) < 4:
        return jsonify({"error": "Password kam se kam 4 characters ka ho"}), 400

    conn = get_conn()
    user = conn.execute("""
        SELECT id, reset_code, reset_code_expiry FROM users
        WHERE username = ? OR email = ? OR phone = ?
    """, (identifier, identifier, identifier)).fetchone()

    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404
    if not user["reset_code"] or user["reset_code"] != code:
        conn.close()
        return jsonify({"error": "Code ghalat hai"}), 400
    if user["reset_code_expiry"] < datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        conn.close()
        return jsonify({"error": "Code expire ho gaya, dobara request karo"}), 400

    conn.execute("""
        UPDATE users SET password_hash = ?, reset_code = NULL, reset_code_expiry = NULL
        WHERE id = ?
    """, (generate_password_hash(new_password), user["id"]))
    conn.commit()
    conn.close()

    return jsonify({"message": "Password reset ho gaya! Ab login karo"}), 200


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username aur password zaroori hain"}), 400

    conn = get_conn()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Ghalat username ya password"}), 401
    if not user["is_active"]:
        return jsonify({"error": "Account inactive hai"}), 403

    session["user_id"] = user["id"]
    session["full_name"] = user["full_name"]
    session["username"] = user["username"]
    session["role"] = user["role"]

    return jsonify({
        "message": "Login successful",
        "user": {
            "id": user["id"], "full_name": user["full_name"],
            "username": user["username"], "role": user["role"]
        }
    }), 200


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out"}), 200


@app.route("/api/me")
def api_me():
    if "user_id" not in session:
        return jsonify({"logged_in": False}), 200

    conn = get_conn()
    u = conn.execute("SELECT profile_pic FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    conn.close()

    return jsonify({
        "logged_in": True,
        "user": {
            "id": session["user_id"],
            "full_name": session["full_name"],
            "username": session["username"],
            "role": session["role"],
            "profile_pic": u["profile_pic"] if u else None
        }
    }), 200


@app.route("/api/profile", methods=["PUT"])
@login_required
def api_update_profile():
    data = request.get_json() or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip() or None
    phone = (data.get("phone") or "").strip() or None
    district_id = data.get("district_id") or None

    if not full_name:
        return jsonify({"error": "Full name zaroori hai"}), 400

    conn = get_conn()
    if email:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ? AND id != ?",
            (email, session["user_id"])
        ).fetchone()
        if existing:
            conn.close()
            return jsonify({"error": "Ye email pehle se kisi aur ke paas hai"}), 400

    conn.execute("""
        UPDATE users SET full_name = ?, email = ?, phone = ?, district_id = ?
        WHERE id = ?
    """, (full_name, email, phone, district_id, session["user_id"]))
    conn.commit()
    conn.close()

    session["full_name"] = full_name
    return jsonify({"message": "Profile updated"}), 200


@app.route("/api/profile/avatar", methods=["POST"])
@login_required
def api_upload_avatar():
    if "avatar" not in request.files:
        return jsonify({"error": "No file"}), 400
    f = request.files["avatar"]
    if f.filename == "":
        return jsonify({"error": "File ka naam khali hai"}), 400

    rel = save_upload(f, AVATAR_DIR, ALLOWED_IMAGES)
    if not rel:
        return jsonify({"error": "Sirf jpg/png/webp allowed"}), 400

    conn = get_conn()
    conn.execute("UPDATE users SET profile_pic = ? WHERE id = ?", (rel, session["user_id"]))
    conn.commit()
    conn.close()

    return jsonify({"path": rel, "message": "Profile picture update ho gayi"}), 200


@app.route("/api/change-password", methods=["POST"])
@login_required
def api_change_password():
    data = request.get_json() or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not current_password or not new_password:
        return jsonify({"error": "Current aur new password dono zaroori hain"}), 400
    if len(new_password) < 4:
        return jsonify({"error": "Naya password kam se kam 4 characters ka ho"}), 400
    if current_password == new_password:
        return jsonify({"error": "Naya password purane se mukhtalif ho"}), 400

    conn = get_conn()
    user = conn.execute("SELECT password_hash FROM users WHERE id = ?",
                        (session["user_id"],)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404

    if not check_password_hash(user["password_hash"], current_password):
        conn.close()
        return jsonify({"error": "Current password ghalat hai"}), 401

    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                 (generate_password_hash(new_password), session["user_id"]))
    conn.commit()
    conn.close()

    log_activity(session["user_id"], "changed_password")
    return jsonify({"message": "Password changed successfully"}), 200


@app.route("/api/profile")
@login_required
def api_get_profile():
    conn = get_conn()
    user = conn.execute("""
        SELECT u.id, u.full_name, u.username, u.email, u.phone,
               u.district_id, u.role, u.profile_pic, d.name AS district_name
        FROM users u LEFT JOIN districts d ON u.district_id = d.id
        WHERE u.id = ?
    """, (session["user_id"],)).fetchone()
    conn.close()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(dict(user))


# =====================================================================
# META APIs
# =====================================================================
@app.route("/robots.txt")
def robots_txt():
    return """User-agent: *
Allow: /
Sitemap: https://muhammadyasirlone.pythonanywhere.com/sitemap.xml
""", 200, {"Content-Type": "text/plain"}


@app.route("/sitemap.xml")
def sitemap_xml():
    base = "https://muhammadyasirlone.pythonanywhere.com"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url><loc>{base}/</loc><priority>1.0</priority></url>
    <url><loc>{base}/about</loc><priority>0.8</priority></url>
    <url><loc>{base}/login</loc><priority>0.5</priority></url>
    <url><loc>{base}/register</loc><priority>0.5</priority></url>
</urlset>"""
    return xml, 200, {"Content-Type": "application/xml"}
@app.route("/api/districts")
def api_districts():
    conn = get_conn()
    rows = conn.execute("SELECT id, name, slug FROM districts ORDER BY name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/categories")
def api_categories():
    conn = get_conn()
    rows = conn.execute("SELECT id, name, slug, color FROM categories ORDER BY name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/about")
def api_about():
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM site_settings").fetchall()
    conn.close()
    return jsonify({r["key"]: r["value"] for r in rows})


@app.route("/api/announcements")
def api_public_announcements():
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows = conn.execute("""
        SELECT id, title, message, type, dismissible, priority, start_at, end_at
        FROM announcements
        WHERE is_active = 1
          AND (start_at IS NULL OR start_at <= ?)
          AND (end_at IS NULL OR end_at >= ?)
        ORDER BY priority DESC, id DESC
    """, (now, now)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])
# =====================================================================
# SMART CHATBOT API
# =====================================================================
import urllib.request
import urllib.parse
import re as _re

# Greeting words
_GREETINGS = [
    "hello", "hi", "hey", "salam", "salaam", "assalam", "assalamualaikum",
    "السلام", "ہیلو", "سلام", "good morning", "good evening", "good afternoon",
    "gud morning", "gud evening", "gud afternoon", "namaste", "adaab"
]

# About-app patterns
_ABOUT_APP = [
    "this application", "this app", "about this", "about gb news",
    "gb news ke baare", "application ke baare", "app ke baare",
    "who are you", "what are you", "tum kaun", "aap kaun",
    "what is gb news", "gb news kya hai", "tell me about yourself",
    "what can you do", "tum kya kar sakte", "app kya hai", "application kya hai",
    "tumhara naam", "your name", "aap kaun ho", "what is this app"
]

# Stop words
_STOP_WORDS = {
    "what", "is", "the", "a", "an", "of", "in", "on", "at", "to", "for",
    "and", "or", "but", "with", "about", "from", "by", "how", "when",
    "where", "who", "why", "which", "this", "that", "these", "those",
    "tell", "me", "my", "your", "you", "i", "am", "are", "was", "were",
    "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "will", "would", "can", "could", "should", "may", "might", "must",
    "application", "app", "system", "please", "give", "show", "find",
    "get", "know", "want", "need", "like", "some", "any", "all", "more",
    "latest", "new", "recent", "today", "now", "here", "there", "then",
    "very", "just", "also", "so", "if", "because", "while",
    "anyone", "someone", "something", "anything", "everything", "nothing",
    "kya", "hai", "hain", "ka", "ki", "ke", "ko", "se", "me", "mein",
    "par", "ne", "ye", "yeh", "wo", "woh", "kab", "kahan", "kaun",
    "kaise", "kyun", "kitna", "kitne", "mujhe", "mujhy", "batao",
    "bata", "dedo", "do", "aur", "ya", "jo", "is", "us",
    "baare", "baray", "bare", "kuch", "kuchh", "koi", "kabhi",
    "acha", "achha", "theek", "thik", "sahi", "galat", "phir", "bhi",
    "ہوں", "تھا", "تھی", "تھے", "ابھی", "اب", "کیا", "کچھ", "کہ", "اور"
}


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json() or {}
    question = (data.get("question") or "").strip()
    lang = (data.get("lang") or "en").strip()

    if not question or len(question) < 2:
        return jsonify({"error": "Sawal zaroori hai"}), 400

    q_lower = question.lower().strip()
    words_in_q = q_lower.replace("?", "").replace("!", "").replace(",", "").replace(".", "").split()

    # ---- 1. ABOUT-APP CHECK (PEHLE) ----
    if any(p in q_lower for p in _ABOUT_APP):
        if lang == "ur":
            msg = "📱 <strong>GB News</strong> ایک کمیونٹی ڈریون نیوز پلیٹ فارم ہے جہاں گلگت بلتستان کی مقامی خبریں شائع ہوتی ہیں۔ ہر خبر کو اس ضلع کا تصدیق شدہ ایڈمن منظور کرتا ہے۔"
        else:
            msg = "📱 <strong>GB News</strong> ek community-driven news platform hai jahan Gilgit-Baltistan ki local khabrein publish hoti hain. Har news ko us district ka verified admin approve karta hai. Aap yahan news padh sakte hain, upload kar sakte hain, comment aur reaction de sakte hain."
        return jsonify({"answer": msg, "source": "about_app", "news_used": [], "keywords": []}), 200

    # ---- 2. GREETING CHECK (sirf chota question) ----
    if len(words_in_q) <= 4 and any(w in _GREETINGS for w in words_in_q):
        if lang == "ur":
            msg = "👋 السلام علیکم! میں GB News Assistant ہوں۔ آپ کسی بھی ضلع، کیٹیگری یا خبر کے بارے میں سوال پوچھ سکتے ہیں۔"
        else:
            msg = "👋 Assalam-o-Alaikum! Main GB News Assistant hoon. Aap kisi bhi district, category ya news ke baare mein sawal pooch sakte hain."
        return jsonify({"answer": msg, "source": "greeting", "news_used": [], "keywords": []}), 200

    # ---- 3. KEYWORDS ----
    keywords = extract_keywords(question)

    # ---- 4. NEWS SEARCH ----
    news_results = search_news_for_chat(keywords, question) if keywords else []

    if news_results:
        answer = build_news_answer(news_results, question, lang)
        return jsonify({
            "answer": answer,
            "source": "news",
            "news_used": [{"id": n["id"], "title": n["title_en"] or n["title_ur"]} for n in news_results[:3]],
            "keywords": keywords
        }), 200

    # ---- 5. WIKIPEDIA FALLBACK ----
    if keywords:
        wiki_answer = search_wikipedia(" ".join(keywords[:4]), lang)
        if wiki_answer:
            return jsonify({
                "answer": wiki_answer,
                "source": "wikipedia",
                "news_used": [],
                "keywords": keywords
            }), 200

    # ---- 6. POLITE REFUSAL ----
    if lang == "ur":
        msg = "Maaf kijiye, mujhe is baare mein koi maloomat nahi mili. Aap kisi district (Gilgit, Hunza, Skardu) ya category (sports, health, education) ke baare mein poochein."
    else:
        msg = "Sorry, mujhe is baare mein koi maloomat nahi mili. Aap kisi district (Gilgit, Hunza, Skardu) ya category (sports, health, education) ke baare mein poochein."

    return jsonify({"answer": msg, "source": "none", "news_used": [], "keywords": keywords}), 200


def extract_keywords(text):
    text_lower = text.lower()
    words = _re.findall(r"[a-zA-Z]+", text_lower)
    urdu_words = _re.findall(r"[\u0600-\u06FF]+", text_lower)
    all_words = words + urdu_words

    keywords = [w for w in all_words if w not in _STOP_WORDS and len(w) > 2]

    seen = set()
    result = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            result.append(k)
    return result[:8]


def search_news_for_chat(keywords, full_question):
    if not keywords:
        return []

    conn = get_conn()
    all_news = conn.execute("""
        SELECT n.*, c.name AS category_name, d.name AS district_name, u.full_name AS author_name
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE n.status = 'approved'
        ORDER BY n.created_at DESC
        LIMIT 500
    """).fetchall()
    conn.close()

    if not all_news:
        return []

    scored = []
    q_lower = full_question.lower()

    for n in all_news:
        score = 0
        title = (n["title_en"] or "").lower()
        title_ur = (n["title_ur"] or "").lower()
        content = (n["content_en"] or "").lower()
        content_ur = (n["content_ur"] or "").lower()
        category = (n["category_name"] or "").lower()
        district = (n["district_name"] or "").lower()

        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in title or kw_lower in title_ur:
                score += 10
            if kw_lower in category or kw_lower in district:
                score += 6
            if kw_lower in content or kw_lower in content_ur:
                score += 3

        if q_lower in title or q_lower in content:
            score += 20

        if score > 0:
            scored.append({"news": n, "score": score})

    # Minimum score 6 (category/district match accept)
    scored = [s for s in scored if s["score"] >= 6]

    scored.sort(key=lambda x: x["score"], reverse=True)
    return [s["news"] for s in scored[:3]]


def build_news_answer(news_list, question, lang):
    n = news_list[0]

    if lang == "ur":
        title = n["title_ur"] or n["title_en"]
        content = n["content_ur"] or n["content_en"]
        intro = f"📰 <strong>{title}</strong><br><br>"
        body = content[:400] + ("..." if len(content) > 400 else "")
        meta = f"<br><br>📍 <em>{n['district_name']} • {n['category_name']} • {n['author_name']}</em>"
        link = f"<br><a href='/news/{n['id']}' style='color:#0f766e;font-weight:600;text-decoration:underline;'>📖 Full news padhein →</a>"
        extra = ""
        if len(news_list) > 1:
            extra = "<br><br><strong>Mazeed related news:</strong><br>"
            for x in news_list[1:3]:
                extra += f"• <a href='/news/{x['id']}' style='color:#0f766e;text-decoration:underline;'>{x['title_ur'] or x['title_en']}</a><br>"
        return intro + body + meta + link + extra
    else:
        title = n["title_en"]
        content = n["content_en"]
        intro = f"📰 <strong>{title}</strong><br><br>"
        body = content[:400] + ("..." if len(content) > 400 else "")
        meta = f"<br><br>📍 <em>{n['district_name']} • {n['category_name']} • {n['author_name']}</em>"
        link = f"<br><a href='/news/{n['id']}' style='color:#0f766e;font-weight:600;text-decoration:underline;'>📖 Read full news →</a>"
        extra = ""
        if len(news_list) > 1:
            extra = "<br><br><strong>More related news:</strong><br>"
            for x in news_list[1:3]:
                extra += f"• <a href='/news/{x['id']}' style='color:#0f766e;text-decoration:underline;'>{x['title_en']}</a><br>"
        return intro + body + meta + link + extra


def search_wikipedia(question, lang="en"):
    try:
        wiki_lang = "ur" if lang == "ur" else "en"
        query = urllib.parse.quote(question[:100])
        url = f"https://{wiki_lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch={query}&format=json&srlimit=1"

        req = urllib.request.Request(url, headers={"User-Agent": "GBNewsBot/1.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        results = data.get("query", {}).get("search", [])
        if not results:
            return None

        title = results[0]["title"]
        snippet = results[0]["snippet"]
        snippet = _re.sub(r"<[^>]+>", "", snippet)
        snippet = snippet.replace("&quot;", '"').replace("&amp;", "&").replace("&#039;", "'")

        return f"🌐 <strong>{title}</strong><br><br>{snippet}...<br><br><em>Source: Wikipedia</em>"
    except Exception as e:
        print("Wikipedia error:", e)
        return None

# =====================================================================
# NEWS APIs
# =====================================================================
def _news_row_to_dict(row, lang="en", full=False):
    d = dict(row)
    if lang == "ur":
        d["title"] = d.get("title_ur") or d.get("title_en")
        d["content"] = d.get("content_ur") or d.get("content_en")
        d["translated"] = bool(d.get("title_ur") and d.get("content_ur"))
    else:
        d["title"] = d.get("title_en")
        d["content"] = d.get("content_en")
        d["translated"] = True
    try:
        d["media"] = json.loads(d.get("media_json") or "[]")
    except Exception:
        d["media"] = []
    if not full:
        d.pop("content_en", None)
        d.pop("content_ur", None)
        d.pop("media_json", None)
    else:
        d.pop("media_json", None)
    return d


@app.route("/api/news")
def api_news_list():
    lang = request.args.get("lang", "en")
    category = request.args.get("category", "").strip()
    district = request.args.get("district", "").strip()
    search = request.args.get("search", "").strip()
    page = max(1, int(request.args.get("page", 1)))
    per_page = 12
    offset = (page - 1) * per_page

    where = ["n.status = 'approved'"]
    params = []
    if category:
        where.append("(c.slug = ? OR c.name = ?)")
        params += [category, category]
    if district:
        where.append("(d.slug = ? OR d.name = ?)")
        params += [district, district]
    if search:
        where.append("(n.title_en LIKE ? OR n.content_en LIKE ? OR n.title_ur LIKE ? OR n.content_ur LIKE ?)")
        like = f"%{search}%"
        params += [like, like, like, like]

    where_sql = " AND ".join(where)

    conn = get_conn()
    total = conn.execute(f"""
        SELECT COUNT(*) FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        WHERE {where_sql}
    """, params).fetchone()[0]

    rows = conn.execute(f"""
        SELECT n.*, c.name AS category_name, c.color AS category_color,
               d.name AS district_name, u.full_name AS author_name, u.username AS author_username
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE {where_sql}
        ORDER BY n.created_at DESC
        LIMIT ? OFFSET ?
    """, params + [per_page, offset]).fetchall()
    conn.close()

    items = [_news_row_to_dict(r, lang=lang, full=False) for r in rows]

    return jsonify({
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page
    })


@app.route("/api/news/<int:news_id>")
def api_news_detail(news_id):
    lang = request.args.get("lang", "en")
    conn = get_conn()
    row = conn.execute("""
        SELECT n.*, c.name AS category_name, c.color AS category_color,
               d.name AS district_name, u.full_name AS author_name, u.username AS author_username,
               u.profile_pic AS author_profile_pic
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE n.id = ? AND n.status = 'approved'
    """, (news_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "News not found"}), 404

    reactions_breakdown = conn.execute("""
        SELECT reaction, COUNT(*) AS cnt FROM news_reactions WHERE news_id = ? GROUP BY reaction
    """, (news_id,)).fetchall()
    conn.close()

    d = _news_row_to_dict(row, lang=lang, full=True)
    d["reactions_breakdown"] = {r["reaction"]: r["cnt"] for r in reactions_breakdown}
    d["reaction_total"] = sum(d["reactions_breakdown"].values())
    if "user_id" in session:
        conn = get_conn()
        r = conn.execute("SELECT reaction FROM news_reactions WHERE news_id=? AND user_id=?",
                         (news_id, session["user_id"])).fetchone()
        b = conn.execute("SELECT 1 FROM bookmarks WHERE news_id=? AND user_id=?",
                         (news_id, session["user_id"])).fetchone()
        conn.close()
        d["my_reaction"] = r["reaction"] if r else None
        d["bookmarked"] = bool(b)
    else:
        d["my_reaction"] = None
        d["bookmarked"] = False
    return jsonify(d)


@app.route("/api/news/<int:news_id>/view", methods=["POST"])
def api_news_view(news_id):
    conn = get_conn()
    conn.execute("UPDATE news SET views = views + 1 WHERE id = ? AND status='approved'", (news_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True}), 200


@app.route("/api/news", methods=["POST"])
@role_required("user", "admin", "super_admin")
def api_news_create():
    title_en = (request.form.get("title_en") or "").strip()
    title_ur = (request.form.get("title_ur") or "").strip() or None
    content_en = (request.form.get("content_en") or "").strip()
    content_ur = (request.form.get("content_ur") or "").strip() or None
    category_id = request.form.get("category_id")
    district_id = request.form.get("district_id")
    save_as_pending = request.form.get("save_as_pending") == "1"

    if not title_en or not content_en or not category_id or not district_id:
        return jsonify({"error": "Title, content, category aur district zaroori hain"}), 400

    media = []
    files = request.files.getlist("images") + request.files.getlist("videos")
    for f in files:
        if not f or f.filename == "":
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext in ALLOWED_IMAGES:
            rel = save_upload(f, IMAGE_DIR, ALLOWED_IMAGES)
            if rel: media.append({"type": "image", "path": rel, "thumb": None})
        elif ext in ALLOWED_VIDEOS:
            rel = save_upload(f, VIDEO_DIR, ALLOWED_VIDEOS)
            if rel: media.append({"type": "video", "path": rel, "thumb": None})

    role = session["role"]
    status = "approved" if role in ("admin", "super_admin") and not save_as_pending else "pending"
    approved_by = session["user_id"] if status == "approved" else None
    approved_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "approved" else None

    conn = get_conn()
    cur = conn.execute("""
        INSERT INTO news (title_en, title_ur, content_en, content_ur, media_json,
                          category_id, district_id, author_id, status,
                          approved_by, approved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (title_en, title_ur, content_en, content_ur, json.dumps(media),
          int(category_id), int(district_id), session["user_id"], status,
          approved_by, approved_at))
    conn.commit()
    nid = cur.lastrowid
    conn.close()

    log_activity(session["user_id"], "created_news", "news", nid, f"status={status}")
    return jsonify({"id": nid, "status": status, "message": "News submitted"}), 201


@app.route("/api/my-news")
@role_required("user")
def api_my_news():
    conn = get_conn()
    rows = conn.execute("""
        SELECT n.*, c.name AS category_name, d.name AS district_name
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        WHERE n.author_id = ?
        ORDER BY n.id DESC
    """, (session["user_id"],)).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["media"] = json.loads(d.get("media_json") or "[]")
        except Exception:
            d["media"] = []
        d.pop("media_json", None)
        result.append(d)
    return jsonify(result)


@app.route("/api/news/<int:news_id>", methods=["PUT"])
@role_required("user")
def api_user_edit_news(news_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM news WHERE id = ? AND author_id = ?",
                       (news_id, session["user_id"])).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "News not found ya aapki nahi hai"}), 404
    if row["status"] not in ("pending", "rejected", "draft"):
        conn.close()
        return jsonify({"error": "Sirf pending/rejected news edit ho sakti hai"}), 400

    title_en = (request.form.get("title_en") or row["title_en"]).strip()
    title_ur = (request.form.get("title_ur") or "").strip() or row["title_ur"]
    content_en = (request.form.get("content_en") or row["content_en"]).strip()
    content_ur = (request.form.get("content_ur") or "").strip() or row["content_ur"]
    category_id = request.form.get("category_id") or row["category_id"]
    district_id = request.form.get("district_id") or row["district_id"]

    try:
        media = json.loads(row["media_json"] or "[]")
    except Exception:
        media = []

    remove_paths = request.form.getlist("remove_media")
    if remove_paths:
        media = [m for m in media if m.get("path") not in remove_paths]

    files = request.files.getlist("images") + request.files.getlist("videos")
    for f in files:
        if not f or f.filename == "":
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext in ALLOWED_IMAGES:
            rel = save_upload(f, IMAGE_DIR, ALLOWED_IMAGES)
            if rel: media.append({"type": "image", "path": rel, "thumb": None})
        elif ext in ALLOWED_VIDEOS:
            rel = save_upload(f, VIDEO_DIR, ALLOWED_VIDEOS)
            if rel: media.append({"type": "video", "path": rel, "thumb": None})

    conn.execute("""
        UPDATE news SET title_en=?, title_ur=?, content_en=?, content_ur=?,
                        media_json=?, category_id=?, district_id=?,
                        status='pending', rejection_reason=NULL,
                        updated_at=CURRENT_TIMESTAMP
        WHERE id = ?
    """, (title_en, title_ur, content_en, content_ur, json.dumps(media),
          int(category_id), int(district_id), news_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "edited_news", "news", news_id)
    return jsonify({"message": "News updated, re-submitted for approval"}), 200


@app.route("/api/news/<int:news_id>", methods=["DELETE"])
@role_required("user")
def api_user_delete_news(news_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM news WHERE id = ? AND author_id = ?",
                       (news_id, session["user_id"])).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if row["status"] not in ("pending", "rejected", "draft"):
        conn.close()
        return jsonify({"error": "Sirf pending/rejected delete ho sakti hai"}), 400
    conn.execute("DELETE FROM news WHERE id = ?", (news_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"}), 200


# =====================================================================
# ADMIN APPLICATION APIs
# =====================================================================
@app.route("/api/admin-application", methods=["POST"])
@role_required("user")
def api_apply_admin():
    data = request.get_json() or {}
    district_id = data.get("district_id")
    category_id = data.get("category_id") or None
    reason = (data.get("reason") or "").strip()
    experience = (data.get("experience") or "").strip() or None

    if not district_id or not reason:
        return jsonify({"error": "District aur reason zaroori hain"}), 400

    conn = get_conn()
    existing = conn.execute("""
        SELECT id FROM admin_applications WHERE user_id = ? AND status = 'pending'
    """, (session["user_id"],)).fetchone()
    if existing:
        conn.close()
        return jsonify({"error": "Aapki ek application pehle se pending hai"}), 400

    cur = conn.execute("""
        INSERT INTO admin_applications (user_id, district_id, category_id, reason, experience)
        VALUES (?, ?, ?, ?, ?)
    """, (session["user_id"], int(district_id),
          int(category_id) if category_id else None, reason, experience))
    conn.commit()
    aid = cur.lastrowid
    conn.close()
    return jsonify({"id": aid, "message": "Application submitted"}), 201


@app.route("/api/admin-application")
@role_required("user")
def api_my_application():
    conn = get_conn()
    rows = conn.execute("""
        SELECT a.*, d.name AS district_name, c.name AS category_name
        FROM admin_applications a
        JOIN districts d ON a.district_id = d.id
        LEFT JOIN categories c ON a.category_id = c.id
        WHERE a.user_id = ? ORDER BY a.id DESC
    """, (session["user_id"],)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# =====================================================================
# SOCIAL APIs
# =====================================================================
@app.route("/api/news/<int:news_id>/reaction", methods=["POST"])
@login_required
def api_news_reaction(news_id):
    data = request.get_json() or {}
    reaction = (data.get("reaction") or "").strip().lower()
    if reaction not in REACTION_TYPES:
        return jsonify({"error": "Invalid reaction"}), 400

    conn = get_conn()
    news = conn.execute("SELECT id, author_id FROM news WHERE id=? AND status='approved'", (news_id,)).fetchone()
    if not news:
        conn.close()
        return jsonify({"error": "News not found"}), 404

    existing = conn.execute("SELECT id, reaction FROM news_reactions WHERE news_id=? AND user_id=?",
                            (news_id, session["user_id"])).fetchone()

    if existing and existing["reaction"] == reaction:
        conn.execute("DELETE FROM news_reactions WHERE id=?", (existing["id"],))
        action = "removed"
    elif existing:
        conn.execute("UPDATE news_reactions SET reaction=? WHERE id=?", (reaction, existing["id"]))
        action = "updated"
    else:
        conn.execute("INSERT INTO news_reactions (news_id, user_id, reaction) VALUES (?, ?, ?)",
                     (news_id, session["user_id"], reaction))
        action = "added"
        if news["author_id"] != session["user_id"]:
            conn.execute("""
                INSERT INTO notifications (user_id, type, target_type, target_id, actor_id, message)
                VALUES (?, 'like', 'news', ?, ?, ?)
            """, (news["author_id"], news_id, session["user_id"],
                  f"{session['full_name']} ne aapki news par {reaction} reaction diya"))

    total = conn.execute("SELECT COUNT(*) FROM news_reactions WHERE news_id=?", (news_id,)).fetchone()[0]
    conn.execute("UPDATE news SET like_count=? WHERE id=?", (total, news_id))
    conn.commit()
    conn.close()
    return jsonify({"action": action, "reaction": reaction if action != "removed" else None, "total": total}), 200


@app.route("/api/news/<int:news_id>/reactions")
def api_news_reactions(news_id):
    conn = get_conn()
    rows = conn.execute("""
        SELECT reaction, COUNT(*) AS cnt FROM news_reactions WHERE news_id=? GROUP BY reaction
    """, (news_id,)).fetchall()
    my = None
    if "user_id" in session:
        r = conn.execute("SELECT reaction FROM news_reactions WHERE news_id=? AND user_id=?",
                         (news_id, session["user_id"])).fetchone()
        my = r["reaction"] if r else None
    conn.close()
    breakdown = {r["reaction"]: r["cnt"] for r in rows}
    return jsonify({"breakdown": breakdown, "total": sum(breakdown.values()), "my_reaction": my})


@app.route("/api/news/<int:news_id>/comments", methods=["GET"])
def api_get_comments(news_id):
    conn = get_conn()
    rows = conn.execute("""
        SELECT c.*, u.full_name AS author_name, u.username AS author_username,
               u.profile_pic AS author_profile_pic
        FROM comments c JOIN users u ON c.user_id = u.id
        WHERE c.news_id = ? AND c.is_hidden = 0
        ORDER BY c.created_at ASC
    """, (news_id,)).fetchall()
    conn.close()

    all_comments = [dict(r) for r in rows]
    by_parent = {}
    roots = []
    for c in all_comments:
        pid = c.get("parent_id")
        if pid:
            by_parent.setdefault(pid, []).append(c)
        else:
            roots.append(c)

    def attach(comment):
        children = by_parent.get(comment["id"], [])
        for ch in children:
            attach(ch)
        comment["replies"] = children
        return comment

    for r in roots:
        attach(r)
    return jsonify(roots)


@app.route("/api/news/<int:news_id>/comments", methods=["POST"])
@login_required
def api_add_comment(news_id):
    data = request.get_json() or {}
    content = (data.get("content") or "").strip()
    parent_id = data.get("parent_id") or None

    if not content or len(content) < 2:
        return jsonify({"error": "Comment zaroori hai"}), 400

    conn = get_conn()
    news = conn.execute("SELECT id, author_id FROM news WHERE id=? AND status='approved'", (news_id,)).fetchone()
    if not news:
        conn.close()
        return jsonify({"error": "News not found"}), 404

    parent_author = None
    if parent_id:
        p = conn.execute("SELECT id, user_id FROM comments WHERE id=? AND news_id=?",
                         (parent_id, news_id)).fetchone()
        if not p:
            conn.close()
            return jsonify({"error": "Parent comment not found"}), 404
        parent_author = p["user_id"]

    cur = conn.execute("""
        INSERT INTO comments (news_id, user_id, parent_id, content)
        VALUES (?, ?, ?, ?)
    """, (news_id, session["user_id"], parent_id, content))
    conn.commit()
    cid = cur.lastrowid

    if news["author_id"] != session["user_id"]:
        conn.execute("""
            INSERT INTO notifications (user_id, type, target_type, target_id, actor_id, message)
            VALUES (?, 'comment', 'news', ?, ?, ?)
        """, (news["author_id"], news_id, session["user_id"],
              f"{session['full_name']} ne aapki news par comment kiya"))
    if parent_author and parent_author != session["user_id"]:
        conn.execute("""
            INSERT INTO notifications (user_id, type, target_type, target_id, actor_id, message)
            VALUES (?, 'reply', 'comment', ?, ?, ?)
        """, (parent_author, cid, session["user_id"],
              f"{session['full_name']} ne aapke comment ka reply diya"))

    total = conn.execute("SELECT COUNT(*) FROM comments WHERE news_id=? AND is_hidden=0", (news_id,)).fetchone()[0]
    conn.execute("UPDATE news SET comment_count=? WHERE id=?", (total, news_id))
    conn.commit()
    conn.close()
    return jsonify({"id": cid, "message": "Comment added"}), 201


@app.route("/api/comments/<int:comment_id>", methods=["PUT"])
@login_required
def api_edit_comment(comment_id):
    data = request.get_json() or {}
    content = (data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "Content zaroori hai"}), 400

    conn = get_conn()
    c = conn.execute("SELECT * FROM comments WHERE id=?", (comment_id,)).fetchone()
    if not c:
        conn.close()
        return jsonify({"error": "Comment not found"}), 404
    if c["user_id"] != session["user_id"]:
        conn.close()
        return jsonify({"error": "Sirf apna comment edit kar sakte ho"}), 403
    conn.execute("UPDATE comments SET content=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (content, comment_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Updated"}), 200


@app.route("/api/comments/<int:comment_id>", methods=["DELETE"])
@login_required
def api_delete_comment(comment_id):
    conn = get_conn()
    c = conn.execute("SELECT * FROM comments WHERE id=?", (comment_id,)).fetchone()
    if not c:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if c["user_id"] != session["user_id"] and session["role"] not in ("admin", "super_admin"):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    conn.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    total = conn.execute("SELECT COUNT(*) FROM comments WHERE news_id=? AND is_hidden=0",
                         (c["news_id"],)).fetchone()[0]
    conn.execute("UPDATE news SET comment_count=? WHERE id=?", (total, c["news_id"]))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"}), 200


@app.route("/api/comments/<int:comment_id>/hide", methods=["POST"])
@role_required("admin", "super_admin")
def api_hide_comment(comment_id):
    conn = get_conn()
    c = conn.execute("SELECT * FROM comments WHERE id=?", (comment_id,)).fetchone()
    if not c:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    conn.execute("UPDATE comments SET is_hidden=1, hidden_by=? WHERE id=?",
                 (session["user_id"], comment_id))
    total = conn.execute("SELECT COUNT(*) FROM comments WHERE news_id=? AND is_hidden=0",
                         (c["news_id"],)).fetchone()[0]
    conn.execute("UPDATE news SET comment_count=? WHERE id=?", (total, c["news_id"]))
    conn.commit()
    conn.close()
    return jsonify({"message": "Comment hidden"}), 200


@app.route("/api/news/<int:news_id>/bookmark", methods=["POST"])
@login_required
def api_toggle_bookmark(news_id):
    conn = get_conn()
    existing = conn.execute("SELECT id FROM bookmarks WHERE news_id=? AND user_id=?",
                            (news_id, session["user_id"])).fetchone()
    if existing:
        conn.execute("DELETE FROM bookmarks WHERE id=?", (existing["id"],))
        state = False
    else:
        conn.execute("INSERT INTO bookmarks (news_id, user_id) VALUES (?, ?)",
                     (news_id, session["user_id"]))
        state = True
    conn.commit()
    conn.close()
    return jsonify({"bookmarked": state}), 200


@app.route("/api/bookmarks")
@login_required
def api_my_bookmarks():
    conn = get_conn()
    rows = conn.execute("""
        SELECT b.id AS bookmark_id, n.*, c.name AS category_name, d.name AS district_name
        FROM bookmarks b
        JOIN news n ON b.news_id = n.id
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        WHERE b.user_id = ? AND n.status='approved'
        ORDER BY b.created_at DESC
    """, (session["user_id"],)).fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        try: d["media"] = json.loads(d.get("media_json") or "[]")
        except Exception: d["media"] = []
        d.pop("media_json", None)
        out.append(d)
    return jsonify(out)


@app.route("/api/notifications")
@login_required
def api_notifications():
    conn = get_conn()
    rows = conn.execute("""
        SELECT n.*, u.full_name AS actor_name, u.username AS actor_username
        FROM notifications n LEFT JOIN users u ON n.actor_id = u.id
        WHERE n.user_id = ? ORDER BY n.id DESC LIMIT 50
    """, (session["user_id"],)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/notifications/unread-count")
@login_required
def api_notif_unread():
    conn = get_conn()
    cnt = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                       (session["user_id"],)).fetchone()[0]
    conn.close()
    return jsonify({"count": cnt})


@app.route("/api/notifications/read-all", methods=["POST"])
@login_required
def api_notif_read_all():
    conn = get_conn()
    conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))
    conn.commit()
    conn.close()
    return jsonify({"message": "All read"}), 200


# =====================================================================
# ADMIN APIs
# =====================================================================
def _get_admin_scope():
    conn = get_conn()
    rows = conn.execute("SELECT district_id, category_id FROM admin_assignments WHERE admin_id=?",
                        (session["user_id"],)).fetchall()
    conn.close()
    return [(r["district_id"], r["category_id"]) for r in rows]


@app.route("/api/admin/pending")
@role_required("admin", "super_admin")
def api_admin_pending():
    conn = get_conn()
    if session.get("role") == "super_admin":
        rows = conn.execute("""
            SELECT n.*, c.name AS category_name, c.color AS category_color,
                   d.name AS district_name, u.full_name AS author_name
            FROM news n
            JOIN categories c ON n.category_id = c.id
            JOIN districts d ON n.district_id = d.id
            JOIN users u ON n.author_id = u.id
            WHERE n.status = 'pending'
            ORDER BY n.id DESC
        """).fetchall()
        conn.close()
        out = []
        for r in rows:
            d = dict(r)
            try: d["media"] = json.loads(d.get("media_json") or "[]")
            except Exception: d["media"] = []
            d.pop("media_json", None)
            out.append(d)
        return jsonify(out)

    assignments = _get_admin_scope()
    all_rows = conn.execute("""
        SELECT n.*, c.name AS category_name, c.color AS category_color,
               d.name AS district_name, u.full_name AS author_name
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE n.status = 'pending'
        ORDER BY n.id DESC
    """).fetchall()
    conn.close()

    out = []
    for r in all_rows:
        allowed = False
        for (d_id, c_id) in assignments:
            if (d_id is None or d_id == r["district_id"]) and (c_id is None or c_id == r["category_id"]):
                allowed = True; break
        if allowed:
            d = dict(r)
            try: d["media"] = json.loads(d.get("media_json") or "[]")
            except Exception: d["media"] = []
            d.pop("media_json", None)
            out.append(d)
    return jsonify(out)


@app.route("/api/admin/approved")
@role_required("admin", "super_admin")
def api_admin_approved():
    conn = get_conn()
    if session.get("role") == "super_admin":
        rows = conn.execute("""
            SELECT n.*, c.name AS category_name, c.color AS category_color,
                   d.name AS district_name, u.full_name AS author_name
            FROM news n
            JOIN categories c ON n.category_id = c.id
            JOIN districts d ON n.district_id = d.id
            JOIN users u ON n.author_id = u.id
            WHERE n.status = 'approved'
            ORDER BY n.id DESC
        """).fetchall()
        conn.close()
        out = []
        for r in rows:
            d = dict(r)
            try: d["media"] = json.loads(d.get("media_json") or "[]")
            except Exception: d["media"] = []
            d.pop("media_json", None)
            out.append(d)
        return jsonify(out)

    assignments = _get_admin_scope()
    all_rows = conn.execute("""
        SELECT n.*, c.name AS category_name, c.color AS category_color,
               d.name AS district_name, u.full_name AS author_name
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE n.status = 'approved'
        ORDER BY n.id DESC
    """).fetchall()
    conn.close()

    out = []
    for r in all_rows:
        allowed = False
        for (d_id, c_id) in assignments:
            if (d_id is None or d_id == r["district_id"]) and (c_id is None or c_id == r["category_id"]):
                allowed = True; break
        if allowed:
            d = dict(r)
            try: d["media"] = json.loads(d.get("media_json") or "[]")
            except Exception: d["media"] = []
            d.pop("media_json", None)
            out.append(d)
    return jsonify(out)


@app.route("/api/admin/news/<int:news_id>/approve", methods=["POST"])
@role_required("admin", "super_admin")
def api_admin_approve(news_id):
    conn = get_conn()
    n = conn.execute("SELECT * FROM news WHERE id=?", (news_id,)).fetchone()
    if not n:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not admin_can_moderate(session["user_id"], n["district_id"], n["category_id"]):
        conn.close()
        return jsonify({"error": "Aapko is news ki permission nahi"}), 403
    conn.execute("""
        UPDATE news SET status='approved', approved_by=?, approved_at=CURRENT_TIMESTAMP,
                        rejection_reason=NULL
        WHERE id=?
    """, (session["user_id"], news_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "approved_news", "news", news_id)
    return jsonify({"message": "Approved"}), 200


@app.route("/api/admin/news/<int:news_id>/reject", methods=["POST"])
@role_required("admin", "super_admin")
def api_admin_reject(news_id):
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    if not reason:
        return jsonify({"error": "Rejection reason zaroori hai"}), 400

    conn = get_conn()
    n = conn.execute("SELECT * FROM news WHERE id=?", (news_id,)).fetchone()
    if not n:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not admin_can_moderate(session["user_id"], n["district_id"], n["category_id"]):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    conn.execute("UPDATE news SET status='rejected', rejection_reason=? WHERE id=?",
                 (reason, news_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "rejected_news", "news", news_id, reason)
    return jsonify({"message": "Rejected"}), 200


@app.route("/api/admin/news/<int:news_id>", methods=["DELETE"])
@role_required("admin", "super_admin")
def api_admin_delete_news(news_id):
    conn = get_conn()
    n = conn.execute("SELECT * FROM news WHERE id=?", (news_id,)).fetchone()
    if not n:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not admin_can_moderate(session["user_id"], n["district_id"], n["category_id"]):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403
    conn.execute("UPDATE news SET status='deleted' WHERE id=?", (news_id,))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "deleted_news", "news", news_id)
    return jsonify({"message": "Deleted"}), 200


@app.route("/api/admin/news/<int:news_id>", methods=["PUT"])
@role_required("admin", "super_admin")
def api_admin_edit_news(news_id):
    conn = get_conn()
    n = conn.execute("SELECT * FROM news WHERE id=?", (news_id,)).fetchone()
    if not n:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    if not admin_can_moderate(session["user_id"], n["district_id"], n["category_id"]):
        conn.close()
        return jsonify({"error": "Permission denied"}), 403

    title_en = (request.form.get("title_en") or n["title_en"]).strip()
    title_ur = (request.form.get("title_ur") or "").strip() or n["title_ur"]
    content_en = (request.form.get("content_en") or n["content_en"]).strip()
    content_ur = (request.form.get("content_ur") or "").strip() or n["content_ur"]

    try:
        media = json.loads(n["media_json"] or "[]")
    except Exception:
        media = []
    remove_paths = request.form.getlist("remove_media")
    if remove_paths:
        media = [m for m in media if m.get("path") not in remove_paths]

    files = request.files.getlist("images") + request.files.getlist("videos")
    for f in files:
        if not f or f.filename == "":
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext in ALLOWED_IMAGES:
            rel = save_upload(f, IMAGE_DIR, ALLOWED_IMAGES)
            if rel: media.append({"type": "image", "path": rel, "thumb": None})
        elif ext in ALLOWED_VIDEOS:
            rel = save_upload(f, VIDEO_DIR, ALLOWED_VIDEOS)
            if rel: media.append({"type": "video", "path": rel, "thumb": None})

    conn.execute("""
        UPDATE news SET title_en=?, title_ur=?, content_en=?, content_ur=?,
                        media_json=?, updated_at=CURRENT_TIMESTAMP
        WHERE id=?
    """, (title_en, title_ur, content_en, content_ur, json.dumps(media), news_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "admin_edited_news", "news", news_id)
    return jsonify({"message": "Updated"}), 200


@app.route("/api/admin/stats")
@role_required("admin", "super_admin")
def api_admin_stats():
    assignments = _get_admin_scope()
    conn = get_conn()
    pending_all = conn.execute("SELECT district_id, category_id FROM news WHERE status='pending'").fetchall()
    approved_all = conn.execute("SELECT district_id, category_id FROM news WHERE status='approved'").fetchall()
    rejected_all = conn.execute("SELECT district_id, category_id FROM news WHERE status='rejected'").fetchall()
    conn.close()

    def count_for(rows):
        c = 0
        for r in rows:
            for (d_id, c_id) in assignments:
                if (d_id is None or d_id == r["district_id"]) and (c_id is None or c_id == r["category_id"]):
                    c += 1; break
        return c

    return jsonify({
        "pending": count_for(pending_all),
        "approved": count_for(approved_all),
        "rejected": count_for(rejected_all)
    })


# =====================================================================
# SUPER ADMIN APIs
# =====================================================================
@app.route("/api/super/overview")
@role_required("super_admin")
def api_super_overview():
    conn = get_conn()
    users = conn.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    pending_news = conn.execute("SELECT COUNT(*) FROM news WHERE status='pending'").fetchone()[0]
    approved_news = conn.execute("SELECT COUNT(*) FROM news WHERE status='approved'").fetchone()[0]
    pending_apps = conn.execute("SELECT COUNT(*) FROM admin_applications WHERE status='pending'").fetchone()[0]
    total_news = conn.execute("SELECT COUNT(*) FROM news WHERE status != 'deleted'").fetchone()[0]

    district_stats = conn.execute("""
        SELECT d.name, COUNT(n.id) AS cnt FROM districts d
        LEFT JOIN news n ON n.district_id = d.id AND n.status='approved'
        GROUP BY d.id ORDER BY cnt DESC
    """).fetchall()
    category_stats = conn.execute("""
        SELECT c.name, COUNT(n.id) AS cnt FROM categories c
        LEFT JOIN news n ON n.category_id = c.id AND n.status='approved'
        GROUP BY c.id ORDER BY cnt DESC
    """).fetchall()
    conn.close()

    return jsonify({
        "users": users, "admins": admins,
        "pending_news": pending_news, "approved_news": approved_news,
        "pending_applications": pending_apps, "total_news": total_news,
        "district_stats": [dict(r) for r in district_stats],
        "category_stats": [dict(r) for r in category_stats]
    })


@app.route("/api/super/user-stats")
@role_required("super_admin")
def api_super_user_stats():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    by_role = conn.execute("""
        SELECT role, COUNT(*) AS cnt FROM users GROUP BY role
    """).fetchall()
    district_stats = conn.execute("""
        SELECT COALESCE(d.name, 'Unknown') AS district, COUNT(u.id) AS cnt
        FROM users u LEFT JOIN districts d ON u.district_id = d.id
        GROUP BY d.id ORDER BY cnt DESC
    """).fetchall()
    conn.close()
    return jsonify({
        "total": total,
        "by_role": {r["role"]: r["cnt"] for r in by_role},
        "by_district": [dict(r) for r in district_stats]
    })


@app.route("/api/super/admins")
@role_required("super_admin")
def api_super_admins():
    conn = get_conn()
    admins = conn.execute("""
        SELECT u.id, u.full_name, u.username, u.email, u.district_id, u.created_at,
               d.name AS district_name
        FROM users u LEFT JOIN districts d ON u.district_id = d.id
        WHERE u.role = 'admin' ORDER BY u.id DESC
    """).fetchall()
    assignments = conn.execute("""
        SELECT aa.*, d.name AS district_name, c.name AS category_name
        FROM admin_assignments aa
        LEFT JOIN districts d ON aa.district_id = d.id
        LEFT JOIN categories c ON aa.category_id = c.id
    """).fetchall()
    conn.close()

    result = []
    for a in admins:
        d = dict(a)
        d["assignments"] = [dict(x) for x in assignments if x["admin_id"] == a["id"]]
        result.append(d)
    return jsonify(result)


@app.route("/api/super/users-list")
@role_required("super_admin")
def api_super_users_list():
    conn = get_conn()
    rows = conn.execute("SELECT id, full_name, username FROM users WHERE role='user' ORDER BY full_name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/super/promote", methods=["POST"])
@role_required("super_admin")
def api_super_promote():
    data = request.get_json() or {}
    user_id = data.get("user_id")
    assignments = data.get("assignments", [])

    if not user_id:
        return jsonify({"error": "user_id zaroori hai"}), 400

    conn = get_conn()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return jsonify({"error": "User not found"}), 404

    conn.execute("UPDATE users SET role='admin' WHERE id=?", (user_id,))
    for a in assignments:
        conn.execute("""
            INSERT INTO admin_assignments (admin_id, district_id, category_id, assigned_by)
            VALUES (?, ?, ?, ?)
        """, (user_id, a.get("district_id"), a.get("category_id"), session["user_id"]))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "promoted_admin", "user", user_id)
    return jsonify({"message": "User promoted to admin"}), 200


@app.route("/api/super/demote/<int:user_id>", methods=["POST"])
@role_required("super_admin")
def api_super_demote(user_id):
    conn = get_conn()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user or user["role"] != "admin":
        conn.close()
        return jsonify({"error": "Not an admin"}), 404
    conn.execute("UPDATE users SET role='user' WHERE id=?", (user_id,))
    conn.execute("DELETE FROM admin_assignments WHERE admin_id=?", (user_id,))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "demoted_admin", "user", user_id)
    return jsonify({"message": "Admin demoted to user"}), 200


@app.route("/api/super/applications")
@role_required("super_admin")
def api_super_applications():
    conn = get_conn()
    rows = conn.execute("""
        SELECT a.*, u.full_name AS user_name, u.username AS user_username,
               d.name AS district_name, c.name AS category_name
        FROM admin_applications a
        JOIN users u ON a.user_id = u.id
        JOIN districts d ON a.district_id = d.id
        LEFT JOIN categories c ON a.category_id = c.id
        ORDER BY a.id DESC
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/super/applications/<int:app_id>/approve", methods=["POST"])
@role_required("super_admin")
def api_super_app_approve(app_id):
    conn = get_conn()
    a = conn.execute("SELECT * FROM admin_applications WHERE id=?", (app_id,)).fetchone()
    if not a:
        conn.close()
        return jsonify({"error": "Application not found"}), 404
    conn.execute("UPDATE users SET role='admin' WHERE id=?", (a["user_id"],))
    conn.execute("""
        INSERT INTO admin_assignments (admin_id, district_id, category_id, assigned_by)
        VALUES (?, ?, ?, ?)
    """, (a["user_id"], a["district_id"], a["category_id"], session["user_id"]))
    conn.execute("""
        UPDATE admin_applications SET status='approved', reviewed_by=?, reviewed_at=CURRENT_TIMESTAMP
        WHERE id=?
    """, (session["user_id"], app_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "approved_admin_application", "application", app_id)
    return jsonify({"message": "Application approved, user promoted to admin"}), 200


@app.route("/api/super/applications/<int:app_id>/reject", methods=["POST"])
@role_required("super_admin")
def api_super_app_reject(app_id):
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    if not reason:
        return jsonify({"error": "Reason zaroori hai"}), 400
    conn = get_conn()
    conn.execute("""
        UPDATE admin_applications SET status='rejected', reviewed_by=?,
            review_reason=?, reviewed_at=CURRENT_TIMESTAMP WHERE id=?
    """, (session["user_id"], reason, app_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "rejected_admin_application", "application", app_id, reason)
    return jsonify({"message": "Application rejected"}), 200


@app.route("/api/super/categories", methods=["POST"])
@role_required("super_admin")
def api_super_add_category():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    color = (data.get("color") or "#3b82f6").strip()
    if not name:
        return jsonify({"error": "Name zaroori hai"}), 400
    slug = name.lower().replace(" ", "-")
    conn = get_conn()
    try:
        conn.execute("INSERT INTO categories (name, slug, color) VALUES (?, ?, ?)",
                     (name, slug, color))
        conn.commit()
        cid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Category pehle se mojood hai"}), 400
    conn.close()
    return jsonify({"id": cid, "message": "Category added"}), 201


@app.route("/api/super/categories/<int:cid>", methods=["DELETE"])
@role_required("super_admin")
def api_super_delete_category(cid):
    conn = get_conn()
    used = conn.execute("SELECT COUNT(*) FROM news WHERE category_id=?", (cid,)).fetchone()[0]
    if used > 0:
        conn.close()
        return jsonify({"error": "Category use mein hai, delete nahi ho sakti"}), 400
    conn.execute("DELETE FROM categories WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"}), 200


@app.route("/api/super/districts", methods=["POST"])
@role_required("super_admin")
def api_super_add_district():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name zaroori hai"}), 400
    slug = name.lower().replace(" ", "-")
    conn = get_conn()
    try:
        conn.execute("INSERT INTO districts (name, slug) VALUES (?, ?)", (name, slug))
        conn.commit()
        did = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "District pehle se mojood hai"}), 400
    conn.close()
    log_activity(session["user_id"], "added_district", "district", did)
    return jsonify({"id": did, "message": "District added"}), 201


@app.route("/api/super/districts/<int:did>", methods=["DELETE"])
@role_required("super_admin")
def api_super_delete_district(did):
    conn = get_conn()
    used = conn.execute("SELECT COUNT(*) FROM news WHERE district_id=?", (did,)).fetchone()[0]
    if used > 0:
        conn.close()
        return jsonify({"error": "District use mein hai, delete nahi ho sakti"}), 400
    admins_linked = conn.execute("SELECT COUNT(*) FROM admin_assignments WHERE district_id=?", (did,)).fetchone()[0]
    if admins_linked > 0:
        conn.close()
        return jsonify({"error": "Ye district kisi admin ko assigned hai, pehle unassign karo"}), 400
    conn.execute("DELETE FROM districts WHERE id=?", (did,))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "deleted_district", "district", did)
    return jsonify({"message": "District deleted"}), 200


@app.route("/api/super/news/all")
@role_required("super_admin")
def api_super_all_news():
    status = request.args.get("status", "").strip()
    district = request.args.get("district", "").strip()
    category = request.args.get("category", "").strip()

    where = ["1=1"]
    params = []
    if status: where.append("n.status = ?"); params.append(status)
    if district: where.append("d.slug = ?"); params.append(district)
    if category: where.append("c.slug = ?"); params.append(category)

    conn = get_conn()
    rows = conn.execute(f"""
        SELECT n.*, c.name AS category_name, d.name AS district_name,
               u.full_name AS author_name, u.username AS author_username
        FROM news n
        JOIN categories c ON n.category_id = c.id
        JOIN districts d ON n.district_id = d.id
        JOIN users u ON n.author_id = u.id
        WHERE {' AND '.join(where)}
        ORDER BY n.id DESC LIMIT 200
    """, params).fetchall()
    conn.close()

    out = []
    for r in rows:
        d = dict(r)
        try: d["media"] = json.loads(d.get("media_json") or "[]")
        except Exception: d["media"] = []
        d.pop("media_json", None)
        out.append(d)
    return jsonify(out)


@app.route("/api/super/news/<int:news_id>", methods=["DELETE"])
@role_required("super_admin")
def api_super_delete_news(news_id):
    conn = get_conn()
    conn.execute("UPDATE news SET status='deleted' WHERE id=?", (news_id,))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "super_deleted_news", "news", news_id)
    return jsonify({"message": "Deleted"}), 200


@app.route("/api/super/news/<int:news_id>", methods=["PUT"])
@role_required("super_admin")
def api_super_edit_news(news_id):
    conn = get_conn()
    n = conn.execute("SELECT * FROM news WHERE id=?", (news_id,)).fetchone()
    if not n:
        conn.close()
        return jsonify({"error": "Not found"}), 404

    title_en = (request.form.get("title_en") or n["title_en"]).strip()
    title_ur = (request.form.get("title_ur") or "").strip() or n["title_ur"]
    content_en = (request.form.get("content_en") or n["content_en"]).strip()
    content_ur = (request.form.get("content_ur") or "").strip() or n["content_ur"]

    try:
        media = json.loads(n["media_json"] or "[]")
    except Exception:
        media = []
    remove_paths = request.form.getlist("remove_media")
    if remove_paths:
        media = [m for m in media if m.get("path") not in remove_paths]

    files = request.files.getlist("images") + request.files.getlist("videos")
    for f in files:
        if not f or f.filename == "":
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext in ALLOWED_IMAGES:
            rel = save_upload(f, IMAGE_DIR, ALLOWED_IMAGES)
            if rel: media.append({"type": "image", "path": rel, "thumb": None})
        elif ext in ALLOWED_VIDEOS:
            rel = save_upload(f, VIDEO_DIR, ALLOWED_VIDEOS)
            if rel: media.append({"type": "video", "path": rel, "thumb": None})

    conn.execute("""
        UPDATE news SET title_en=?, title_ur=?, content_en=?, content_ur=?,
                        media_json=?, updated_at=CURRENT_TIMESTAMP
        WHERE id=?
    """, (title_en, title_ur, content_en, content_ur, json.dumps(media), news_id))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "super_edited_news", "news", news_id)
    return jsonify({"message": "Updated"}), 200


@app.route("/api/super/activity-log")
@role_required("super_admin")
def api_super_activity():
    conn = get_conn()
    rows = conn.execute("""
        SELECT l.*, u.full_name AS user_name, u.username AS user_username
        FROM activity_log l LEFT JOIN users u ON l.user_id = u.id
        ORDER BY l.id DESC LIMIT 200
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/super/about", methods=["PUT"])
@role_required("super_admin")
def api_super_update_about():
    data = request.get_json() or {}
    allowed_keys = [
        "dev_name", "dev_location", "dev_role", "dev_bio", "dev_motto",
        "dev_mission", "dev_story", "dev_tech_stack", "dev_github",
        "dev_email", "dev_whatsapp", "dev_twitter", "dev_footer_note", "dev_version"
    ]
    conn = get_conn()
    for k, v in data.items():
        if k in allowed_keys:
            conn.execute("""
                INSERT INTO site_settings (key, value, updated_by, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_by = excluded.updated_by,
                    updated_at = CURRENT_TIMESTAMP
            """, (k, v, session["user_id"]))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "updated_about_page")
    return jsonify({"message": "About updated"}), 200


@app.route("/api/super/about/photo", methods=["POST"])
@role_required("super_admin")
def api_super_about_photo():
    if "photo" not in request.files:
        return jsonify({"error": "No file"}), 400
    f = request.files["photo"]
    rel = save_upload(f, DEV_DIR, ALLOWED_IMAGES)
    if not rel:
        return jsonify({"error": "Invalid file (jpg/png/webp only)"}), 400
    conn = get_conn()
    conn.execute("""
        INSERT INTO site_settings (key, value, updated_by, updated_at)
        VALUES ('dev_photo', ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            updated_by = excluded.updated_by,
            updated_at = CURRENT_TIMESTAMP
    """, (rel, session["user_id"]))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "updated_about_photo")
    return jsonify({"path": rel, "message": "Photo updated"}), 200


@app.route("/api/super/announcements")
@role_required("super_admin")
def api_super_announcements():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM announcements ORDER BY priority DESC, id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/super/announcements", methods=["POST"])
@role_required("super_admin")
def api_super_add_announcement():
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    ann_type = (data.get("type") or "info").strip()
    is_active = 1 if data.get("is_active", True) else 0
    dismissible = 1 if data.get("dismissible", True) else 0
    priority = int(data.get("priority", 0))
    start_at = data.get("start_at") or None
    end_at = data.get("end_at") or None

    if not title or not message:
        return jsonify({"error": "Title aur message zaroori hain"}), 400
    if ann_type not in ANNOUNCEMENT_TYPES:
        return jsonify({"error": "Invalid type"}), 400

    conn = get_conn()
    cur = conn.execute("""
        INSERT INTO announcements (title, message, type, is_active, dismissible,
                                   priority, start_at, end_at, created_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (title, message, ann_type, is_active, dismissible, priority,
          start_at, end_at, session["user_id"]))
    conn.commit()
    aid = cur.lastrowid
    conn.close()
    log_activity(session["user_id"], "created_announcement", "announcement", aid)
    return jsonify({"id": aid, "message": "Announcement created"}), 201


@app.route("/api/super/announcements/<int:aid>", methods=["PUT"])
@role_required("super_admin")
def api_super_edit_announcement(aid):
    data = request.get_json() or {}
    conn = get_conn()
    a = conn.execute("SELECT * FROM announcements WHERE id=?", (aid,)).fetchone()
    if not a:
        conn.close()
        return jsonify({"error": "Not found"}), 404

    fields = []
    params = []
    for f in ["title", "message", "type", "priority", "start_at", "end_at"]:
        if f in data:
            fields.append(f"{f} = ?")
            params.append(data[f])
    if "is_active" in data:
        fields.append("is_active = ?"); params.append(1 if data["is_active"] else 0)
    if "dismissible" in data:
        fields.append("dismissible = ?"); params.append(1 if data["dismissible"] else 0)

    if not fields:
        conn.close()
        return jsonify({"error": "No changes"}), 400

    params.append(aid)
    conn.execute(f"UPDATE announcements SET {', '.join(fields)}, updated_at=CURRENT_TIMESTAMP WHERE id = ?", params)
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "edited_announcement", "announcement", aid)
    return jsonify({"message": "Updated"}), 200


@app.route("/api/super/announcements/<int:aid>", methods=["DELETE"])
@role_required("super_admin")
def api_super_delete_announcement(aid):
    conn = get_conn()
    conn.execute("DELETE FROM announcements WHERE id=?", (aid,))
    conn.commit()
    conn.close()
    log_activity(session["user_id"], "deleted_announcement", "announcement", aid)
    return jsonify({"message": "Deleted"}), 200


@app.route("/api/super/announcements/<int:aid>/toggle", methods=["POST"])
@role_required("super_admin")
def api_super_toggle_announcement(aid):
    conn = get_conn()
    a = conn.execute("SELECT is_active FROM announcements WHERE id=?", (aid,)).fetchone()
    if not a:
        conn.close()
        return jsonify({"error": "Not found"}), 404
    new_state = 0 if a["is_active"] else 1
    conn.execute("UPDATE announcements SET is_active=? WHERE id=?", (new_state, aid))
    conn.commit()
    conn.close()
    return jsonify({"is_active": bool(new_state)}), 200


# =====================================================================
# RUN
# =====================================================================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)