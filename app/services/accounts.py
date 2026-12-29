"""Customer profiles and admin authentication (salted PBKDF2 hashes only)."""
import hashlib
import hmac
import os
import sqlite3
import time
from datetime import datetime

from app.services import validation as check
from app.services.validation import CafeError

ROUNDS = 240_000


def hash_password(password):
    salt = os.urandom(16)
    return f"{salt.hex()}${hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ROUNDS).hex()}"


def matches(password, stored):
    salt, digest = stored.split("$")
    attempt = hashlib.pbkdf2_hmac("sha256", str(password).encode(), bytes.fromhex(salt), ROUNDS).hex()
    return hmac.compare_digest(attempt, digest)


class Accounts:
    MAX_TRIES, LOCK_SECONDS = 5, 30

    def __init__(self, db, clock=datetime.now):
        self.db, self.clock = db, clock
        self.failures, self.locked_until = {}, {}

    # ---- brute-force protection, used by both sign-in forms ----
    def _verify(self, who, password, row, message):
        if time.monotonic() < self.locked_until.get(who, 0):
            wait = int(self.locked_until[who] - time.monotonic()) + 1
            raise CafeError(f"Too many attempts. Please try again in {wait} seconds.")
        if row and matches(password, row["password_hash"]):
            self.failures.pop(who, None)
            return row
        self.failures[who] = self.failures.get(who, 0) + 1
        if self.failures[who] >= self.MAX_TRIES:
            self.locked_until[who] = time.monotonic() + self.LOCK_SECONDS
            self.failures[who] = 0
        raise CafeError(message)

    # ---- admin ----
    def admin_exists(self):
        return bool(self.db.value("SELECT COUNT(*) FROM admins"))

    def create_first_admin(self, username, password, repeat):
        username = check.name(username)
        check.password(password)
        if password != repeat:
            raise CafeError("The two passwords don't match.")
        with self.db.transaction():
            if self.admin_exists():
                raise CafeError("An admin account already exists. Please sign in.")
            self.db.run("INSERT INTO admins (username,password_hash,created_at) VALUES (?,?,?)",
                        username, hash_password(password), self.clock().isoformat(timespec="seconds"))
        return username

    def admin_login(self, username, password):
        row = self.db.one("SELECT * FROM admins WHERE username=?", str(username).strip())
        return self._verify("admin", password, row, "Wrong username or password.")["username"]

    # ---- customers ----
    def register(self, name, phone, email, password):
        values = check.name(name), check.phone(phone), check.email(email), hash_password(check.password(password))
        try:
            new_id = self.db.run("INSERT INTO customers (name,phone,email,password_hash,created_at) VALUES (?,?,?,?,?)",
                                 *values, self.clock().isoformat(timespec="seconds"))
        except sqlite3.IntegrityError:
            raise CafeError("A profile with this phone number already exists. Please sign in.") from None
        return self.customer(new_id)

    def login(self, phone, password):
        phone = check.phone(phone)
        row = self.db.one("SELECT * FROM customers WHERE phone=?", phone)
        return self.customer(self._verify(phone, password, row, "Wrong phone number or password.")["id"])

    def customer(self, customer_id):
        return self.db.one("SELECT id,name,phone,email,created_at FROM customers WHERE id=?", customer_id)

    def update_profile(self, customer_id, name, email):
        self.db.run("UPDATE customers SET name=?, email=? WHERE id=?", check.name(name), check.email(email), customer_id)
        return self.customer(customer_id)
