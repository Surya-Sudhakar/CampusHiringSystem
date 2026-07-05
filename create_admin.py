import getpass
import os

from werkzeug.security import generate_password_hash

from database import db_cursor


def main():
    username = os.getenv("ADMIN_USERNAME") or input("Admin username: ").strip()
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if not username or not password:
        raise SystemExit("Username and password are required.")

    password_hash = generate_password_hash(password)
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            INSERT INTO admins (username, password_hash)
            VALUES (%s, %s)
            AS new
            ON DUPLICATE KEY UPDATE password_hash=new.password_hash
            """,
            (username, password_hash),
        )
    print(f"Admin account '{username}' created or updated.")


if __name__ == "__main__":
    main()
