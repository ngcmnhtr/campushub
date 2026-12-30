
"""College registration lab using Flask and Psycopg 3."""

import os
import re
import secrets
import csv
import io
from datetime import date
from flask import Response
from pathlib import Path

import click
import psycopg
from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, g, redirect, render_template,
    request, session, url_for,
)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

# Load configuration
load_dotenv(Path(__file__).with_name(".env"))

app = Flask(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL in .env before starting.")

if len(SECRET_KEY) < 32 or SECRET_KEY == "your-secret-key-here":
    raise RuntimeError("Set a random SECRET_KEY of at least 32 characters.")

app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=16 * 1024,
)

STATUSES = (
    "Registered", "Pending", "Completed",
    "Cancelled", "Dropped"
)

# Display order on the dashboard: what needs a decision comes first
STATUS_ORDER = (
    "Pending", "Registered", "Completed",
    "Cancelled", "Dropped"
)
PENDING_LIMIT = 5

ROLES = ("admin", "viewer")
MIN_PASSWORD_LENGTH = 12

# Pages that work without signing in
PUBLIC_ENDPOINTS = {"login", "static"}

# Pages that only admins may open; other POST requests also need an admin
ADMIN_ENDPOINTS = {
    "add_registration", "edit_registration", "delete_registration"
}

# Checked for unknown usernames so both failures take similar time
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))


def get_connection():
    """Open a PostgreSQL connection."""
    return psycopg.connect(DATABASE_URL, connect_timeout=5)


def csrf_token():
    """Create a session token to protect forms."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.template_filter("short_date")
def short_date(value):
    """Show 'Dec 21', adding the year when it is not the current one."""
    text = f"{value:%b} {value.day}"
    return text if value.year == date.today().year else f"{text}, {value.year}"


@app.context_processor
def template_helpers():
    user = g.get("user")
    return {
        "csrf_token": csrf_token,
        "statuses": STATUSES,
        "current_user": user,
        "is_admin": bool(user and user["role"] == "admin"),
    }


@app.before_request
def protect_forms():
    """Reject invalid POST requests."""
    if request.method == "POST":
        expected = session.get("csrf_token", "")
        supplied = request.form.get("csrf_token", "")

        if not expected or not secrets.compare_digest(
            expected.encode("utf-8"), supplied.encode("utf-8")
        ):
            abort(400, description="Invalid form token. Reload the page.")


@app.before_request
def require_login():
    """Require an account for every page and an admin for every change."""
    g.user = None

    if request.endpoint == "static":
        return None

    # Read the account each time so removed users lose access immediately
    if "user_id" in session:
        rows = read_rows(
            "SELECT user_id, username, role FROM users WHERE user_id = %s",
            (session["user_id"],)
        )
        if rows:
            g.user = dict(zip(("user_id", "username", "role"), rows[0]))

    if request.endpoint in PUBLIC_ENDPOINTS:
        return None

    if g.user is None:
        return redirect(url_for("login"))

    changes_data = (
        request.method == "POST" and request.endpoint != "logout"
    )

    if (
        (changes_data or request.endpoint in ADMIN_ENDPOINTS)
        and g.user["role"] != "admin"
    ):
        abort(403, description="Your account has read-only access.")

    return None


def read_rows(query, params=()):
    """Read records and close the database connection."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()


class FormError(ValueError):
    """A problem to show in the form, next to its field when known."""

    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


def form_errors(error):
    """Return messages by field; show the others above the form."""
    if error.field is None:
        flash(str(error), "error")
        return {}
    return {error.field: str(error)}


def save_change(query, params, message, duplicate=None):
    """Commit valid changes or roll back and raise FormError."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                changed = cur.rowcount

        flash(
            message if changed else "Registration not found.",
            "success" if changed else "error"
        )

    except psycopg.errors.UniqueViolation:
        raise duplicate or FormError("This record already exists") from None

    except psycopg.errors.ForeignKeyViolation:
        raise FormError(
            "That student or course no longer exists, choose another"
        ) from None

    except (psycopg.DataError, psycopg.IntegrityError):
        raise FormError(
            "Some values are not allowed, check each field"
        ) from None

    except psycopg.Error as error:
        app.logger.error(
            "Database write failed: %s", type(error).__name__
        )
        raise FormError(
            "Your changes were not saved because the database is "
            "unavailable, try again"
        ) from None


@app.errorhandler(psycopg.Error)
def database_read_error(error):
    app.logger.error(
        "Database read failed: %s", type(error).__name__
    )
    return render_template(
        "error.html",
        title="Database Unavailable",
        message="The page could not be loaded. Check PostgreSQL "
                "and the connection settings, then retry.",
    ), 503


@app.errorhandler(HTTPException)
def http_error(error):
    """Show errors such as 403 and 404 in the CampusHub layout."""
    return render_template(
        "error.html", title=error.name, message=error.description
    ), error.code


def text_field(name, label, limit):
    """Validate required text fields."""
    value = request.form.get(name, "").strip()

    if not value:
        raise FormError(f"Enter the {label}", name)

    if len(value) > limit:
        raise FormError(f"Use at most {limit} characters", name)

    return value


def positive_id(name, label):
    """Validate positive PostgreSQL integer IDs."""
    try:
        value = int(request.form.get(name, ""))
    except ValueError:
        raise FormError(f"Select a {label}", name) from None

    if not 1 <= value <= 2147483647:
        raise FormError(f"Select a {label}", name)

    return value


def normalize_semester(value):
    """Use one spelling per semester: ' winter  2026' -> 'Winter 2026'."""
    return " ".join(word.capitalize() for word in value.split())


def like_pattern(search):
    """Build a contains pattern that treats %, _ and \\ as plain text."""
    escaped = (
        search.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return f"%{escaped}%"


def registration_fields():
    semester = normalize_semester(text_field("semester", "semester", 30))
    status = text_field("status", "status", 30)

    if status not in STATUSES:
        raise FormError("Choose a status from the list", "status")

    return semester, status


def duplicate_registration(semester):
    return FormError(
        f"This student already has this course in {semester}", "semester"
    )


# Sign in
@app.route("/login", methods=["GET", "POST"])
def login():

    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        rows = read_rows(
            "SELECT user_id, password_hash FROM users WHERE username = %s",
            (username,)
        )
        user_id, password_hash = rows[0] if rows else (None, DUMMY_HASH)

        if check_password_hash(password_hash, password) and user_id:
            # Start a fresh session, including a new form token
            session.clear()
            session["user_id"] = user_id
            return redirect(url_for("dashboard"))

        # Keep the username so only the password needs typing again
        flash("Incorrect username or password", "error")
        return render_template("login.html", username=username), 401

    return render_template("login.html", username="")


# Sign out
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# Create accounts from the command line; there is no public sign-up page
@app.cli.command("create-user")
@click.argument("username")
@click.option(
    "--role", type=click.Choice(ROLES), default="viewer", show_default=True
)
@click.password_option()
def create_user(username, role, password):
    """Create a login account and prompt for its password."""
    username = username.strip().lower()

    if not 1 <= len(username) <= 50:
        raise click.ClickException("Username must have 1 to 50 characters.")

    if len(password) < MIN_PASSWORD_LENGTH:
        raise click.ClickException(
            f"Password must have at least {MIN_PASSWORD_LENGTH} characters."
        )

    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (%s, %s, %s)",
                (username, generate_password_hash(password), role),
            )
    except psycopg.errors.UniqueViolation:
        raise click.ClickException("That username already exists.") from None
    except psycopg.errors.UndefinedTable:
        raise click.ClickException(
            "Run migrations/002_add_users.sql first."
        ) from None

    click.echo(f"Created {role} account: {username}")


@app.route("/")
def home():
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
def dashboard():

    total_students = read_rows("SELECT COUNT(*) FROM students")[0][0]

    # Registrations waiting for a decision, oldest first
    pending = [
        dict(zip(("id", "student", "code", "title", "registered_on"), row))
        for row in read_rows(
            "SELECT r.registration_id, s.full_name, "
            "c.course_code, c.course_title, r.registered_on "
            "FROM registrations r "
            "JOIN students s ON r.student_id = s.student_id "
            "JOIN courses c ON r.course_id = c.course_id "
            "WHERE r.status = 'Pending' "
            "ORDER BY r.registered_on, r.registration_id LIMIT %s",
            (PENDING_LIMIT,)
        )
    ]

    # Count registrations by course and status; every total comes from here
    rows = read_rows("""
        SELECT c.course_id, c.course_code, c.course_title,
               r.status, COUNT(r.registration_id)
        FROM courses c
        LEFT JOIN registrations r ON c.course_id = r.course_id
        GROUP BY c.course_id, c.course_code, c.course_title, r.status
    """)

    courses_by_id = {}
    totals = dict.fromkeys(STATUS_ORDER, 0)

    for course_id, code, title, status, count in rows:
        course = courses_by_id.setdefault(course_id, {
            "code": code,
            "title": title,
            "by_status": dict.fromkeys(STATUS_ORDER, 0),
        })
        # A course without registrations has no status
        if status:
            course["by_status"][status] = count
            totals[status] += count

    for course in courses_by_id.values():
        course["counts"] = list(course["by_status"].items())
        course["total"] = sum(course["by_status"].values())

    ledger = sorted(
        courses_by_id.values(),
        key=lambda course: (-course["total"], course["title"])
    )

    return render_template(
        "dashboard.html",
        total_students=total_students,
        total_registrations=sum(totals.values()),
        pending=pending,
        pending_count=totals["Pending"],
        status_totals=list(totals.items()),
        ledger=ledger,
        largest_course=max(
            (course["total"] for course in ledger), default=0
        ) or 1,
    )


# Students page
@app.route("/students", methods=["GET", "POST"])
def students():

    errors = {}

    if request.method == "POST":
        try:
            full_name = text_field("full_name", "full name", 100)
            email = text_field("email", "email", 120).lower()
            program = text_field("program", "program", 100)

            if not re.fullmatch(
                r"[^\s@]+@[^\s@]+\.[^\s@]+", email
            ):
                raise FormError(
                    "Enter an email address such as name@example.com",
                    "email"
                )

            save_change(
                "INSERT INTO students (full_name, email, program) "
                "VALUES (%s, %s, %s)",
                (full_name, email, program),
                "Student added",
                FormError(
                    "A student with this email already exists", "email"
                ),
            )
            return redirect(url_for("students"))

        except FormError as error:
            errors = form_errors(error)

    rows = read_rows(
        "SELECT student_id, full_name, email, program "
        "FROM students ORDER BY student_id"
    )

    return render_template(
        "students.html", students=rows, form=request.form, errors=errors
    )


# Courses page
@app.route("/courses", methods=["GET", "POST"])
def courses():

    errors = {}

    if request.method == "POST":
        try:
            course_code = text_field(
                "course_code", "course code", 20
            ).upper()

            if len(course_code) > 20:
                raise FormError(
                    "Use at most 20 characters", "course_code"
                )

            course_title = text_field("course_title", "course title", 150)

            save_change(
                "INSERT INTO courses "
                "(course_code, course_title) VALUES (%s, %s)",
                (course_code, course_title),
                "Course added",
                FormError(
                    "A course with this code already exists", "course_code"
                ),
            )
            return redirect(url_for("courses"))

        except FormError as error:
            errors = form_errors(error)

    rows = read_rows(
        "SELECT course_id, course_code, course_title "
        "FROM courses ORDER BY course_id"
    )

    return render_template(
        "courses.html", courses=rows, form=request.form, errors=errors
    )


# Join students, courses and registrations
REGISTRATION_SELECT = """
    SELECT r.registration_id, s.full_name,
           c.course_code, c.course_title,
           r.semester, r.status, r.registered_on
    FROM registrations r
    JOIN students s ON r.student_id = s.student_id
    JOIN courses c ON r.course_id = c.course_id
"""



# Registrations page with search and filters
@app.route("/registrations")
def registrations():

    # Receive search and filter values
    search = request.args.get("search", "").strip()
    semester_filter = request.args.get("semester", "").strip()
    status_filter = request.args.get("status", "").strip()

    # Validate the status filter
    if status_filter not in STATUSES:
        status_filter = ""

    # Build a dynamic SQL query
    conditions = []
    params = []

    # Search by student name, course code or course title
    if search:
        conditions.append(
            "(s.full_name ILIKE %s "
            "OR c.course_code ILIKE %s "
            "OR c.course_title ILIKE %s)"
        )

        search_value = like_pattern(search)

        params.extend([
            search_value,
            search_value,
            search_value
        ])

    # Filter by semester
    if semester_filter:
        conditions.append("r.semester = %s")
        params.append(semester_filter)

    # Filter by status
    if status_filter:
        conditions.append("r.status = %s")
        params.append(status_filter)

    query = REGISTRATION_SELECT

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY r.registration_id"

    # Retrieve records from PostgreSQL
    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT DISTINCT semester "
                "FROM registrations ORDER BY semester"
            )
            semesters_list = [
                row[0] for row in cur.fetchall()
            ]

            cur.execute(query, params)
            registrations_list = cur.fetchall()

    return render_template(
        "registrations.html",
        registrations=registrations_list,
        semesters=semesters_list,
        search=search,
        semester_filter=semester_filter,
        status_filter=status_filter,
    )


# Add a registration
@app.route("/registrations/new", methods=["GET", "POST"])
def add_registration():

    errors = {}

    if request.method == "POST":
        try:
            student_id = positive_id("student_id", "student")
            course_id = positive_id("course_id", "course")
            semester, status = registration_fields()

            save_change(
                "INSERT INTO registrations "
                "(student_id, course_id, semester, status) "
                "VALUES (%s, %s, %s, %s)",
                (student_id, course_id, semester, status),
                "Registration added",
                duplicate_registration(semester),
            )
            return redirect(url_for("registrations"))

        except FormError as error:
            errors = form_errors(error)

    return render_template(
        "add_registration.html",
        students=read_rows(
            "SELECT student_id, full_name "
            "FROM students ORDER BY full_name"
        ),
        courses=read_rows(
            "SELECT course_id, course_code, course_title "
            "FROM courses ORDER BY course_code"
        ),
        form=request.form,
        errors=errors,
    )


# Export registration records to CSV
@app.route("/registrations/export")
def export_registrations():

    search = request.args.get("search", "").strip()
    semester_filter = request.args.get("semester", "").strip()
    status_filter = request.args.get("status", "").strip()

    conditions = []
    params = []

    # Apply student and course search
    if search:
        conditions.append(
            "(s.full_name ILIKE %s "
            "OR c.course_code ILIKE %s "
            "OR c.course_title ILIKE %s)"
        )

        search_value = like_pattern(search)

        params.extend([
            search_value,
            search_value,
            search_value
        ])

    # Apply semester filter
    if semester_filter:
        conditions.append("r.semester = %s")
        params.append(semester_filter)

    # Apply status filter
    if status_filter in STATUSES:
        conditions.append("r.status = %s")
        params.append(status_filter)

    query = REGISTRATION_SELECT

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY r.registration_id"

    rows = read_rows(query, params)

    # Create a CSV file in memory
    output = io.StringIO()
    writer = csv.writer(output)

    # Write column headers
    writer.writerow([
        "Registration ID",
        "Student Name",
        "Course Code",
        "Course Title",
        "Semester",
        "Status",
        "Registered On"
    ])

    # Protect against spreadsheet formula injection
    def safe_cell(value):
        if isinstance(value, str):
            if value.lstrip().startswith(
                ("=", "+", "-", "@")
            ) or value.startswith(("\t", "\r", "\n")):
                return "'" + value
        return value

    # Write registration records
    for row in rows:
        writer.writerow([
            safe_cell(value) for value in row
        ])

    filename = f"campushub_registrations_{date.today()}.csv"

    return Response(
        output.getvalue().encode("utf-8-sig"),
        content_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                f'attachment; filename="{filename}"'
        }
    )

# Edit a registration
@app.route(
    "/registrations/<int:registration_id>/edit",
    methods=["GET", "POST"]
)
def edit_registration(registration_id):

    errors = {}

    # Reviews start on the dashboard and return there
    reviewing = "review" in request.args
    back = url_for("dashboard" if reviewing else "registrations")

    if request.method == "POST":
        try:
            semester, status = registration_fields()

            save_change(
                "UPDATE registrations SET semester = %s, status = %s "
                "WHERE registration_id = %s",
                (semester, status, registration_id),
                "Registration updated",
                duplicate_registration(semester),
            )
            return redirect(back)

        except FormError as error:
            errors = form_errors(error)

    rows = read_rows(
        REGISTRATION_SELECT + " WHERE r.registration_id = %s",
        (registration_id,)
    )

    if not rows:
        abort(404, description="Registration not found.")

    return render_template(
        "edit_registration.html",
        registration=rows[0],
        form=request.form,
        errors=errors,
        reviewing=reviewing,
        back=back,
    )


# Delete a registration
@app.route(
    "/registrations/<int:registration_id>/delete",
    methods=["POST"]
)
def delete_registration(registration_id):

    try:
        save_change(
            "DELETE FROM registrations WHERE registration_id = %s",
            (registration_id,),
            "Registration deleted",
        )
    except FormError as error:
        flash(str(error), "error")

    return redirect(url_for("registrations"))


# Start the local web server
if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
