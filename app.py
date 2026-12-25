import os, sqlite3, uuid, shutil, logging, math, csv, io, json
import hashlib
import hmac
import re
import secrets
import time
from decimal import Decimal
from pathlib import Path
from datetime import datetime, date, timedelta
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, jsonify, make_response)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from services.watsonx import ask_watsonx, WatsonxError
from services.rag import load_chunks
from services.guardrails import check_rate_limit, validate_input, filter_output
from services.orchestrator import AgentOrchestrator
from services.otp import (
    OTPConfigurationError,
    OTPDeliveryError,
    send_registration_otp,
    validate_otp_configuration,
)

ROOT    = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
ORCHESTRATOR = AgentOrchestrator()
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
INSTANCE_DIR = Path(
    os.getenv("INSTANCE_DIR", str(ROOT / "instance"))
).expanduser()
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = Path(
    os.getenv("LOG_FILE", str(INSTANCE_DIR / "vyaparmitra.log"))
).expanduser()
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

# ── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)

# ── Flask app ──────────────────────────────────────────────────────────────
app = Flask(__name__)
secret_key = os.getenv("FLASK_SECRET_KEY", "local-dev-key-change-in-production")
if APP_ENV == "production" and (
    len(secret_key) < 32
    or secret_key == "local-dev-key-change-in-production"
    or "replace-with" in secret_key.lower()
):
    raise RuntimeError(
        "Production requires a unique FLASK_SECRET_KEY of at least 32 characters."
    )
app.secret_key = secret_key
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
secure_cookie = os.getenv(
    "SESSION_COOKIE_SECURE",
    "true" if APP_ENV == "production" else "false",
).strip().lower()
if secure_cookie not in {"true", "false", "1", "0", "yes", "no"}:
    raise RuntimeError("SESSION_COOKIE_SECURE must be true or false.")
app.config["SESSION_COOKIE_SECURE"] = secure_cookie in {"true", "1", "yes"}
LOGIN_IP_MAX_ATTEMPTS = int(os.getenv("LOGIN_IP_MAX_ATTEMPTS", "20"))
LOGIN_IP_WINDOW_SECONDS = int(os.getenv("LOGIN_IP_WINDOW_SECONDS", "900"))
if not 1 <= LOGIN_IP_MAX_ATTEMPTS <= 100:
    raise RuntimeError("LOGIN_IP_MAX_ATTEMPTS must be between 1 and 100.")
if not 60 <= LOGIN_IP_WINDOW_SECONDS <= 86400:
    raise RuntimeError("LOGIN_IP_WINDOW_SECONDS must be between 60 and 86400.")

DB = Path(
    os.getenv("DATABASE_PATH", str(INSTANCE_DIR / "vyaparmitra.db"))
).expanduser()
UPLOADS = Path(
    os.getenv("UPLOADS_DIR", str(ROOT / "static" / "uploads"))
).expanduser()
BACKUP_DIR = Path(
    os.getenv("BACKUP_DIR", str(INSTANCE_DIR / "backups"))
).expanduser()
UPLOADS.mkdir(parents=True, exist_ok=True)
DB.parent.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def format_inr(value) -> str:
    amount = Decimal(str(value)).quantize(Decimal("0.01"))
    sign = "-" if amount < 0 else ""
    whole, paise = f"{abs(amount):.2f}".split(".")
    if len(whole) > 3:
        prefix, last_three = whole[:-3], whole[-3:]
        groups = []
        while prefix:
            groups.insert(0, prefix[-2:])
            prefix = prefix[:-2]
        whole = ",".join(groups + [last_three])
    return f"{sign}₹{whole}.{paise}"


def format_indian_date(value) -> str:
    try:
        parsed = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return str(value)
    return parsed.strftime("%d/%m/%Y")


def format_indian_datetime(value) -> str:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return str(value)
    return parsed.strftime("%d/%m/%Y, %I:%M %p")


app.jinja_env.filters["inr"] = format_inr
app.jinja_env.filters["india_date"] = format_indian_date
app.jinja_env.filters["india_datetime"] = format_indian_datetime


# ── Database ───────────────────────────────────────────────────────────────

def get_db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db():
    """Create tables and run migrations to bring schema up to date."""
    with get_db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id       INTEGER PRIMARY KEY AUTOINCREMENT,
          name     TEXT NOT NULL,
          shop     TEXT NOT NULL,
          email    TEXT UNIQUE NOT NULL,
          password TEXT NOT NULL,
          language TEXT DEFAULT 'hi',
          role     TEXT DEFAULT 'vendor',
          created  TEXT NOT NULL);

        CREATE TABLE IF NOT EXISTS chats(
          id       INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id  INTEGER NOT NULL,
          question TEXT NOT NULL,
          answer   TEXT NOT NULL,
          image    TEXT,
          tool_used TEXT,
          agent_name TEXT NOT NULL DEFAULT 'ai_saathi',
          sources TEXT,
          created  TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id));

        CREATE TABLE IF NOT EXISTS pending_registrations(
          email TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          shop TEXT NOT NULL,
          password_hash TEXT NOT NULL,
          otp_salt TEXT NOT NULL,
          otp_hash TEXT NOT NULL,
          expires_at INTEGER NOT NULL,
          resend_after INTEGER NOT NULL,
          attempts INTEGER NOT NULL DEFAULT 0);

        CREATE TABLE IF NOT EXISTS otp_request_limits(
          client_key TEXT PRIMARY KEY,
          window_started INTEGER NOT NULL,
          request_count INTEGER NOT NULL);

        CREATE TABLE IF NOT EXISTS login_attempt_limits(
          client_key TEXT PRIMARY KEY,
          window_started INTEGER NOT NULL,
          request_count INTEGER NOT NULL);

        CREATE TABLE IF NOT EXISTS inventory(
          id       INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id  INTEGER NOT NULL,
          item     TEXT NOT NULL,
          quantity INTEGER NOT NULL DEFAULT 0,
          price    REAL NOT NULL DEFAULT 0,
          purchase_price REAL NOT NULL DEFAULT 0,
          updated  TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id));

        CREATE TABLE IF NOT EXISTS sales(
          id             INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id        INTEGER NOT NULL,
          item_id        INTEGER,
          item_name      TEXT,
          quantity       INTEGER DEFAULT 1,
          price_per_unit REAL DEFAULT 0,
          cost_per_unit  REAL,
          description    TEXT NOT NULL,
          amount         REAL NOT NULL,
          sold_on        TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id));

        CREATE TABLE IF NOT EXISTS sale_operation_receipts(
          operation_id TEXT PRIMARY KEY,
          user_id      INTEGER NOT NULL,
          sale_id      INTEGER NOT NULL,
          created      TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id),
          FOREIGN KEY(sale_id) REFERENCES sales(id));

        CREATE TABLE IF NOT EXISTS activity(
          id      INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER,
          event   TEXT NOT NULL,
          created TEXT NOT NULL);

        -- Udhaar (Credit) Management tables
        CREATE TABLE IF NOT EXISTS credit_customers(
          id            INTEGER PRIMARY KEY AUTOINCREMENT,
          vendor_id     INTEGER NOT NULL,
          customer_name TEXT NOT NULL,
          mobile        TEXT,
          created_at    TEXT NOT NULL,
          FOREIGN KEY(vendor_id) REFERENCES users(id));

        CREATE TABLE IF NOT EXISTS credit_transactions(
          id               INTEGER PRIMARY KEY AUTOINCREMENT,
          vendor_id        INTEGER NOT NULL,
          customer_id      INTEGER NOT NULL,
          transaction_type TEXT NOT NULL CHECK(transaction_type IN ('CREDIT','REPAYMENT','ADJUSTMENT','REVERSAL')),
          amount           REAL NOT NULL CHECK(amount > 0),
          description      TEXT,
          quantity         TEXT,
          transaction_date TEXT NOT NULL,
          due_date         TEXT,
          notes            TEXT,
          is_void          INTEGER NOT NULL DEFAULT 0,
          created_at       TEXT NOT NULL,
          FOREIGN KEY(vendor_id) REFERENCES users(id),
          FOREIGN KEY(customer_id) REFERENCES credit_customers(id));

        CREATE TABLE IF NOT EXISTS credit_audit_log(
          id             INTEGER PRIMARY KEY AUTOINCREMENT,
          vendor_id      INTEGER NOT NULL,
          transaction_id INTEGER,
          action         TEXT NOT NULL,
          previous_value TEXT,
          new_value      TEXT,
          created_at     TEXT NOT NULL,
          FOREIGN KEY(vendor_id) REFERENCES users(id));

        CREATE INDEX IF NOT EXISTS idx_cc_vendor   ON credit_customers(vendor_id);
        CREATE INDEX IF NOT EXISTS idx_ct_vendor   ON credit_transactions(vendor_id);
        CREATE INDEX IF NOT EXISTS idx_ct_customer ON credit_transactions(customer_id);
        CREATE INDEX IF NOT EXISTS idx_ct_date     ON credit_transactions(transaction_date);
        CREATE INDEX IF NOT EXISTS idx_inventory_user_item
          ON inventory(user_id, item);
        CREATE INDEX IF NOT EXISTS idx_inventory_user_quantity
          ON inventory(user_id, quantity);
        CREATE INDEX IF NOT EXISTS idx_sales_user_sold_on
          ON sales(user_id, sold_on);
        """)

        # Migration: add new columns to sales table if they don't exist
        existing = {r[1] for r in c.execute("PRAGMA table_info(sales)")}
        for col, definition in [
            ("item_id",        "INTEGER"),
            ("item_name",      "TEXT"),
            ("quantity",       "INTEGER DEFAULT 1"),
            ("price_per_unit", "REAL DEFAULT 0"),
            ("cost_per_unit",  "REAL"),
        ]:
            if col not in existing:
                c.execute(f"ALTER TABLE sales ADD COLUMN {col} {definition}")

        existing_inventory = {
            row[1] for row in c.execute("PRAGMA table_info(inventory)")
        }
        if "purchase_price" not in existing_inventory:
            c.execute(
                "ALTER TABLE inventory ADD COLUMN purchase_price "
                "REAL NOT NULL DEFAULT 0"
            )

        # Migration: add tool_used to chats if missing
        existing_chats = {r[1] for r in c.execute("PRAGMA table_info(chats)")}
        if "tool_used" not in existing_chats:
            c.execute("ALTER TABLE chats ADD COLUMN tool_used TEXT")
        if "agent_name" not in existing_chats:
            c.execute(
                "ALTER TABLE chats ADD COLUMN agent_name TEXT NOT NULL DEFAULT 'ai_saathi'"
            )
        if "sources" not in existing_chats:
            c.execute("ALTER TABLE chats ADD COLUMN sources TEXT")
        c.execute(
            "CREATE INDEX IF NOT EXISTS idx_chats_user_agent "
            "ON chats(user_id, agent_name, id)"
        )
        now = int(time.time())
        c.execute(
            "DELETE FROM pending_registrations WHERE expires_at<=?", (now,)
        )
        c.execute(
            "DELETE FROM otp_request_limits WHERE window_started<?",
            (now - 86400,),
        )
        c.execute(
            "DELETE FROM login_attempt_limits WHERE window_started<?",
            (now - 86400,),
        )


def log_event(uid, event: str):
    with get_db() as c:
        c.execute("INSERT INTO activity(user_id,event,created) VALUES(?,?,?)",
                  (uid, event, datetime.now().isoformat(timespec="seconds")))


def get_agent_chat_history(uid: int, agent_name: str, limit: int = 20) -> list:
    with get_db() as c:
        rows = c.execute(
            "SELECT question,answer,tool_used,created FROM chats "
            "WHERE user_id=? AND agent_name=? ORDER BY id DESC LIMIT ?",
            (uid, agent_name, limit),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_otp_policy() -> dict:
    policy = {
        "ttl": ("OTP_TTL_SECONDS", 300, 60, 900),
        "cooldown": ("OTP_RESEND_COOLDOWN_SECONDS", 60, 10, 3600),
        "attempts": ("OTP_MAX_ATTEMPTS", 5, 1, 10),
        "ip_limit": ("OTP_IP_MAX_REQUESTS", 5, 1, 50),
        "ip_window": ("OTP_IP_WINDOW_SECONDS", 3600, 60, 86400),
    }
    values = {}
    for key, (env_name, default, minimum, maximum) in policy.items():
        try:
            value = int(os.getenv(env_name, str(default)))
        except ValueError as exc:
            raise OTPConfigurationError(
                f"{env_name} must be a whole number."
            ) from exc
        if not minimum <= value <= maximum:
            raise OTPConfigurationError(
                f"{env_name} must be between {minimum} and {maximum}."
            )
        values[key] = value
    return values


def _otp_digest(salt: str, code: str) -> str:
    secret = app.secret_key
    key = secret if isinstance(secret, bytes) else str(secret).encode("utf-8")
    return hmac.new(
        key, f"{salt}:{code}".encode("utf-8"), hashlib.sha256,
    ).hexdigest()


def _request_limit_client_key(namespace: str, remote_addr: str) -> str:
    secret = app.secret_key
    key = secret if isinstance(secret, bytes) else str(secret).encode("utf-8")
    return hmac.new(
        key, f"{namespace}:{remote_addr or 'unknown'}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def consume_otp_request(remote_addr: str) -> tuple[bool, int]:
    policy = get_otp_policy()
    now = int(time.time())
    client_key = _request_limit_client_key("otp", remote_addr)
    with get_db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute(
            "DELETE FROM pending_registrations WHERE expires_at<=?", (now,)
        )
        row = c.execute(
            "SELECT window_started,request_count FROM otp_request_limits "
            "WHERE client_key=?",
            (client_key,),
        ).fetchone()
        if not row or now - row["window_started"] >= policy["ip_window"]:
            c.execute(
                "INSERT INTO otp_request_limits(client_key,window_started,request_count) "
                "VALUES(?,?,1) ON CONFLICT(client_key) DO UPDATE SET "
                "window_started=excluded.window_started,request_count=1",
                (client_key, now),
            )
            return True, 0
        if row["request_count"] >= policy["ip_limit"]:
            wait = max(1, policy["ip_window"] - (now - row["window_started"]))
            return False, wait
        c.execute(
            "UPDATE otp_request_limits SET request_count=request_count+1 "
            "WHERE client_key=?",
            (client_key,),
        )
    return True, 0


def consume_login_attempt(remote_addr: str) -> tuple[bool, int]:
    now = int(time.time())
    client_key = _request_limit_client_key("login", remote_addr)
    with get_db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "SELECT window_started,request_count FROM login_attempt_limits "
            "WHERE client_key=?",
            (client_key,),
        ).fetchone()
        if not row or now - row["window_started"] >= LOGIN_IP_WINDOW_SECONDS:
            c.execute(
                "INSERT INTO login_attempt_limits(client_key,window_started,request_count) "
                "VALUES(?,?,1) ON CONFLICT(client_key) DO UPDATE SET "
                "window_started=excluded.window_started,request_count=1",
                (client_key, now),
            )
            return True, 0
        if row["request_count"] >= LOGIN_IP_MAX_ATTEMPTS:
            wait = max(
                1, LOGIN_IP_WINDOW_SECONDS - (now - row["window_started"]),
            )
            return False, wait
        c.execute(
            "UPDATE login_attempt_limits SET request_count=request_count+1 "
            "WHERE client_key=?",
            (client_key,),
        )
    return True, 0


# ── Auth helpers ───────────────────────────────────────────────────────────

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("uid"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped


def get_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.before_request
def protect_state_changes():
    if request.method != "POST" or app.testing:
        return None
    expected = session.get("_csrf_token")
    supplied = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token")
        or ""
    )
    if expected and hmac.compare_digest(str(expected), str(supplied)):
        return None
    if request.is_json or request.path.startswith("/api/"):
        return jsonify(
            ok=False,
            error="Security token expired. Refresh the page and try again.",
        ), 400
    return render_template("400.html"), 400


@app.context_processor
def shared_context():
    user = None
    if session.get("uid"):
        with get_db() as c:
            user = c.execute(
                "SELECT id,name,shop,email,language,role FROM users WHERE id=?",
                (session["uid"],)
            ).fetchone()
    return {"current_user": user, "csrf_token": get_csrf_token}


# ── Routes: auth ──────────────────────────────────────────────────────────

@app.route("/")
def index():
    if session.get("uid"):
        return redirect(url_for("dashboard"))
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET" and session.get("pending_registration_email"):
        return redirect(url_for("verify_registration"))

    if request.method == "POST":
        name     = request.form.get("name", "").strip()
        shop     = request.form.get("shop", "").strip() or (name + "'s Shop")
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if (not name or len(name) > 100 or not shop or len(shop) > 150
                or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
                or len(email) > 254 or len(password) < 8 or len(password) > 256):
            flash(
                "Valid name, shop, email aur 8–256 character password zaroori hai.",
                "error",
            )
        else:
            try:
                validate_otp_configuration(app.secret_key)
                policy = get_otp_policy()
            except OTPConfigurationError as exc:
                flash(str(exc), "error")
                return render_template("register.html")

            try:
                allowed, wait = consume_otp_request(request.remote_addr or "")
            except OTPConfigurationError as exc:
                flash(str(exc), "error")
                return render_template("register.html")
            if not allowed:
                flash(
                    f"Too many verification requests. Please try again in {wait} seconds.",
                    "error",
                )
                return render_template("register.html")

            now = int(time.time())
            otp = f"{secrets.randbelow(1_000_000):06d}"
            salt = secrets.token_hex(16)
            otp_hash = _otp_digest(salt, otp)
            password_hash = generate_password_hash(password)
            reservation = "ready"
            try:
                with get_db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    existing_user = c.execute(
                        "SELECT 1 FROM users WHERE email=?", (email,)
                    ).fetchone()
                    pending = c.execute(
                        "SELECT expires_at,resend_after FROM pending_registrations "
                        "WHERE email=?",
                        (email,),
                    ).fetchone()
                    if existing_user:
                        reservation = "unavailable"
                    elif (pending and pending["expires_at"] > now
                          and pending["resend_after"] > now):
                        reservation = "cooldown"
                    else:
                        c.execute(
                            "INSERT INTO pending_registrations(email,name,shop,password_hash,"
                            "otp_salt,otp_hash,expires_at,resend_after,attempts) "
                            "VALUES(?,?,?,?,?,?,?,?,0) ON CONFLICT(email) DO UPDATE SET "
                            "name=excluded.name,shop=excluded.shop,"
                            "password_hash=excluded.password_hash,otp_salt=excluded.otp_salt,"
                            "otp_hash=excluded.otp_hash,expires_at=excluded.expires_at,"
                            "resend_after=excluded.resend_after,attempts=0",
                            (email, name, shop, password_hash, salt, otp_hash,
                             now + policy["ttl"], now + policy["cooldown"]),
                        )
            except sqlite3.Error:
                logger.exception("Could not prepare pending registration.")
                flash(
                    "Verification setup failed. Please retry; no account was created.",
                    "error",
                )
                return render_template("register.html")

            if reservation in {"unavailable", "cooldown"}:
                session["pending_registration_email"] = email
                flash(
                    "Check your inbox if a code was sent. If no code arrives, "
                    "sign in or restart registration.",
                    "info",
                )
                return redirect(url_for("verify_registration"))

            try:
                send_registration_otp(email, otp, policy["ttl"])
            except OTPConfigurationError as exc:
                with get_db() as c:
                    c.execute(
                        "DELETE FROM pending_registrations WHERE email=? AND otp_hash=?",
                        (email, otp_hash),
                    )
                flash(str(exc), "error")
                return render_template("register.html")
            except OTPDeliveryError:
                logger.warning("Registration OTP email delivery failed.")
                with get_db() as c:
                    c.execute(
                        "DELETE FROM pending_registrations WHERE email=? AND otp_hash=?",
                        (email, otp_hash),
                    )
                flash(
                    "Verification email delivery failed. Check SMTP configuration; "
                    "no account was created.",
                    "error",
                )
                return render_template("register.html")

            session["pending_registration_email"] = email
            flash(
                "Check your inbox if a code was sent. If no code arrives, "
                "sign in or restart registration.",
                "info",
            )
            return redirect(url_for("verify_registration"))
    return render_template("register.html")


@app.route("/register/verify", methods=["GET", "POST"])
def verify_registration():
    email = session.get("pending_registration_email")
    if not email:
        flash("Start registration to request an email verification code.", "error")
        return redirect(url_for("register"))

    if request.method == "POST":
        try:
            policy = get_otp_policy()
        except OTPConfigurationError as exc:
            flash(str(exc), "error")
            return render_template(
                "register.html", verification_pending=True, pending_email=email,
            )

        submitted = request.form.get("otp", "").strip()
        now = int(time.time())
        outcome = "invalid"
        uid = None
        with get_db() as c:
            c.execute("BEGIN IMMEDIATE")
            pending = c.execute(
                "SELECT * FROM pending_registrations WHERE email=?", (email,)
            ).fetchone()
            if pending and pending["expires_at"] <= now:
                c.execute("DELETE FROM pending_registrations WHERE email=?", (email,))
                outcome = "expired"
            elif pending and pending["attempts"] >= policy["attempts"]:
                c.execute("DELETE FROM pending_registrations WHERE email=?", (email,))
                outcome = "locked"
            elif pending and not re.fullmatch(r"\d{6}", submitted):
                attempts = pending["attempts"] + 1
                if attempts >= policy["attempts"]:
                    c.execute("DELETE FROM pending_registrations WHERE email=?", (email,))
                    outcome = "locked"
                else:
                    c.execute(
                        "UPDATE pending_registrations SET attempts=? WHERE email=?",
                        (attempts, email),
                    )
                    outcome = "invalid"
            elif pending and not hmac.compare_digest(
                _otp_digest(pending["otp_salt"], submitted), pending["otp_hash"],
            ):
                attempts = pending["attempts"] + 1
                if attempts >= policy["attempts"]:
                    c.execute("DELETE FROM pending_registrations WHERE email=?", (email,))
                    outcome = "locked"
                else:
                    c.execute(
                        "UPDATE pending_registrations SET attempts=? WHERE email=?",
                        (attempts, email),
                    )
                    outcome = "invalid"
            elif pending:
                try:
                    cursor = c.execute(
                        "INSERT INTO users(name,shop,email,password,created) "
                        "VALUES(?,?,?,?,?)",
                        (pending["name"], pending["shop"], email,
                         pending["password_hash"],
                         datetime.now().isoformat(timespec="seconds")),
                    )
                    uid = cursor.lastrowid
                    c.execute(
                        "DELETE FROM pending_registrations WHERE email=?", (email,)
                    )
                    outcome = "verified"
                except sqlite3.IntegrityError:
                    c.execute(
                        "DELETE FROM pending_registrations WHERE email=?", (email,)
                    )
                    outcome = "invalid"

        if outcome == "verified":
            session.clear()
            session["uid"] = uid
            log_event(uid, "Account created after email verification")
            logger.info("New verified account: uid=%s", uid)
            return redirect(url_for("dashboard"))
        if outcome == "expired":
            session.pop("pending_registration_email", None)
            flash("The code expired. Restart registration to request a new one.", "error")
        elif outcome == "locked":
            session.pop("pending_registration_email", None)
            flash("Too many incorrect codes. Restart registration to try again.", "error")
        else:
            flash(
                "The code could not be verified. Check it and try again, "
                "or request a new code.",
                "error",
            )

    return render_template(
        "register.html", verification_pending=True, pending_email=email,
    )


@app.route("/register/resend", methods=["POST"])
def resend_registration_otp():
    email = session.get("pending_registration_email")
    if not email:
        flash("Start registration to request an email verification code.", "error")
        return redirect(url_for("register"))

    try:
        validate_otp_configuration(app.secret_key)
        policy = get_otp_policy()
        allowed, wait = consume_otp_request(request.remote_addr or "")
    except OTPConfigurationError as exc:
        flash(str(exc), "error")
        return redirect(url_for("verify_registration"))

    if not allowed:
        flash(f"Too many verification requests. Try again in {wait} seconds.", "error")
        return redirect(url_for("verify_registration"))

    now = int(time.time())
    reservation = "ready"
    with get_db() as c:
        c.execute("BEGIN IMMEDIATE")
        pending = c.execute(
            "SELECT resend_after FROM pending_registrations WHERE email=?",
            (email,),
        ).fetchone()
        if not pending:
            reservation = "unavailable"
        elif pending["resend_after"] > now:
            reservation = "cooldown"
        else:
            c.execute(
                "UPDATE pending_registrations SET resend_after=? WHERE email=?",
                (now + policy["cooldown"], email),
            )
    if reservation == "unavailable":
        flash(
            "Check your inbox if a valid code was issued; otherwise sign in or restart registration.",
            "info",
        )
        return redirect(url_for("verify_registration"))
    if reservation == "cooldown":
        flash(
            "Check your inbox if a valid code was issued; otherwise sign in or restart registration.",
            "info",
        )
        return redirect(url_for("verify_registration"))

    otp = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(16)
    otp_hash = _otp_digest(salt, otp)
    try:
        send_registration_otp(email, otp, policy["ttl"])
    except OTPConfigurationError as exc:
        flash(str(exc), "error")
        return redirect(url_for("verify_registration"))
    except OTPDeliveryError:
        logger.warning("Registration OTP resend delivery failed.")
        flash("The verification email could not be delivered. Check SMTP settings.", "error")
        return redirect(url_for("verify_registration"))

    with get_db() as c:
        updated_count = c.execute(
            "UPDATE pending_registrations SET otp_salt=?,otp_hash=?,expires_at=?,"
            "attempts=0 WHERE email=? AND resend_after=?",
            (salt, otp_hash, now + policy["ttl"], email,
             now + policy["cooldown"]),
        ).rowcount
    if updated_count != 1:
        flash(
            "The verification request changed while resending. Sign in if registration "
            "completed; otherwise restart registration.",
            "error",
        )
        return redirect(url_for("verify_registration"))
    flash(
        "Check your inbox if a valid code was issued; otherwise sign in or restart registration.",
        "info",
    )
    return redirect(url_for("verify_registration"))


@app.route("/register/cancel", methods=["POST"])
def cancel_registration():
    session.pop("pending_registration_email", None)
    return redirect(url_for("register"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        allowed, wait = consume_login_attempt(request.remote_addr or "")
        if not allowed:
            flash(
                f"Too many login attempts. Try again in {max(1, (wait + 59) // 60)} minutes.",
                "error",
            )
            return (
                render_template("login.html"),
                429,
                {"Retry-After": str(wait)},
            )
        email = request.form.get("email", "").strip().lower()
        with get_db() as c:
            user = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            session.clear()
            session["uid"] = user["id"]
            log_event(user["id"], "Logged in")
            return redirect(url_for("dashboard"))
        flash("Email ya password sahi nahi hai.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    if session.get("uid"):
        log_event(session["uid"], "Logged out")
    session.clear()
    return redirect(url_for("login"))


# ── Routes: dashboard ─────────────────────────────────────────────────────

@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["uid"]
    with get_db() as c:
        summary = ORCHESTRATOR.get_overview_summary(c, uid)
    return render_template("dashboard.html",
                           chat_count=summary["chat_count"],
                           stock_count=summary["stock_count"],
                           sales_total=summary["sales_total"],
                           today_total=summary["today_total"],
                           month_profit=summary["month_profit"],
                           month_profit_records=summary["month_profit_records"],
                           recent=summary["recent"], low_stock=summary["low_stock"],
                           total_items=summary["total_items"],
                           udhaar_outstanding=summary["udhaar_outstanding"],
                           udhaar_customers=summary["udhaar_customers"],
                           agent_history=get_agent_chat_history(uid, "overview"))


# ── Routes: AI assistant ──────────────────────────────────────────────────

@app.route("/assistant")
@login_required
def assistant():
    with get_db() as c:
        result = ORCHESTRATOR.agents["ai_saathi"].run(
            c, session["uid"], "get_chat_history", {}
        )
    return render_template("assistant.html", history=result["history"])


@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    return _handle_agent_chat()


@app.route("/api/agents/<agent_name>/chat", methods=["POST"])
@login_required
def api_agent_chat(agent_name):
    if agent_name not in ORCHESTRATOR.agents:
        return jsonify(ok=False, error="Unknown section agent."), 404
    return _handle_agent_chat(agent_name)


def _handle_agent_chat(agent_name=None):
    uid  = session["uid"]
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, error="A JSON message object is required."), 400
    raw_message = data.get("message")
    message = raw_message.strip() if isinstance(raw_message, str) else ""

    if not message:
        return jsonify(ok=False, error="Pehle apna sawaal likhiye."), 400
    if len(message) > 5000:
        return jsonify(ok=False, error="Message 5000 characters se chhota rakhein."), 400

    # Rate limit
    allowed, rate_err = check_rate_limit(uid)
    if not allowed:
        return jsonify(ok=False, error=rate_err), 429

    # Input validation / guardrail
    safe, input_err = validate_input(message)
    if not safe:
        log_event(uid, "Guardrail blocked input")
        return jsonify(ok=False, error=input_err), 400

    # Get user info
    with get_db() as c:
        user = c.execute("SELECT name,shop,language FROM users WHERE id=?", (uid,)).fetchone()

    requested_language = data.get("language")
    language = (
        requested_language
        if isinstance(requested_language, str) and requested_language in {"hi", "en"}
        else user["language"] or "hi"
    )
    image_name = data.get("image_name")
    if image_name is not None and not isinstance(image_name, str):
        return jsonify(ok=False, error="Invalid image reference."), 400
    if image_name and agent_name not in (None, "ai_saathi"):
        return jsonify(
            ok=False, error="Image uploads are supported only in AI Saathi."
        ), 400
    image_notice = (
        "\n\nImage understanding unavailable hai; is upload ko text-only chat se "
        "analyse nahi kiya ja sakta."
        if image_name else ""
    )

    orchestrator = ORCHESTRATOR
    result = {}
    try:
        with get_db() as db_conn:
            is_confirm = message.lower().strip() in {"confirm", "haan", "ha", "yes", "ok"}
            is_cancel = message.lower().strip() in {
                "cancel", "cancel sale", "cancel kar do", "nahi", "nahin",
                "nahi karo", "no",
            }
            pending = session.get("pending_agent_operation")
            if is_cancel and pending:
                if agent_name not in (None, "ai_saathi", pending.get("agent")):
                    return jsonify(
                        ok=False,
                        error="Please cancel this operation in its owning agent panel.",
                    ), 409
                session.pop("pending_agent_operation", None)
                result = {
                    "answer": "The pending operation was cancelled. No record was saved.",
                    "tool_used": None,
                    "cancelled": True,
                    "active_agents": [pending.get("agent")],
                }
            elif is_confirm and pending:
                if (agent_name not in (None, "ai_saathi", pending.get("agent"))):
                    return jsonify(
                        ok=False,
                        error="Please confirm this operation in its owning agent panel.",
                    ), 409
                session.pop("pending_agent_operation", None)
                result = orchestrator.execute_confirmed(
                    pending=pending,
                    user_id=uid,
                    user_name=user["name"],
                    language=language,
                    db_conn=db_conn,
                    ask_llm_fn=ask_watsonx,
                )
            else:
                if pending:
                    session.pop("pending_agent_operation", None)
                if agent_name and agent_name != "ai_saathi":
                    result = orchestrator.execute_for_agent(
                        agent_name=agent_name,
                        message=message,
                        user_id=uid,
                        user_name=user["name"],
                        shop_name=user["shop"],
                        language=language,
                        db_conn=db_conn,
                        ask_llm_fn=ask_watsonx,
                    )
                else:
                    result = orchestrator.execute(
                        message=message,
                        user_id=uid,
                        user_name=user["name"],
                        shop_name=user["shop"],
                        language=language,
                        db_conn=db_conn,
                        ask_llm_fn=ask_watsonx,
                    )
                if result.get("needs_confirmation"):
                    session["pending_agent_operation"] = result["pending_operation"]

        answer = result["answer"]
        tool_used = result.get("tool_used")
    except WatsonxError as e:
        answer    = f"IBM watsonx connection error: {e}"
        tool_used = None
        logger.error("WatsonxError in api_chat: %s", e)
    except sqlite3.Error:
        logger.exception("Database error while handling agent request")
        return jsonify(
            ok=False,
            error="The database could not save this operation. No success was reported.",
        ), 500
    except Exception as e:
        answer    = "AI service abhi respond nahi kar paayi. Credentials aur quota check karke retry karein."
        tool_used = None
        logger.exception("Unexpected error in api_chat")

    if image_name:
        answer = f"{answer}{image_notice}"

    # Output guardrail
    answer = filter_output(answer)
    raw_sources = (
        result.get("tool_result", {}).get("sources", [])
        if isinstance(result.get("tool_result"), dict) else []
    )
    sources = [
        {"source": source["source"], "chunk": source["chunk"]}
        for source in raw_sources
        if isinstance(source, dict)
        and isinstance(source.get("source"), str)
        and isinstance(source.get("chunk"), int)
    ]

    # Persist chat
    owner = agent_name or "ai_saathi"
    with get_db() as c:
        c.execute(
            "INSERT INTO chats(user_id,question,answer,image,tool_used,agent_name,sources,created) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (uid, message, answer, image_name, tool_used, owner,
             json.dumps(sources, ensure_ascii=False),
             datetime.now().isoformat(timespec="seconds"))
        )
    log_event(uid, f"Used {owner} agent{' [tool:' + tool_used + ']' if tool_used else ''}")

    return jsonify(
        ok=True, answer=answer, tool_used=tool_used, agent_name=owner,
        sources=sources,
        needs_confirmation=bool(result.get("needs_confirmation")),
        cancelled=bool(result.get("cancelled")),
        operation_success=(
            result.get("tool_result", {}).get("success")
            if isinstance(result.get("tool_result"), dict) else None
        ),
        refresh_section=(
            agent_name == "sales"
            and tool_used in {"record_sale", "record_manual_sale"}
            and isinstance(result.get("tool_result"), dict)
            and result["tool_result"].get("success") is True
        ),
    )


# ── Routes: image upload ──────────────────────────────────────────────────

@app.route("/api/upload", methods=["POST"])
@login_required
def upload_image():
    f = request.files.get("image")
    if not f or not f.filename:
        return jsonify(ok=False, error="Image select karein."), 400
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in {"png", "jpg", "jpeg", "webp", "gif"}:
        return jsonify(ok=False, error="PNG, JPG, WEBP ya GIF allowed hain."), 400
    name = uuid.uuid4().hex + "." + ext
    f.save(UPLOADS / name)
    log_event(session["uid"], "Uploaded an image")
    return jsonify(ok=True, name=name, url=url_for("static", filename="uploads/" + name))


# ── Routes: inventory ─────────────────────────────────────────────────────

@app.route("/inventory", methods=["GET", "POST"])
@login_required
def inventory():
    uid = session["uid"]
    agent = ORCHESTRATOR.agents["inventory"]
    if request.method == "POST":
        item = request.form.get("item", "").strip()
        try:
            qty   = int(request.form.get("quantity", "0"))
            price = float(request.form.get("price", "0"))
            purchase_price = float(request.form.get("purchase_price", "0"))
        except ValueError:
            flash("Quantity aur price valid number hone chahiye.", "error")
            return redirect(url_for("inventory"))
        with get_db() as c:
            result = agent.run(
                c, uid, "create_inventory_record",
                {"item_name": item, "quantity": qty, "price": price,
                 "purchase_price": purchase_price},
            )
        if result.get("success"):
            log_event(uid, f"Added inventory: {item}")
            flash("Stock item add ho gaya.", "success")
        else:
            flash(result.get("error", "Stock item add nahi hua."), "error")
        return redirect(url_for("inventory"))
    with get_db() as c:
        items = agent.run(c, uid, "get_inventory", {})["items"]
    inventory_stats = {
        "products": len(items),
        "units": sum(item["quantity"] for item in items),
        "retail_value": sum(item["quantity"] * item["price"] for item in items),
        "purchase_value": sum(
            item["quantity"] * item["purchase_price"]
            for item in items if item["purchase_price"] > 0
        ),
    }
    return render_template(
        "inventory.html", items=items, inventory_stats=inventory_stats,
        agent_history=get_agent_chat_history(uid, "inventory"),
    )


@app.route("/inventory/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_inventory(item_id):
    uid = session["uid"]
    try:
        qty   = int(request.form.get("quantity", "0"))
        price = float(request.form.get("price", "0"))
        purchase_price = float(request.form.get("purchase_price", "0"))
    except ValueError:
        flash("Valid number daalo.", "error")
        return redirect(url_for("inventory"))
    with get_db() as c:
        result = ORCHESTRATOR.agents["inventory"].run(
            c, uid, "update_inventory_item",
            {"item_id": item_id, "quantity": qty, "price": price,
             "purchase_price": purchase_price},
        )
    if result.get("success"):
        log_event(uid, f"Updated inventory id={item_id}")
        flash("Stock updated.", "success")
    else:
        flash(result.get("error", "Item nahi mila."), "error")
    return redirect(url_for("inventory"))


@app.route("/inventory/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_inventory(item_id):
    uid = session["uid"]
    with get_db() as c:
        result = ORCHESTRATOR.agents["inventory"].run(
            c, uid, "delete_inventory_item", {"item_id": item_id}
        )
    if result.get("success"):
        log_event(uid, f"Deleted inventory id={item_id}")
        flash("Item delete ho gaya.", "success")
    else:
        flash(result.get("error", "Item nahi mila."), "error")
    return redirect(url_for("inventory"))


# ── Routes: sales ─────────────────────────────────────────────────────────

@app.route("/sales", methods=["GET", "POST"])
@login_required
def sales():
    uid = session["uid"]
    agent = ORCHESTRATOR.agents["sales"]
    if request.method == "POST":
        desc = request.form.get("description", "").strip()
        try:
            amount = float(request.form.get("amount", "0"))
        except ValueError:
            amount = 0
        if desc and amount > 0:
            with get_db() as c:
                result = agent.run(
                    c, uid, "record_manual_sale",
                    {"description": desc, "amount": amount},
                )
            if result.get("success"):
                log_event(uid, "Recorded a sale (manual)")
                flash("Sale record save ho gaya.", "success")
            else:
                flash(result.get("error", "Sale save nahi hua."), "error")
        else:
            flash("Description aur positive amount zaroori hai.", "error")
        return redirect(url_for("sales"))
    with get_db() as c:
        ledger = agent.run(c, uid, "get_sales_ledger", {})
        rows, total, today = ledger["rows"], ledger["total"], ledger["today"]
    return render_template(
        "sales.html", rows=rows, total=total, today=today,
        profit_total=ledger["profit_total"],
        agent_history=get_agent_chat_history(uid, "sales"),
    )


@app.route("/sales/export.csv")
@login_required
def sales_export():
    with get_db() as c:
        rows = c.execute(
            "SELECT description,item_name,quantity,price_per_unit,cost_per_unit,"
            "amount,sold_on FROM sales WHERE user_id=? ORDER BY sold_on DESC,id DESC",
            (session["uid"],),
        ).fetchall()

    def safe_csv_text(value):
        text = "" if value is None else str(value)
        if text.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + text
        return text

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "Date", "Description", "Item", "Quantity",
        "Selling price per unit (INR)", "Purchase cost per unit (INR)",
        "Revenue (INR)", "Estimated profit (INR)",
    ])
    for row in rows:
        quantity = row["quantity"]
        cost = row["cost_per_unit"]
        profit = (
            round(row["amount"] - cost * quantity, 2)
            if cost is not None and quantity is not None else ""
        )
        writer.writerow([
            safe_csv_text(row["sold_on"]),
            safe_csv_text(row["description"]),
            safe_csv_text(row["item_name"]),
            quantity if quantity is not None else "",
            row["price_per_unit"] if row["price_per_unit"] else "",
            cost if cost is not None else "",
            row["amount"],
            profit,
        ])

    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = (
        'attachment; filename="vyaparmitra-sales.csv"'
    )
    response.headers["Cache-Control"] = "no-store"
    return response


# ── Routes: Udhaar (Credit) Management ───────────────────────────────────


@app.route("/udhaar")
@login_required
def udhaar():
    uid = session["uid"]
    with get_db() as c:
        summary = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "get_udhaar_section", {}
        )
    return render_template("udhaar.html",
                           customers=summary["customers"],
                           total_outstanding=summary["total_outstanding"],
                           total_credited=summary["total_credited"],
                           total_repaid=summary["total_repaid"],
                           customers_pending=summary["customers_pending"],
                           today_credited=summary["today_credited"],
                           today_repaid=summary["today_repaid"],
                           overdue_count=summary["overdue_count"],
                           now_date=date.today().isoformat(),
                           agent_history=get_agent_chat_history(uid, "udhaar"))


@app.route("/udhaar/add", methods=["POST"])
@login_required
def udhaar_add():
    uid = session["uid"]
    customer_name = request.form.get("customer_name", "").strip()
    mobile = request.form.get("mobile", "").strip() or None
    description = request.form.get("description", "").strip()
    quantity = request.form.get("quantity", "").strip() or None
    amount_raw = request.form.get("amount", "").strip()
    txn_date = request.form.get("transaction_date", "").strip() or date.today().isoformat()
    due_date = request.form.get("due_date", "").strip() or None
    notes = request.form.get("notes", "").strip() or None

    try:
        amount = float(amount_raw)
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError
    except ValueError:
        flash("Valid positive amount daalo.", "error")
        return redirect(url_for("udhaar"))

    with get_db() as c:
        result = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "add_credit_entry",
            {
                "customer_name": customer_name, "amount": amount,
                "mobile": mobile, "description": description,
                "quantity": quantity, "transaction_date": txn_date,
                "due_date": due_date, "notes": notes,
            },
        )
    if result.get("success"):
        log_event(uid, f"Added credit for {customer_name}: ₹{amount:.2f}")
        flash(
            f"✅ {customer_name} ka ₹{amount:.2f} udhaar record ho gaya. "
            f"Outstanding: ₹{result['outstanding_balance']:.2f}", "success"
        )
    else:
        flash(result.get("error", "Udhaar record nahi ho paya."), "error")
    return redirect(url_for("udhaar"))


@app.route("/udhaar/repay", methods=["POST"])
@login_required
def udhaar_repay():
    uid = session["uid"]
    customer_id = request.form.get("customer_id", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    payment_date = request.form.get("payment_date", "").strip() or date.today().isoformat()
    notes = request.form.get("notes", "").strip() or None

    if not customer_id:
        flash("Customer select karein.", "error")
        return redirect(url_for("udhaar"))
    try:
        customer_id = int(customer_id)
        amount = float(amount_raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        flash("Valid positive amount daalo.", "error")
        return redirect(url_for("udhaar"))

    with get_db() as c:
        result = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "record_repayment_for_customer",
            {"customer_id": customer_id, "amount": amount,
             "payment_date": payment_date, "notes": notes},
        )
    if not result.get("success"):
        flash(result.get("error", "Repayment record nahi ho paya."), "error")
        return redirect(url_for("udhaar"))
    log_event(uid, f"Repayment from {result['customer_name']}: ₹{amount:.2f}")
    flash(
        f"✅ {result['customer_name']} ne ₹{amount:.2f} diye. "
        f"Remaining outstanding: ₹{result['remaining_outstanding']:.2f}", "success"
    )
    return redirect(url_for("udhaar"))


@app.route("/udhaar/customer/<int:customer_id>")
@login_required
def udhaar_customer(customer_id):
    uid = session["uid"]
    with get_db() as c:
        detail = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "get_customer_detail", {"customer_id": customer_id}
        )
        if not detail.get("success"):
            flash("Customer nahi mila.", "error")
            return redirect(url_for("udhaar"))
    return render_template("udhaar_customer.html",
                           cust=detail["customer"], txns=detail["transactions"],
                           outstanding=detail["outstanding"],
                           total_credit=detail["total_credit"],
                           total_repaid=detail["total_repaid"],
                           now_date=date.today().isoformat())


@app.route("/udhaar/transaction/<int:txn_id>/void", methods=["POST"])
@login_required
def udhaar_void_transaction(txn_id):
    uid = session["uid"]
    with get_db() as c:
        result = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "void_transaction", {"transaction_id": txn_id}
        )
    if not result.get("success"):
        flash(result.get("error", "Transaction void nahi hui."), "error")
        return redirect(url_for("udhaar"))
    cust_id = result["customer_id"]
    with get_db() as c2:
        customer_result = ORCHESTRATOR.agents["udhaar"].run(
            c2, uid, "get_customer_detail", {"customer_id": cust_id}
        )
        new_bal = customer_result["outstanding"]
    log_event(uid, f"Voided transaction id={txn_id}")
    flash(f"Transaction void ho gayi. New outstanding: ₹{new_bal:.2f}", "success")
    return redirect(url_for("udhaar_customer", customer_id=cust_id))


@app.route("/udhaar/edit/<int:txn_id>", methods=["POST"])
@login_required
def udhaar_edit_transaction(txn_id):
    uid = session["uid"]
    description = request.form.get("description", "").strip() or None
    notes = request.form.get("notes", "").strip() or None
    due_date = request.form.get("due_date", "").strip() or None

    with get_db() as c:
        result = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "edit_transaction",
            {"transaction_id": txn_id, "description": description,
             "notes": notes, "due_date": due_date},
        )
    if not result.get("success"):
        flash(result.get("error", "Transaction update nahi hui."), "error")
        return redirect(url_for("udhaar"))
    log_event(uid, f"Edited credit transaction id={txn_id}")
    flash("Transaction updated.", "success")
    return redirect(url_for("udhaar_customer", customer_id=result["customer_id"]))


# ── API: udhaar search ────────────────────────────────────────────────────

@app.route("/api/udhaar/search")
@login_required
def api_udhaar_search():
    uid = session["uid"]
    q = request.args.get("q", "").strip()
    with get_db() as c:
        result = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "search_customer", {"query": q}
        )
    return jsonify(ok=True, customers=[dict(r) for r in result["customers"]])


@app.route("/api/udhaar/summary")
@login_required
def api_udhaar_summary():
    uid = session["uid"]
    with get_db() as c:
        summary = ORCHESTRATOR.agents["udhaar"].run(
            c, uid, "get_udhaar_section", {}
        )
    return jsonify(ok=True,
                   total_outstanding=summary["total_outstanding"],
                   total_credited=summary["total_credited"],
                   total_repaid=summary["total_repaid"],
                   num_customers=len(summary["customers"]),
                   today_credit=summary["today_credited"],
                   today_repaid=summary["today_repaid"])


# ── Routes: analytics API ─────────────────────────────────────────────────

@app.route("/api/analytics/summary")
@login_required
def api_analytics_summary():
    uid = session["uid"]
    with get_db() as c:
        result = ORCHESTRATOR.get_overview_summary(
            c, uid, "get_analytics_summary"
        )
        today = date.today()
        start = today - timedelta(days=6)
        end = today + timedelta(days=1)
        rows = c.execute(
            "SELECT substr(sold_on,1,10) AS sale_date,COALESCE(SUM(amount),0) AS total "
            "FROM sales WHERE user_id=? AND sold_on>=? AND sold_on<? "
            "GROUP BY substr(sold_on,1,10)",
            (uid, start.isoformat(), end.isoformat()),
        ).fetchall()
    totals_by_date = {row["sale_date"]: round(row["total"], 2) for row in rows}
    daily_sales = [
        {
            "date": (start + timedelta(days=offset)).isoformat(),
            "total": totals_by_date.get(
                (start + timedelta(days=offset)).isoformat(), 0,
            ),
        }
        for offset in range(7)
    ]
    return jsonify(
        ok=True,
        inventory=result["inventory"],
        sales=result["sales"],
        daily_sales=daily_sales,
    )


# ── Routes: backup ────────────────────────────────────────────────────────

@app.route("/api/backup", methods=["POST"])
@login_required
def api_backup():
    with get_db() as c:
        me = c.execute("SELECT role FROM users WHERE id=?", (session["uid"],)).fetchone()
        if not me or me["role"] != "admin":
            return jsonify(ok=False, error="Admin access required."), 403
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"vyaparmitra_{ts}.db"
    try:
        shutil.copy2(DB, dest)
        log_event(session["uid"], f"Database backup created: {dest.name}")
        return jsonify(ok=True, backup=dest.name)
    except Exception as e:
        logger.error("Backup failed: %s", e)
        return jsonify(ok=False, error="Backup failed."), 500


# ── Routes: profile ───────────────────────────────────────────────────────

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    uid = session["uid"]
    agent = ORCHESTRATOR.agents["profile"]
    if request.method == "POST":
        name  = request.form.get("name", "").strip()
        shop  = request.form.get("shop", "").strip()
        lang  = request.form.get("language", "hi")
        with get_db() as c:
            result = agent.run(
                c, uid, "update_profile",
                {"name": name, "shop": shop, "language": lang},
            )
        if not result.get("success"):
            flash(result.get("error", "Preferences save nahi hui."), "error")
            return redirect(url_for("profile"))
        log_event(uid, "Updated profile preferences")
        flash("Preferences save ho gayi.", "success")
        return redirect(url_for("profile"))
    with get_db() as c:
        result = agent.run(c, uid, "get_profile", {})
        user = result["profile"]
    return render_template(
        "profile.html", user=user,
        agent_history=get_agent_chat_history(uid, "profile"),
    )


# ── Routes: admin ─────────────────────────────────────────────────────────

@app.route("/admin")
@login_required
def admin():
    with get_db() as c:
        me = c.execute("SELECT role FROM users WHERE id=?", (session["uid"],)).fetchone()
        if not me or me["role"] != "admin":
            flash("Admin access authorized accounts ke liye hai.", "error")
            return redirect(url_for("dashboard"))
        users  = c.execute("SELECT id,name,shop,email,created FROM users ORDER BY id DESC").fetchall()
        events = c.execute(
            "SELECT activity.*,users.name FROM activity LEFT JOIN users ON users.id=activity.user_id "
            "ORDER BY activity.id DESC LIMIT 60"
        ).fetchall()
    return render_template("admin.html", users=users, events=events)


# ── Routes: health ────────────────────────────────────────────────────────

@app.route("/health")
def health():
    try:
        with get_db() as c:
            c.execute("SELECT 1").fetchone()
    except sqlite3.Error:
        logger.exception("Health check could not reach the application database.")
        return jsonify(status="unhealthy", database="unavailable"), 503
    return jsonify(
        status="ok",
        database="ok",
        app="VyaparMitra AI",
        version="4.0",
        rag_enabled=True,
        rag_method="local BM25 lexical retrieval",
        knowledge_passages=len(load_chunks()),
        watsonx_configured=bool(os.getenv("WATSONX_API_KEY")),
        agent_tools_available=True,
        agent_architecture="centralized_multi_agent",
        section_agents=list(ORCHESTRATOR.agents),
        multimodal=False,
    )


# ── Error handlers ────────────────────────────────────────────────────────

@app.errorhandler(413)
def too_large(_):
    return jsonify(ok=False, error="Image 8 MB se chhoti honi chahiye."), 413


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(_):
    logger.exception("500 error")
    return jsonify(ok=False, error="Server error. Please retry."), 500


# ── Init ──────────────────────────────────────────────────────────────────
init_db()

if __name__ == "__main__":
    debug = (
        APP_ENV != "production"
        and os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=debug)
