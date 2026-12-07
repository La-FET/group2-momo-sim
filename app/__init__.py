"""MoMo Sim: a simulated mobile money web application.

No real money moves. Accounts, balances and transactions live in a local
SQLite database.
"""

import os

from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("MOMO_SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "momo.sqlite3"),
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(os.path.dirname(app.config["DATABASE"]) or ".", exist_ok=True)

    from . import db, routes

    db.init_app(app)
    app.register_blueprint(routes.bp)
    app.jinja_env.filters["fcfa"] = lambda value: f"{value:,} FCFA"
    return app
