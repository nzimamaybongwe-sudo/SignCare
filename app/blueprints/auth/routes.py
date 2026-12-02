from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models import User, AuditLog

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        if not user.is_active:
            flash("Your account is deactivated. Contact facility administration.", "danger")
            return render_template("auth/login.html")

        user.last_login = datetime.utcnow()
        db.session.add(
            AuditLog(
                user_id=user.id,
                action="LOGIN",
                description=f"User {user.email} logged in.",
                ip_address=request.remote_addr,
            )
        )
        db.session.commit()
        login_user(user)
        next_page = request.args.get("next")
        return redirect(next_page or url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    db.session.add(
        AuditLog(
            user_id=current_user.id,
            action="LOGOUT",
            description=f"User {current_user.email} logged out.",
            ip_address=request.remote_addr,
        )
    )
    db.session.commit()
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
