"""Web pages: register, login, dashboard, deposit, transfer and history."""

from functools import wraps

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import fees, services
from .db import get_db
from .errors import AccountLockedError, AuthError, MomoError

bp = Blueprint("momo", __name__)


def login_required(view):
    @wraps(view)
    def wrapped(**kwargs):
        if g.account is None:
            flash("Please log in first.", "error")
            return redirect(url_for("momo.login"))
        return view(**kwargs)

    return wrapped


@bp.before_app_request
def load_account():
    account_id = session.get("account_id")
    g.account = None
    if account_id is not None:
        try:
            g.account = services.get_account(get_db(), account_id)
        except MomoError:
            session.clear()


@bp.route("/")
def index():
    return redirect(url_for("momo.dashboard" if g.account else "momo.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        form = request.form
        try:
            services.register_account(
                get_db(), form.get("name"), form.get("phone"),
                form.get("pin"), form.get("pin_confirm"),
            )
        except MomoError as exc:
            flash(str(exc), "error")
            # Keep what the user typed (except the PINs) so they can fix it.
            return render_template("register.html", form=form), 400
        flash("Account created. You can now log in.", "success")
        return redirect(url_for("momo.login"))
    return render_template("register.html", form={})


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            account = services.authenticate(
                get_db(), request.form.get("phone"), request.form.get("pin")
            )
        except (AuthError, AccountLockedError) as exc:
            flash(str(exc), "error")
            return render_template("login.html", form=request.form), 401
        session.clear()
        session["account_id"] = account["id"]
        return redirect(url_for("momo.dashboard"))
    return render_template("login.html", form={})


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("momo.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    sent = services.sent_today(get_db(), g.account["id"])
    return render_template(
        "dashboard.html",
        sent_today=sent,
        remaining_today=fees.DAILY_SEND_LIMIT - sent,
    )


@bp.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit():
    if request.method == "POST":
        try:
            balance = services.deposit(get_db(), g.account["id"], request.form.get("amount"))
        except MomoError as exc:
            flash(str(exc), "error")
            return render_template("deposit.html", form=request.form), 400
        flash(f"Deposit successful. New balance: {balance:,} FCFA.", "success")
        return redirect(url_for("momo.dashboard"))
    return render_template("deposit.html", form={})


@bp.route("/transfer", methods=["GET", "POST"])
@login_required
def transfer():
    """Step 1 of the transfer journey: enter the recipient and amount."""
    if request.method == "POST":
        try:
            quote = services.quote_transfer(
                get_db(), g.account["id"],
                request.form.get("recipient"), request.form.get("amount"),
            )
        except MomoError as exc:
            flash(str(exc), "error")
            return render_template("transfer.html", form=request.form), 400
        session["pending_transfer"] = {
            "recipient": quote["recipient_phone"],
            "amount": quote["amount"],
        }
        return redirect(url_for("momo.confirm_transfer"))
    return render_template("transfer.html", form={})


@bp.route("/transfer/confirm", methods=["GET", "POST"])
@login_required
def confirm_transfer():
    """Step 2: review the fee and total, then confirm with the PIN."""
    pending = session.get("pending_transfer")
    if not pending:
        flash("Start a transfer first.", "error")
        return redirect(url_for("momo.transfer"))

    db = get_db()
    if request.method == "POST":
        try:
            receipt = services.execute_transfer(
                db, g.account["id"], pending["recipient"], pending["amount"],
                request.form.get("pin"),
            )
        except AccountLockedError as exc:
            session.clear()
            flash(str(exc), "error")
            return redirect(url_for("momo.login"))
        except MomoError as exc:
            flash(str(exc), "error")
            status = 401 if isinstance(exc, AuthError) else 400
            try:
                quote = services.quote_transfer(
                    db, g.account["id"], pending["recipient"], pending["amount"]
                )
            except MomoError:
                session.pop("pending_transfer", None)
                return redirect(url_for("momo.transfer"))
            return render_template("confirm.html", quote=quote), status
        session.pop("pending_transfer", None)
        return render_template("receipt.html", receipt=receipt)

    try:
        quote = services.quote_transfer(db, g.account["id"], pending["recipient"],
                                        pending["amount"])
    except MomoError as exc:
        session.pop("pending_transfer", None)
        flash(str(exc), "error")
        return redirect(url_for("momo.transfer"))
    return render_template("confirm.html", quote=quote)


@bp.route("/transfer/cancel", methods=["POST"])
@login_required
def cancel_transfer():
    session.pop("pending_transfer", None)
    flash("Transfer cancelled. No money was sent.", "success")
    return redirect(url_for("momo.dashboard"))


@bp.route("/history")
@login_required
def history():
    return render_template("history.html", items=services.history(get_db(), g.account["id"]))
