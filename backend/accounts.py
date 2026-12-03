"""Local accounts and expiring browser sessions."""

import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator


COOKIE = "health_nova_session"
SESSION_SECONDS = 8 * 60 * 60
DB_PATH = Path(os.getenv("HEALTH_NOVA_DB", Path(__file__).parent / "instance" / "accounts.sqlite3"))
EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+")


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        if isinstance(value, str):
            return value.strip().casefold()
        return value

    @field_validator("email")
    @classmethod
    def check_email(cls, value):
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


class Signup(Credentials):
    password: str = Field(min_length=12, max_length=128)


@contextmanager
def connect():
    db = sqlite3.connect(DB_PATH)
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash BLOB PRIMARY KEY,
                email TEXT NOT NULL REFERENCES users(email),
                expires_at INTEGER NOT NULL
            );
        """)


def password_hash(password, salt):
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024 * 1024
    )


def create_user(details):
    salt = secrets.token_bytes(16)
    digest = password_hash(details.password, salt)
    try:
        with connect() as db:
            db.execute("INSERT INTO users VALUES (?, ?, ?)", (details.email, salt, digest))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "An account with this email already exists.") from exc


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).digest()


def create_session(details, previous_token=None):
    with connect() as db:
        row = db.execute(
            "SELECT salt, password_hash FROM users WHERE email = ?", (details.email,)
        ).fetchone()

    salt, expected = row if row else (bytes(16), bytes(64))
    matches = secrets.compare_digest(password_hash(details.password, salt), expected)
    if not row or not matches:
        raise HTTPException(401, "Email or password is incorrect.")

    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        if previous_token:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(previous_token),))
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)",
            (token_hash(token), details.email, now + SESSION_SECONDS),
        )
    return token


def current_email(token):
    if token:
        with connect() as db:
            row = db.execute(
                "SELECT email FROM sessions WHERE token_hash = ? AND expires_at > ?",
                (token_hash(token), int(time.time())),
            ).fetchone()
        if row:
            return row[0]
    return None


def session_email(token):
    email = current_email(token)
    if email:
        return email
    raise HTTPException(401, "Please log in first.")


def revoke_session(token):
    if token:
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
