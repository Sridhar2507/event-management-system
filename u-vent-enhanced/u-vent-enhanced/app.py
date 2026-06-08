from functools import wraps
from typing import Dict

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from models import (
    create_event,
    create_user,
    delete_event,
    get_event,
    get_event_registrations,
    get_user_by_email,
    get_user_by_id,
    get_user_registrations,
    init_db,
    list_events,
    register_user_for_event,
    seed_default_data,
    update_event,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = "uvent-dev-secret-key"


# ------------------------------------------------------------
# App bootstrap
# ------------------------------------------------------------
def bootstrap_database() -> None:
    """Initialize tables and create a demo admin account plus sample events."""
    init_db()
    seed_default_data(generate_password_hash("admin123"))


bootstrap_database()


# ------------------------------------------------------------
# Authentication helpers
# ------------------------------------------------------------
def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_user_by_id(user_id)


@app.context_processor
def inject_user_context() -> Dict[str, object]:
    return {"current_user": current_user()}


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped_view


def admin_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        user = current_user()
        if not user or not user.get("is_admin"):
            flash("Admin access is required for this page.", "danger")
            return redirect(url_for("index"))
        return view_func(*args, **kwargs)

    return wrapped_view


# ------------------------------------------------------------
# Utility helpers
# ------------------------------------------------------------
def parse_event_form(form_data) -> Dict[str, object]:
    """Normalize incoming event form fields for add/edit admin pages."""
    max_participants = form_data.get("max_participants", "").strip()
    return {
        "title": form_data.get("title", ""),
        "description": form_data.get("description", ""),
        "category": form_data.get("category", ""),
        "event_type": form_data.get("event_type", ""),
        "date": form_data.get("date", ""),
        "time": form_data.get("time", ""),
        "venue": form_data.get("venue", ""),
        "rules": form_data.get("rules", ""),
        "prizes": form_data.get("prizes", ""),
        "max_participants": int(max_participants) if max_participants else None,
        "registration_deadline": form_data.get("registration_deadline", ""),
    }


def validate_event_payload(payload: Dict[str, object]) -> str:
    required_fields = ["title", "description", "category", "event_type", "date", "time", "venue"]
    missing = [field for field in required_fields if not payload.get(field)]
    if missing:
        return "Please fill in all required event fields."
    return ""


# ------------------------------------------------------------
# Public pages
# ------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/events")
def events_page():
    return render_template("events.html")


@app.route("/events/<int:event_id>")
def event_detail(event_id: int):
    event = get_event(event_id)
    if not event:
        flash("Event not found.", "danger")
        return redirect(url_for("events_page"))

    user = current_user()
    already_registered = False
    if user:
        registrations = get_user_registrations(user["id"])
        already_registered = any(item["id"] == event_id for item in registrations)

    return render_template(
        "event_detail.html",
        event=event,
        already_registered=already_registered,
    )


# ------------------------------------------------------------
# Authentication routes
# ------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        department = request.form.get("department", "").strip()
        contact = request.form.get("contact", "").strip()

        if not name or not email or not password:
            flash("Name, email, and password are required.", "danger")
            return render_template("register.html")

        if get_user_by_email(email):
            flash("An account with this email already exists.", "warning")
            return render_template("register.html")

        user_id = create_user(
            email=email,
            password_hash=generate_password_hash(password),
            name=name,
            department=department,
            contact=contact,
        )
        session["user_id"] = user_id
        flash("Account created successfully.", "success")
        return redirect(url_for("profile"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_user_by_email(email)

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        session["user_id"] = user["id"]
        flash("Welcome back to U-Vent.", "success")
        next_page = request.args.get("next")
        return redirect(next_page or url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/profile")
@login_required
def profile():
    user = current_user()
    registrations = get_user_registrations(user["id"])
    return render_template("profile.html", registrations=registrations)


# ------------------------------------------------------------
# Event registration routes
# ------------------------------------------------------------
@app.route("/events/<int:event_id>/register", methods=["POST"])
@login_required
def register_for_event(event_id: int):
    result = register_user_for_event(current_user()["id"], event_id)
    flash(result["message"], "success" if result["success"] else "warning")
    return redirect(url_for("event_detail", event_id=event_id))


@app.route("/api/events/<int:event_id>/register", methods=["POST"])
def register_for_event_api(event_id: int):
    user = current_user()
    if not user:
        return (
            jsonify(
                {
                    "success": False,
                    "message": "Please log in first.",
                    "redirect": url_for("login"),
                }
            ),
            401,
        )

    result = register_user_for_event(user["id"], event_id)
    return jsonify(result), (200 if result["success"] else 400)


# ------------------------------------------------------------
# JSON APIs used by frontend fetch
# ------------------------------------------------------------
@app.route("/api/events")
def api_events():
    filters = {
        "search": request.args.get("search", ""),
        "category": request.args.get("category", ""),
        "date": request.args.get("date", ""),
        "event_type": request.args.get("event_type", ""),
    }
    events = list_events(filters)
    return jsonify(events)


@app.route("/api/events/<int:event_id>")
def api_event_detail(event_id: int):
    event = get_event(event_id)
    if not event:
        return jsonify({"message": "Event not found."}), 404
    return jsonify(event)


# ------------------------------------------------------------
# Admin routes
# ------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_home():
    return redirect(url_for("admin_events"))


@app.route("/admin/events")
@admin_required
def admin_events():
    events = list_events()
    return render_template("admin_events.html", events=events)


@app.route("/admin/events/add", methods=["GET", "POST"])
@admin_required
def admin_add_event():
    if request.method == "POST":
        payload = parse_event_form(request.form)
        validation_message = validate_event_payload(payload)
        if validation_message:
            flash(validation_message, "danger")
            return render_template("admin_add_event.html", event=payload, form_mode="add")

        create_event(payload, created_by=current_user()["id"])
        flash("Event added successfully.", "success")
        return redirect(url_for("admin_events"))

    return render_template("admin_add_event.html", event=None, form_mode="add")


@app.route("/admin/events/<int:event_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_event(event_id: int):
    event = get_event(event_id)
    if not event:
        flash("Event not found.", "danger")
        return redirect(url_for("admin_events"))

    if request.method == "POST":
        payload = parse_event_form(request.form)
        validation_message = validate_event_payload(payload)
        if validation_message:
            flash(validation_message, "danger")
            payload["id"] = event_id
            return render_template("admin_add_event.html", event=payload, form_mode="edit")

        update_event(event_id, payload)
        flash("Event updated successfully.", "success")
        return redirect(url_for("admin_events"))

    return render_template("admin_add_event.html", event=event, form_mode="edit")


@app.route("/admin/events/<int:event_id>/delete", methods=["POST"])
@admin_required
def admin_delete_event(event_id: int):
    delete_event(event_id)
    flash("Event deleted successfully.", "info")
    return redirect(url_for("admin_events"))


@app.route("/admin/events/<int:event_id>/registrations")
@admin_required
def admin_event_registrations(event_id: int):
    event = get_event(event_id)
    if not event:
        flash("Event not found.", "danger")
        return redirect(url_for("admin_events"))

    registrations = get_event_registrations(event_id)
    return render_template(
        "admin_event_registrations.html",
        event=event,
        registrations=registrations,
    )


if __name__ == "__main__":
    app.run(debug=True)
