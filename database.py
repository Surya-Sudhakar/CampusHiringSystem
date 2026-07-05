import os
from contextlib import contextmanager

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error


load_dotenv()


class DatabaseConfigError(RuntimeError):
    pass


def get_db_config():
    required = ["MYSQL_HOST", "MYSQL_USER", "MYSQL_DATABASE"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise DatabaseConfigError(
            "Missing database environment variable(s): " + ", ".join(missing)
        )

    try:
        port = int(os.getenv("MYSQL_PORT", "3306"))
    except ValueError as exc:
        raise DatabaseConfigError("MYSQL_PORT must be a number.") from exc

    return {
        "host": os.getenv("MYSQL_HOST"),
        "port": port,
        "user": os.getenv("MYSQL_USER"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE"),
    }


def get_connection():
    try:
        return mysql.connector.connect(**get_db_config())
    except DatabaseConfigError:
        raise
    except Error as exc:
        raise DatabaseConfigError(
            "Unable to connect to MySQL. Check that MySQL is running and your .env values are correct."
        ) from exc


@contextmanager
def db_cursor(dictionary=True):
    connection = get_connection()
    cursor = connection.cursor(dictionary=dictionary)
    try:
        yield connection, cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
