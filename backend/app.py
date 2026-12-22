"""DevOps Notes App: REST API (Flask + PostgreSQL)."""
import os
import re
import socket
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
import psycopg2
from flask import Flask, g, jsonify, request
from psycopg2.extras import RealDictCursor
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

JWT_SECRET = os.environ["JWT_SECRET"]  # stop at startup if it is missing
CATEGORIES = ("Study", "Work", "Personal", "Other")
NOTE_COLUMNS = "id, text, category, pinned, created_at"

app = Flask(__name__)


# ---------- helpers ----------
@contextmanager
def db():
    """Open a connection, commit if all went well, and always close it."""
    c = psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        dbname="appdb",
        user="appuser",
        password=os.environ.get("DB_PASS"),
        connect_timeout=3,
        cursor_factory=RealDictCursor,
    )
    try:
        with c, c.cursor() as cur:
            yield cur
    finally:
        c.close()


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text_field(name):
    value = body().get(name)
    # PostgreSQL text cannot hold the NUL character.
    return value.replace("\x00", "").strip() if isinstance(value, str) else ""


def error(message, status):
    return jsonify(error=message), status


def token_response(user, status=200):
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode({"sub": str(user["id"]), "exp": expires}, JWT_SECRET, algorithm="HS256")
    return jsonify(token=token, name=user["name"]), status


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        try:
            if scheme != "Bearer":
                raise jwt.InvalidTokenError
            g.user_id = int(jwt.decode(token, JWT_SECRET, algorithms=["HS256"])["sub"])
        except jwt.InvalidTokenError:
            return error("Please log in first", 401)
        return view(*args, **kwargs)
    return wrapper


def read_note():
    """Return (text, category, pinned, error message) from the request body."""
    text, category, pinned = text_field("text"), text_field("category") or "Study", body().get("pinned", False)
    problem = None
    if not text or len(text) > 1000:
        problem = "Write a note of 1 to 1000 characters"
    elif category not in CATEGORIES:
        problem = "Choose a valid category"
    elif not isinstance(pinned, bool):
        problem = "Pinned must be true or false"
    return text, category, pinned, problem


# ---------- health ----------
@app.get("/api/live")
def live():
    """Liveness: the process is up. Does not depend on the database."""
    return jsonify(status="ok")


@app.get("/api/health")
def health():
    """Readiness: the database answers too. Also names the serving container."""
    status = {"api": "connected", "database": "connected", "served_by": socket.gethostname()}
    try:
        with db() as cur:
            cur.execute("SELECT 1")
    except psycopg2.Error:
        status["database"] = "disconnected"
        return jsonify(status), 503
    return jsonify(status)


# ---------- accounts ----------
@app.post("/api/register")
def register():
    name, email = text_field("name"), text_field("email").lower()
    password = body().get("password")
    if not name or len(name) > 80:
        return error("Name is required (max 80 characters)", 400)
    if len(email) > 160 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return error("Enter a valid email", 400)
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return error("Password must be 8 to 128 characters", 400)
    with db() as cur:
        cur.execute(
            """INSERT INTO users(name, email, password_hash) VALUES (%s, %s, %s)
               ON CONFLICT (email) DO NOTHING RETURNING id, name""",
            (name, email, generate_password_hash(password)),
        )
        user = cur.fetchone()
    if not user:
        return error("This email is already registered", 409)
    return token_response(user, 201)


@app.post("/api/login")
def login():
    password = body().get("password")
    with db() as cur:
        cur.execute("SELECT * FROM users WHERE email = %s", (text_field("email").lower(),))
        user = cur.fetchone()
    if not user or not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
        return error("Invalid email or password", 401)
    return token_response(user)


# ---------- notes (each user sees only their own) ----------
@app.get("/api/notes")
@login_required
def list_notes():
    search = request.args.get("search", "").replace("\x00", "")
    with db() as cur:
        cur.execute(
            f"""SELECT {NOTE_COLUMNS} FROM notes
                WHERE user_id = %s AND (text ILIKE %s OR category ILIKE %s)
                ORDER BY pinned DESC, id DESC""",
            (g.user_id, f"%{search}%", f"%{search}%"),
        )
        return jsonify(cur.fetchall())


@app.post("/api/notes")
@login_required
def add_note():
    text, category, pinned, problem = read_note()
    if problem:
        return error(problem, 400)
    with db() as cur:
        cur.execute(
            f"INSERT INTO notes(user_id, text, category, pinned) VALUES (%s, %s, %s, %s) RETURNING {NOTE_COLUMNS}",
            (g.user_id, text, category, pinned),
        )
        note = cur.fetchone()
    return jsonify(note), 201


@app.put("/api/notes/<int:note_id>")
@login_required
def update_note(note_id):
    text, category, pinned, problem = read_note()
    if problem:
        return error(problem, 400)
    with db() as cur:
        cur.execute(
            f"""UPDATE notes SET text = %s, category = %s, pinned = %s
                WHERE id = %s::bigint AND user_id = %s RETURNING {NOTE_COLUMNS}""",
            (text, category, pinned, note_id, g.user_id),
        )
        note = cur.fetchone()
    return jsonify(note) if note else error("Note not found", 404)


@app.delete("/api/notes/<int:note_id>")
@login_required
def delete_note(note_id):
    with db() as cur:
        cur.execute("DELETE FROM notes WHERE id = %s::bigint AND user_id = %s", (note_id, g.user_id))
        deleted = cur.rowcount
    return ("", 204) if deleted else error("Note not found", 404)


# ---------- errors: always answer with JSON ----------
@app.errorhandler(HTTPException)
def http_error(err):
    return error(err.description, err.code)


@app.errorhandler(psycopg2.OperationalError)
def database_down(err):
    app.logger.error("Database error: %s", err)
    return error("The database is not available", 503)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
