"""SQLite database helpers."""

import sqlite3
from importlib import resources

from flask import current_app, g


def connect(path):
    """Open a connection with rows accessible by column name."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn):
    """Create the tables if they do not exist yet."""
    schema = resources.files("app").joinpath("schema.sql").read_text()
    conn.executescript(schema)
    conn.commit()


def get_db():
    """Return the database connection for the current request."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        create_schema(get_db())
