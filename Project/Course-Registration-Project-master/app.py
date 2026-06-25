# app.py -- Web entry layer (the view layer)
# Role: defines all URL routes, receives browser requests, calls the controller
#       to handle the business logic, then renders the result as an HTML page.
#       This file never reads/writes data directly; it only takes requests,
#       delegates them, and returns pages.
import os
from flask import Flask, redirect, render_template, request, session, url_for
# Import the business functions from the controller (the real logic lives there)
from controller import (
    add_course as controller_add_course,
    add_section as controller_add_section,
    remove_course as controller_remove_course,
    edit_course as controller_edit_course,
    count_accounts,
    get_courses,
    get_current_schedule,
    get_user,
    register_account,
    register_for_course,
    drop_course,
    sign_in,
    update_profile,
)


# Create the Flask app; secret_key is used to sign the session (login state)
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "dev-secret-key"
app.config["TEMPLATES_AUTO_RELOAD"] = True


# Check whether the user with this email is an Admin
def check_admin(email):
    user = get_user(email)
    return bool(user and user["role"] == "Admin")


# Render a generic simple page (title + message + optional list), reused by several pages
def render_simple_page(title, message, back_url="/", items=None):
    return render_template(
        "simple_page.html",
        title=title,
        message=message,
        back_url=back_url,
        items=items or [],
        logged_in="email" in session,
    )

     
# Admin guard: redirect to login if not signed in, show an error page if not an
# admin; return None when the check passes
def require_admin():
    if "email" not in session:
        return redirect(url_for("login"))
    if not check_admin(session["email"]):
        return render_template("error.html", message="Admin access required")
    return None


@app.context_processor
def inject_nav_user():
    """Expose login/role info to every template so the navbar can adapt."""
    email = session.get("email")
    role = None
    if email:
        current = get_user(email)
        role = current["role"] if current else None
    return {"nav_email": email, "is_admin": role == "Admin"}


# Home page
@app.route("/", methods=["GET"])
def home():
    user = get_user(session["email"]) if "email" in session else None
    return render_template("index.html", logged_in=bool(user), user=user)


# About us: a page that introduces the system
@app.route("/about_us", methods=["GET"])
def about_us():
    return render_simple_page(
        "About Course Registration System",
        """The Course Registration System allows students to browse available courses, register for classes, drop courses, and view their schedules. The system automatically checks course availability and helps students manage their academic schedules efficiently.

Administrators can add, edit, and remove courses, manage course sections, and view student schedules. The system provides a secure and user-friendly platform for course registration and management.""",
        back_url="/",
    )


# Sign up: GET shows the registration form, POST creates the account and logs in
@app.route("/signup", methods=["POST", "GET"])
def signup():
    if "email" in session:
        return redirect(url_for("profile"))

    if request.method == "POST":
        result = register_account(request.form)
        if not result["success"]:
            courses_list = get_courses()
            return render_template(
                "base.html",
                signuperror=result["message"],
                len=len(courses_list),
                courses_list=courses_list,
            )

        session["email"] = result["email"]
        if result["role"] == "Admin":
            return redirect(url_for("admin"))
        return redirect(url_for("profile"))

    return render_template("signup.html")


# Login: verify email/password, then redirect by role to the admin or profile page
@app.route("/login", methods=["POST", "GET"])
def login():
    message = "Please login to your account"
    if "email" in session:
        user = get_user(session["email"])
        if user and user["role"] == "Admin":
            return redirect(url_for("admin"))
        return redirect(url_for("profile"))

    if request.method == "POST":
        result = sign_in(request.form.get("email"), request.form.get("password"))
        if not result["success"]:
            return render_template("login.html", message=result["message"])

        session["email"] = result["email"]
        if result["role"] == "Admin":
            return redirect(url_for("admin"))
        return redirect(url_for("profile"))

    return render_template("login.html", message=message)


# Profile page: shows the course list (login required)
@app.route("/profile")
def profile():
    if "email" not in session:
        return redirect(url_for("login"))

    courses_list = get_courses()
    return render_template(
        "profile.html",
        email=session["email"],
        len=len(courses_list),
        courses_list=courses_list,
    )


# My profile: shows the current user's personal info (login required)
@app.route("/my_profile", methods=["POST", "GET"])
def my_profile():
    if "email" not in session:
        return redirect(url_for("login"))

    user = get_user(session["email"])
    return render_template("my_profile.html", message=user)


# Logout: clear the login state stored in the session
@app.route("/logout", methods=["POST", "GET"])
def logout():
    session.pop("email", None)
    return redirect("/")


# Admin dashboard: shows stats like student count and number of courses (admin only)
@app.route("/admin", methods=["GET", "POST"])
def admin():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    courses_list = get_courses()
    return render_template(
        "admin_dashboard.html",
        noOfStd=count_accounts("Student"),
        noOfCourses=len(courses_list),
    )


# Add course: admin creates a new course (admin only)
@app.route("/add_course", methods=["GET", "POST"])
def add_course():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    if request.method == "POST":
        result = controller_add_course(request.form)
        if not result["success"]:
            return render_template("error.html", message=result["message"])
        return render_template("success.html", message=result["message"])

    return render_template("add_course.html")


# Add section: attach a concrete section (times/professor/seats) to an existing course (admin only)
@app.route("/add_section", methods=["GET", "POST"])
def add_section():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    if request.method == "POST":
        result = controller_add_section(request.form)
        if not result["success"]:
            return render_template("error.html", message=result["message"])
        return render_template("success.html", message=result["message"])

    return render_template("add_section.html", courses_list=get_courses())


# Edit course: admin changes an existing course's description (admin only)
@app.route("/update_course", methods=["GET", "POST"])
def update_course():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    if request.method == "POST":
        result = controller_edit_course(request.form)
        if not result["success"]:
            return render_template("error.html", message=result["message"])
        return render_template("success.html", message=result["message"])

    return render_template("update_course.html", courses_list=get_courses())


# Delete course: admin removes a course and all its sections (admin only)
@app.route("/del_course", methods=["GET", "POST"])
def del_course():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    if request.method == "POST":
        result = controller_remove_course(request.form)
        if not result["success"]:
            return render_template("error.html", message=result["message"])
        return render_template("success.html", message=result["message"])

    return render_template("del_course.html", courses_list=get_courses())


# Users page: shows the number of students/admins (admin only)
@app.route("/users", methods=["GET"])
def users_page():
    admin_error = require_admin()
    if admin_error:
        return admin_error

    return render_simple_page(
        "User Details",
        "Current account summary from JSON storage.",
        back_url="/admin",
        items=[
            f"Students: {count_accounts('Student')}",
            f"Admins: {count_accounts('Admin')}",
        ],
    )


# Edit profile: update phone, education, password, etc. (login required)
@app.route("/edit_profile", methods=["GET", "POST"])
def edit_profile():
    if "email" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        result = update_profile(session["email"], request.form)
        if not result["success"]:
            return render_template(
                "edit_profile.html", user=get_user(session["email"]), message=result["message"]
            )
        return redirect(url_for("my_profile"))

    return render_template("edit_profile.html", user=get_user(session["email"]), message=None)


# Register: GET shows the course list, POST submits the registration request (login required)
@app.route("/register", methods=["GET", "POST"])
def course_register():
    if "email" not in session:
        return render_template("error.html", message="You've not logged in!!")

    courses_list = get_courses()
    user = get_user(session["email"])

    if request.method == "POST":
        result = register_for_course(
            session["email"],
            request.form.get("course_name"),
            request.form.get("section_id"),
        )
        if result["success"]:
            return render_template("success.html", message=result["message"])
        return render_template("error.html", message=result["message"])

    return render_template(
        "course_register.html",
        len=len(courses_list),
        user=user,
        courses_list=courses_list,
    )


# My courses: shows the list of currently enrolled courses (login required)
@app.route("/my_courses", methods=["GET", "POST"])
def my_courses():
    if "email" not in session:
        return render_template("error.html", message="You've not logged in!!")

    current_courses = get_current_schedule(session["email"])
    return render_template("my_courses.html", courses=current_courses)


# Drop: remove the specified course from the student's schedule (login required)
@app.route("/drop", methods=["POST"])
def drop():
    if "email" not in session:
        return render_template("error.html", message="You've not logged in!!")

    result = drop_course(
        session["email"],
        request.form.get("course_name"),
        request.form.get("section_id"),
    )
    if not result["success"]:
        return render_template("error.html", message=result["message"])
    return redirect(url_for("my_courses"))
