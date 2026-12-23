import csv
import io
import os
import re
import secrets
import uuid
from functools import wraps

from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

import database as db

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
PHONE_REGEX = re.compile(r"^\+?[\d\s\-()]{7,20}$")
INDIAN_MOBILE_REGEX = re.compile(r"^(?:\+91|91|0)?[6-9]\d{9}$")
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)

    default_db = os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "contacts.db"))
    default_uploads = os.environ.get("UPLOAD_FOLDER", os.path.join(app.root_path, "uploads"))

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-in-production-contact-mgr"),
        DATABASE_PATH=default_db,
        UPLOAD_FOLDER=default_uploads,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB max upload
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=True,
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_db(app.config["DATABASE_PATH"])

    def get_csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return session["csrf_token"]

    def validate_csrf():
        if not app.config.get("CSRF_ENABLED", True):
            return True
        token = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token")
            or (request.get_json(silent=True) or {}).get("csrf_token")
        )
        session_token = session.get("csrf_token")
        return bool(token and session_token and secrets.compare_digest(str(token), str(session_token)))

    def csrf_protected(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not validate_csrf():
                if wants_json():
                    return jsonify({"ok": False, "error": "Invalid or missing CSRF token."}), 400
                flash("Security check failed. Please refresh the page and try again.", "error")
                return redirect(request.referrer or url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper

    def wants_json():
        return (
            request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or "application/json" in (request.headers.get("Accept") or "")
            or request.is_json
        )

    def allowed_file(filename):
        return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

    def save_avatar(file_storage):
        if not file_storage or not file_storage.filename:
            return None, None
        filename = secure_filename(file_storage.filename)
        if not allowed_file(filename):
            return None, "Invalid image format. Allowed: PNG, JPG, JPEG, GIF, WEBP."
        ext = filename.rsplit(".", 1)[1].lower()
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        dest = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
        file_storage.save(dest)
        return unique_name, None

    def normalize_and_validate_phone(raw_phone):
        phone = (raw_phone or "").strip()
        if not phone:
            return None, "Phone number is required."
        digits_only = re.sub(r"[\s\-()]", "", phone)
        if not re.match(r"^\+?\d+$", digits_only):
            return None, "Phone number contains invalid characters."
        raw_digits = digits_only.lstrip("+")
        if len(raw_digits) < 7 or len(raw_digits) > 15:
            return None, "Phone number must be between 7 and 15 digits (10 digits for Indian mobile)."
        # If 10 digits, verify it looks like a valid Indian mobile number or general 10-digit
        if len(raw_digits) == 10 and not INDIAN_MOBILE_REGEX.match(digits_only):
            return None, "Enter a valid 10-digit Indian mobile number (starting with 6-9) or include a country code."
        if digits_only.startswith("+91") and len(raw_digits) == 12 and not INDIAN_MOBILE_REGEX.match(digits_only):
            return None, "Enter a valid Indian mobile number after +91 (10 digits starting with 6-9)."
        return digits_only, None

    def validate_email(raw_email):
        email = (raw_email or "").strip()
        if not email:
            return "", None
        if not EMAIL_REGEX.match(email):
            return None, "Please enter a valid email address."
        return email, None

    def validate_contact_payload(data, db_path, exclude_id=None):
        errors = []
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            errors.append("Full name is required.")
        elif len(full_name) < 2:
            errors.append("Full name must be at least 2 characters.")
        elif len(full_name) > 100:
            errors.append("Full name must be 100 characters or fewer.")

        phone, phone_err = normalize_and_validate_phone(data.get("phone"))
        if phone_err:
            errors.append(phone_err)

        email, email_err = validate_email(data.get("email"))
        if email_err:
            errors.append(email_err)

        category = (data.get("category") or "Other").strip()
        if category not in db.CATEGORIES:
            category = "Other"

        if not errors:
            dup = db.find_duplicate(db_path, phone, email, exclude_id=exclude_id)
            if dup:
                errors.append(f"A contact with this phone number or email already exists ({dup['full_name']}).")

        cleaned = {
            "full_name": full_name,
            "phone": phone or "",
            "email": email or "",
            "category": category,
            "address": (data.get("address") or "").strip()[:300],
            "company": (data.get("company") or "").strip()[:120],
            "job_title": (data.get("job_title") or "").strip()[:120],
            "notes": (data.get("notes") or "").strip()[:1000],
            "is_favourite": str(data.get("is_favourite", "")).lower() in ("1", "true", "on", "yes"),
        }
        return cleaned, errors

    def get_initials(name):
        parts = [p for p in (name or "").strip().split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][0].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @app.context_processor
    def inject_globals():
        stats = db.get_statistics(app.config["DATABASE_PATH"])
        return {
            "csrf_token": get_csrf_token,
            "categories": db.CATEGORIES,
            "category_colors": db.CATEGORY_COLORS,
            "global_stats": stats,
            "get_initials": get_initials,
        }

    # --- Page Routes ---

    @app.route("/")
    def dashboard():
        db_path = app.config["DATABASE_PATH"]
        stats = db.get_statistics(db_path)
        recent_contacts = db.fetch_contacts(db_path, sort="recent")[:6]
        favourite_contacts = db.fetch_contacts(db_path, favourites_only=True, sort="az")[:6]
        return render_template(
            "dashboard.html",
            page_title="Dashboard",
            active_nav="dashboard",
            stats=stats,
            recent_contacts=recent_contacts,
            favourite_contacts=favourite_contacts,
        )

    @app.route("/contacts")
    def contacts_list():
        db_path = app.config["DATABASE_PATH"]
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "recent")
        fav_only = request.args.get("favourites", "").lower() in ("1", "true", "yes")
        contacts = db.fetch_contacts(db_path, favourites_only=fav_only, search=search or None, sort=sort)
        return render_template(
            "contacts.html",
            page_title="Favourite Contacts" if fav_only else "All Contacts",
            active_nav="favourites" if fav_only else "contacts",
            contacts=contacts,
            search=search,
            sort=sort,
            fav_only=fav_only,
        )

    @app.route("/favourites")
    def favourites_page():
        db_path = app.config["DATABASE_PATH"]
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "az")
        contacts = db.fetch_contacts(db_path, favourites_only=True, search=search or None, sort=sort)
        return render_template(
            "contacts.html",
            page_title="Favourite Contacts",
            active_nav="favourites",
            contacts=contacts,
            search=search,
            sort=sort,
            fav_only=True,
        )

    @app.route("/contacts/category/<category>")
    def category_page(category):
        matched = next((c for c in db.CATEGORIES if c.lower() == category.lower()), None)
        if not matched:
            abort(404)
        db_path = app.config["DATABASE_PATH"]
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "az")
        contacts = db.fetch_contacts(db_path, category=matched, search=search or None, sort=sort)
        return render_template(
            "category.html",
            page_title=f"{matched} Contacts",
            active_nav=matched.lower(),
            category=matched,
            contacts=contacts,
            search=search,
            sort=sort,
        )

    @app.route("/contacts/<int:contact_id>")
    def contact_details(contact_id):
        contact = db.get_contact_by_id(app.config["DATABASE_PATH"], contact_id)
        if not contact:
            abort(404)
        return render_template(
            "contact_details.html",
            page_title=contact["full_name"],
            active_nav="contacts",
            contact=contact,
        )

    @app.route("/settings")
    def settings_page():
        stats = db.get_statistics(app.config["DATABASE_PATH"])
        return render_template(
            "settings.html",
            page_title="Settings",
            active_nav="settings",
            stats=stats,
        )

    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    # --- CRUD Routes ---

    @app.route("/contacts/add", methods=["POST"])
    @csrf_protected
    def add_contact():
        db_path = app.config["DATABASE_PATH"]
        data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
        cleaned, errors = validate_contact_payload(data, db_path)

        avatar_name = ""
        if "avatar" in request.files:
            saved_name, upload_err = save_avatar(request.files["avatar"])
            if upload_err:
                errors.append(upload_err)
            elif saved_name:
                avatar_name = saved_name

        if errors:
            if wants_json():
                return jsonify({"ok": False, "errors": errors, "error": errors[0]}), 400
            for err in errors:
                flash(err, "error")
            return redirect(request.referrer or url_for("contacts_list"))

        cleaned["avatar"] = avatar_name
        new_id = db.insert_contact(db_path, cleaned)
        contact = db.get_contact_by_id(db_path, new_id)

        if wants_json():
            return jsonify({
                "ok": True,
                "message": "Contact added successfully.",
                "contact": contact,
                "statistics": db.get_statistics(db_path),
            }), 201

        flash(f"Contact '{cleaned['full_name']}' added successfully!", "success")
        return redirect(request.referrer or url_for("contacts_list"))

    @app.route("/contacts/update/<int:contact_id>", methods=["POST"])
    @csrf_protected
    def update_contact_route(contact_id):
        db_path = app.config["DATABASE_PATH"]
        existing = db.get_contact_by_id(db_path, contact_id)
        if not existing:
            if wants_json():
                return jsonify({"ok": False, "error": "Contact not found."}), 404
            abort(404)

        data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
        cleaned, errors = validate_contact_payload(data, db_path, exclude_id=contact_id)

        avatar_name = existing.get("avatar") or ""
        if "avatar" in request.files and request.files["avatar"].filename:
            saved_name, upload_err = save_avatar(request.files["avatar"])
            if upload_err:
                errors.append(upload_err)
            elif saved_name:
                avatar_name = saved_name

        if errors:
            if wants_json():
                return jsonify({"ok": False, "errors": errors, "error": errors[0]}), 400
            for err in errors:
                flash(err, "error")
            return redirect(request.referrer or url_for("contact_details", contact_id=contact_id))

        cleaned["avatar"] = avatar_name
        db.update_contact(db_path, contact_id, cleaned)
        updated = db.get_contact_by_id(db_path, contact_id)

        if wants_json():
            return jsonify({
                "ok": True,
                "message": "Contact updated successfully.",
                "contact": updated,
                "statistics": db.get_statistics(db_path),
            })

        flash(f"Contact '{cleaned['full_name']}' updated successfully!", "success")
        return redirect(request.referrer or url_for("contact_details", contact_id=contact_id))

    @app.route("/contacts/delete/<int:contact_id>", methods=["POST"])
    @csrf_protected
    def delete_contact_route(contact_id):
        db_path = app.config["DATABASE_PATH"]
        existing = db.get_contact_by_id(db_path, contact_id)
        if not existing:
            if wants_json():
                return jsonify({"ok": False, "error": "Contact not found."}), 404
            abort(404)

        db.delete_contact(db_path, contact_id)

        if wants_json():
            return jsonify({
                "ok": True,
                "message": "Contact deleted successfully.",
                "statistics": db.get_statistics(db_path),
            })

        flash(f"Contact '{existing['full_name']}' deleted.", "success")
        return redirect(url_for("contacts_list"))

    @app.route("/contacts/favourite/<int:contact_id>", methods=["POST"])
    @csrf_protected
    def toggle_favourite_route(contact_id):
        db_path = app.config["DATABASE_PATH"]
        new_state = db.toggle_favourite(db_path, contact_id)
        if new_state is None:
            if wants_json():
                return jsonify({"ok": False, "error": "Contact not found."}), 404
            abort(404)

        if wants_json():
            return jsonify({
                "ok": True,
                "is_favourite": new_state,
                "statistics": db.get_statistics(db_path),
            })

        flash("Added to favourites." if new_state else "Removed from favourites.", "success")
        return redirect(request.referrer or url_for("contacts_list"))

    # --- API Routes ---

    @app.route("/api/contacts")
    def api_contacts():
        category = request.args.get("category")
        sort = request.args.get("sort", "recent")
        fav_only = request.args.get("favourites", "").lower() in ("1", "true", "yes")
        search = request.args.get("search", "").strip() or None
        contacts = db.fetch_contacts(
            app.config["DATABASE_PATH"],
            category=category,
            favourites_only=fav_only,
            search=search,
            sort=sort,
        )
        return jsonify({"ok": True, "count": len(contacts), "contacts": contacts})

    @app.route("/api/search")
    def api_search():
        q = request.args.get("q", "").strip()
        category = request.args.get("category") or None
        fav_only = request.args.get("favourites", "").lower() in ("1", "true", "yes")
        sort = request.args.get("sort", "recent")
        contacts = db.fetch_contacts(
            app.config["DATABASE_PATH"],
            category=category,
            favourites_only=fav_only,
            search=q or None,
            sort=sort,
        )
        return jsonify({"ok": True, "query": q, "count": len(contacts), "contacts": contacts})

    @app.route("/api/statistics")
    def api_statistics():
        stats = db.get_statistics(app.config["DATABASE_PATH"])
        return jsonify({"ok": True, "statistics": stats})

    # --- CSV Export / Import ---

    @app.route("/contacts/export")
    def export_contacts():
        contacts = db.fetch_contacts(app.config["DATABASE_PATH"], sort="az")
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "full_name",
            "phone",
            "email",
            "category",
            "company",
            "job_title",
            "address",
            "notes",
            "is_favourite",
            "created_at",
        ])
        for c in contacts:
            writer.writerow([
                c["full_name"],
                c["phone"],
                c["email"],
                c["category"],
                c["company"],
                c["job_title"],
                c["address"],
                c["notes"],
                "1" if c["is_favourite"] else "0",
                c["created_at"],
            ])

        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=contacts_export.csv"},
        )

    @app.route("/contacts/import", methods=["POST"])
    @csrf_protected
    def import_contacts():
        db_path = app.config["DATABASE_PATH"]
        file = request.files.get("file")
        if not file or not file.filename:
            msg = "Please select a CSV file to import."
            if wants_json():
                return jsonify({"ok": False, "error": msg}), 400
            flash(msg, "error")
            return redirect(request.referrer or url_for("settings_page"))

        if not file.filename.lower().endswith(".csv"):
            msg = "Only .csv files are supported."
            if wants_json():
                return jsonify({"ok": False, "error": msg}), 400
            flash(msg, "error")
            return redirect(request.referrer or url_for("settings_page"))

        try:
            content = file.stream.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(content))
        except Exception:
            msg = "Could not read the CSV file. Ensure it is UTF-8 encoded."
            if wants_json():
                return jsonify({"ok": False, "error": msg}), 400
            flash(msg, "error")
            return redirect(request.referrer or url_for("settings_page"))

        imported = 0
        failed = 0
        duplicates = 0
        row_errors = []

        for idx, row in enumerate(reader, start=2):
            if not row:
                continue
            normalized = {
                "full_name": row.get("full_name") or row.get("name") or row.get("Full Name") or "",
                "phone": row.get("phone") or row.get("Phone") or row.get("phone_number") or "",
                "email": row.get("email") or row.get("Email") or "",
                "category": row.get("category") or row.get("Category") or "Other",
                "company": row.get("company") or row.get("Company") or "",
                "job_title": row.get("job_title") or row.get("Job Title") or "",
                "address": row.get("address") or row.get("Address") or "",
                "notes": row.get("notes") or row.get("Notes") or "",
                "is_favourite": row.get("is_favourite") or row.get("Favourite") or "0",
            }
            cleaned, errors = validate_contact_payload(normalized, db_path)
            if errors:
                if any("already exists" in e for e in errors):
                    duplicates += 1
                failed += 1
                if len(row_errors) < 5:
                    row_errors.append(f"Row {idx}: {errors[0]}")
                continue
            cleaned["avatar"] = ""
            db.insert_contact(db_path, cleaned)
            imported += 1

        summary = f"Import complete: {imported} added, {failed} skipped"
        if duplicates:
            summary += f" ({duplicates} duplicate{'s' if duplicates != 1 else ''})"
        summary += "."

        if wants_json():
            return jsonify({
                "ok": True,
                "message": summary,
                "imported": imported,
                "failed": failed,
                "duplicates": duplicates,
                "errors": row_errors,
                "statistics": db.get_statistics(db_path),
            })

        flash(summary, "success" if imported > 0 else "warning")
        return redirect(request.referrer or url_for("contacts_list"))

    # --- Error Handlers ---

    @app.errorhandler(404)
    def not_found(e):
        if wants_json():
            return jsonify({"ok": False, "error": "Resource not found."}), 404
        return render_template("error.html", code=404, title="Page Not Found", message="The requested contact or page could not be found."), 404

    @app.errorhandler(413)
    def file_too_large(e):
        msg = "File is too large. Maximum allowed upload size is 5 MB."
        if wants_json():
            return jsonify({"ok": False, "error": msg}), 413
        flash(msg, "error")
        return redirect(request.referrer or url_for("dashboard"))

    @app.errorhandler(500)
    def server_error(e):
        if wants_json():
            return jsonify({"ok": False, "error": "An internal server error occurred."}), 500
        return render_template("error.html", code=500, title="Server Error", message="Something went wrong on our end. Please try again."), 500

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)

