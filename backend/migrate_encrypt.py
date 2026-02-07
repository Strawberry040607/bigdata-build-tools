"""
One-time migration: encrypt existing plaintext passwords and private keys.

Usage:
    cd backend
    python migrate_encrypt.py

Idempotent: already-encrypted values are detected and skipped.
"""
import sqlite3
import os
import sys

# Ensure the backend package is importable
sys.path.insert(0, os.path.dirname(__file__))

from app.core.security import encrypt_value, is_encrypted


def migrate():
    db_path = os.path.join(os.path.dirname(__file__), "deployer.db")
    if not os.path.exists(db_path):
        print(f"Database not found: {db_path}")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT id, password, private_key FROM hosts")
    rows = cursor.fetchall()

    updated = 0
    for host_id, password, private_key in rows:
        new_password = password
        new_private_key = private_key

        if password and not is_encrypted(password):
            new_password = encrypt_value(password)

        if private_key and not is_encrypted(private_key):
            new_private_key = encrypt_value(private_key)

        if new_password != password or new_private_key != private_key:
            cursor.execute(
                "UPDATE hosts SET password = ?, private_key = ? WHERE id = ?",
                (new_password, new_private_key, host_id),
            )
            updated += 1
            print(f"  Encrypted host #{host_id}")

    conn.commit()
    conn.close()
    print(f"Done. Encrypted {updated}/{len(rows)} hosts.")


if __name__ == "__main__":
    migrate()
