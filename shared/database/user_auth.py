
import hashlib
import hmac
import re
import secrets
import sqlite3
import uuid

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from database.workout_repository import DB_PATH


# 密碼雜湊設定
ITERATIONS = 600_000
SALT_BYTES = 16


def _database_path(db_path):
    """取得資料庫位置，並確認檔案存在。"""
    path = Path(db_path) if db_path is not None else DB_PATH

    if not path.is_file():
        raise FileNotFoundError(f"資料庫不存在：{path}")

    return path


def _hash_password(password):
    """使用 PBKDF2-SHA256 與隨機鹽值保護密碼。"""
    salt = secrets.token_bytes(SALT_BYTES)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )

    return (
        f"pbkdf2_sha256${ITERATIONS}$"
        f"{salt.hex()}${digest.hex()}"
    )


def _verify_password(password, stored_hash):
    """驗證密碼是否與資料庫雜湊相符。"""
    try:
        algorithm, count, salt_hex, digest_hex = (
            stored_hash.split("$")
        )

        if algorithm != "pbkdf2_sha256":
            return False

        iterations = int(count)

        if not 100_000 <= iterations <= 2_000_000:
            return False

        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations
        )

        return hmac.compare_digest(actual, expected)

    except (ValueError, AttributeError, TypeError):
        return False


def register_user(username, password, db_path=None):
    """註冊新使用者，成功後回傳 user_id。"""

    path = _database_path(db_path)

    if not isinstance(username, str):
        raise ValueError("帳號必須是文字")

    username = username.strip().lower()

    if not re.fullmatch(r"[a-z0-9_]{4,30}", username):
        raise ValueError(
            "帳號須為 4～30 個英文字母、數字或底線"
        )

    if not isinstance(password, str):
        raise ValueError("密碼必須是文字")

    if not 12 <= len(password) <= 1024:
        raise ValueError("密碼長度須介於 12～1024 個字元")

    user_id = uuid.uuid4().hex
    password_hash = _hash_password(password)
    created_at = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        try:
            with conn:
                conn.execute("""
                    INSERT INTO users (
                        user_id,
                        username,
                        password_hash,
                        created_at
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    user_id,
                    username,
                    password_hash,
                    created_at
                ))

        except sqlite3.IntegrityError as exc:
            existing = conn.execute("""
                SELECT 1 FROM users WHERE username = ?
            """, (username,)).fetchone()

            if existing:
                raise ValueError("此帳號已被註冊") from exc

            raise

    return user_id


def authenticate_user(username, password, db_path=None):
    """
    驗證使用者帳號密碼。

    成功：回傳 user_id
    失敗：回傳 None
    """

    path = _database_path(db_path)

    if not isinstance(username, str):
        return None

    if not isinstance(password, str):
        return None

    username = username.strip().lower()

    with closing(sqlite3.connect(path)) as conn:
        row = conn.execute("""
            SELECT user_id, password_hash
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if row is None or not row[1]:
        return None

    if _verify_password(password, row[1]):
        return row[0]

    return None
