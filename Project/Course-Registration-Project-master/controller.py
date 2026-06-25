# controller.py -- business logic layer (the controller)
# Role: sits between app.py (the pages) and model (data storage).
#       It validates forms, applies the register/drop rules, adjusts seat counts,
#       and converts the model's raw data into a page-friendly shape. app.py only
#       calls this file, and this file in turn calls model to read/write the JSON.
from model import model as db_model


# Default course image, plus dedicated images for some specific courses
DEFAULT_COURSE_IMAGE = "https://images.unsplash.com/photo-1523050854058-8df90110c9f1"
COURSE_IMAGES = {
    "CS 101": "https://images.unsplash.com/photo-1515879218367-8466d910aaa4",
    "MATH 201": "https://images.unsplash.com/photo-1509228468518-180dd4864904",
    "ENG 220": "https://images.unsplash.com/photo-1455390582262-044cdead277a",
    "PHYS 150": "https://images.unsplash.com/photo-1636466497217-26a8cbeaf0aa",
    "HIST 110": "https://images.unsplash.com/photo-1461360370896-922624d12aa1",
    "CS 201": "https://images.unsplash.com/photo-1555066931-4365d14bab8c",
}


# The model authenticates every schedule/course write. The web app already
# authenticated the user at login (session), so the controller supplies the
# model's required credentials: it looks up the logged-in user's stored password,
# and uses the built-in "System" admin account for internal course writes.
SYSTEM_USER = db_model.SYSTEM_USER
SYSTEM_PASS = db_model.SYSTEM_PASS


def _password_for(email):
    account = db_model.readAccountDB(email)
    return account["Password"] if account else None


# Format an integer time (e.g. 1100) as "11:00"
def _format_time(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{value // 100:02d}:{value % 100:02d}"


# Turn a section's meeting times into a readable string, e.g. "Monday 11:00-12:30"
def _format_meeting_days(section):
    meetings = section.get("MeetingDays", []) if section else []
    parts = [
        f"{day.get('Day')} {_format_time(day.get('StartTime'))}-{_format_time(day.get('EndTime'))}"
        for day in meetings
    ]
    return ", ".join(parts) if parts else "No scheduled meeting times"


# Convert a DB "section" into a dict used for page display
def _section_to_view(section):
    return {
        "section_id": section.get("SectionID"),
        "professor": section.get("Professor", "") or "TBA",
        "location": section.get("Location", "") or "TBA",
        "seats": section.get("AvailableSeats", "N/A"),
        "meeting_times": _format_meeting_days(section),
    }


# Convert a DB "course" into a dict for page display (all sections, remaining seats, image, etc.)
def _course_to_view(course):
    sections = course.get("Sections", [])
    first_section = sections[0] if sections else {}

    # Total seats currently available across all sections (live from the DB).
    total_seats = 0
    has_seat_count = False
    for section in sections:
        try:
            total_seats += int(section.get("AvailableSeats"))
            has_seat_count = True
        except (TypeError, ValueError):
            continue
    available = total_seats if has_seat_count else "N/A"
    return {
        "course_name": course.get("Name", ""),
        "description": course.get("Description", ""),
        "price": f"Seats: {available}",
        "img_url": course.get("ImageUrl") or COURSE_IMAGES.get(course.get("Name", ""), DEFAULT_COURSE_IMAGE),
        "sections": sections,
        "section_views": [_section_to_view(section) for section in sections],
        "meeting_times": _format_meeting_days(first_section),
        "location": first_section.get("Location", "") or "TBA",
        "professor": first_section.get("Professor", "") or "TBA",
    }


# Convert a DB "account" into a dict for page display (name, email, role, etc.)
def _account_to_view(account):
    if not account:
        return None
    email = account.get("Email", "")
    return {
        "name": email.split("@")[0],
        "email": email,
        "student": account.get("Type", ""),
        "role": account.get("Type", ""),
        "phone": account.get("Phone", ""),
        "education": account.get("Education", ""),
    }


def update_profile(email, form):
    """Update the logged-in user's editable info and persist it to accounts.json."""
    account = db_model.readAccountDB(email)
    if not account:
        return {"success": False, "message": "Account not found"}

    updates = {
        "Phone": (form.get("phone") or "").strip(),
        "Education": (form.get("education") or "").strip(),
    }

    new_password = form.get("password1") or ""
    confirm_password = form.get("password2") or ""
    if new_password or confirm_password:
        if new_password != confirm_password:
            return {"success": False, "message": "Passwords should match!"}
        updates["Password"] = new_password

    db_model.updateAccountDB(email, updates)
    return {"success": True, "message": "Profile updated successfully"}


# Get the course list, optionally filtered by a keyword (course name/description)
def get_courses(query=None):
    names = db_model.readCourseDB(None)
    course_list = [_course_to_view(db_model.readCourseDB(name)) for name in names]
    if not query:
        return course_list

    normalized_query = query.strip().lower()
    return [
        course for course in course_list
        if normalized_query in course["course_name"].lower()
        or normalized_query in course["description"].lower()
    ]


# Get a single user's info by email
def get_user(email):
    return _account_to_view(db_model.readAccountDB(email))


# Count accounts, optionally filtered by type (Student / Admin)
def count_accounts(account_type=None):
    count = 0
    for course_account in _read_accounts():
        if account_type is None or course_account.get("Type") == account_type:
            count += 1
    return count


# Read accounts.json directly and return the full list of accounts
def _read_accounts():
    import json

    with open(db_model._data_path("accounts.json"), "r") as file:
        return json.load(file)["Accounts"]


# Handle sign-up: after confirming the two passwords match, create a Student account
def register_account(form):
    # View-level checks the model's createNewAccount does not cover
    # (the web form has two password fields to confirm).
    email = form.get("email")
    password1 = form.get("password1")
    password2 = form.get("password2")

    if not email or not password1 or not password2:
        return {"success": False, "message": "Email and password are required"}
    if password1 != password2:
        return {"success": False, "message": "Passwords should match!"}

    # Public sign-up can only create Student accounts. Admin accounts are
    # provisioned from the backend (run create_admin.py), never via this form.
    result = db_model.createNewAccount(email, password2, "Student")
    if not result["Success"]:
        return {"success": False, "message": result["Message"]}
    # Adapt the model's capitalised keys to the lower-case keys the app/templates use.
    return {"success": True, "email": result["Email"], "role": result["Type"]}


# Handle login: delegate credential checking to model, then tidy up the result
def sign_in(email, password):
    # Delegate authentication to the shared model function, then adapt its
    # capitalised result keys to the lower-case keys the app/templates expect.
    result = db_model.authSignIn({"Email": email, "Password": password})
    if not result["Success"]:
        return {"success": False, "message": result["Message"]}
    return {
        "success": True,
        "email": result["Email"],
        "role": result.get("Type", "Student"),
        "message": result["Message"],
    }


# Add a new course (name and description only; sections are added separately via add_section)
def add_course(form):
    course_name = form.get("title")
    description = form.get("description")

    if not course_name or not description:
        return {"success": False, "message": "Course title and description are required"}

    result = db_model.writeCourseDB(course_name, None, "ADD", None, SYSTEM_USER, SYSTEM_PASS)
    if isinstance(result, str) and result.startswith("Error"):
        return {"success": False, "message": result}

    db_model.writeCourseDB(course_name, None, "EDIT", [("Description", description)], SYSTEM_USER, SYSTEM_PASS)
    return {"success": True, "message": "Course added successfully"}


WEEK_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")


def add_section(form):
    """Add a registerable section to an existing course.

    A course created via add_course() has an empty ``Sections`` list, so
    students cannot register for it. This populates a section (professor,
    location, seats, meeting days) so the course becomes registerable.
    """
    course_name = (form.get("course_name") or "").strip()
    professor = (form.get("professor") or "").strip()
    location = (form.get("location") or "").strip()

    if not course_name or not professor or not location:
        return {"success": False, "message": "Course, professor and location are required"}

    course = db_model.readCourseDB(course_name)
    if isinstance(course, str):  # model returns an error string when not found
        return {"success": False, "message": "Selected course does not exist"}

    try:
        section_id = int(form.get("section_id"))
    except (TypeError, ValueError):
        return {"success": False, "message": "Section ID must be a whole number"}

    try:
        max_seats = int(form.get("max_seats") or 0)
        raw_available = form.get("available_seats")
        available_seats = int(raw_available) if raw_available else max_seats
    except (TypeError, ValueError):
        return {"success": False, "message": "Seats must be whole numbers"}

    if max_seats <= 0:
        return {"success": False, "message": "Max seats must be greater than 0"}
    if available_seats < 0 or available_seats > max_seats:
        return {"success": False, "message": "Available seats must be between 0 and max seats"}

    # Build up to two meeting-day rows (HHMM integers, e.g. 1100).
    meeting_days = []
    for day_key, start_key, end_key in (("day1", "start1", "end1"), ("day2", "start2", "end2")):
        day = (form.get(day_key) or "").strip()
        start = form.get(start_key)
        end = form.get(end_key)
        if not (day or start or end):
            continue  # row left blank
        if not (day and start and end):
            return {"success": False, "message": "Each meeting row needs a day, start and end time"}
        if day not in WEEK_DAYS:
            return {"success": False, "message": "Meeting day must be Monday-Friday"}
        try:
            start_time, end_time = int(start), int(end)
        except (TypeError, ValueError):
            return {"success": False, "message": "Meeting times must be numbers like 1100"}
        if not (0 <= start_time <= 2359 and 0 <= end_time <= 2359) or start_time >= end_time:
            return {"success": False, "message": "Meeting times must be valid and start before end"}
        meeting_days.append({"Day": day, "StartTime": start_time, "EndTime": end_time})

    if not meeting_days:
        return {"success": False, "message": "Add at least one meeting day/time"}

    result = db_model.writeCourseDB(course_name, section_id, "ADD", None, SYSTEM_USER, SYSTEM_PASS)
    if isinstance(result, str) and result.startswith("Error"):
        return {"success": False, "message": result}

    db_model.writeCourseDB(course_name, section_id, "EDIT", [
        ("Professor", professor),
        ("Location", location),
        ("MaxSeats", max_seats),
        ("AvailableSeats", available_seats),
        ("MeetingDays", meeting_days),
    ], SYSTEM_USER, SYSTEM_PASS)
    return {"success": True, "message": f"Section {section_id} added to {course_name}"}


# Admin: delete a whole course (and all of its sections) from the catalog.
def remove_course(form):
    course_name = (form.get("course_name") or "").strip()
    if not course_name:
        return {"success": False, "message": "Please choose a course to delete"}
    if isinstance(db_model.readCourseDB(course_name), str):
        return {"success": False, "message": "Selected course does not exist"}

    result = db_model.writeCourseDB(course_name, None, "REMOVE", None, SYSTEM_USER, SYSTEM_PASS)
    if isinstance(result, str) and result.startswith("Error"):
        return {"success": False, "message": result}
    return {"success": True, "message": f"Course {course_name} has been deleted."}


# Admin: edit a course's description.
def edit_course(form):
    course_name = (form.get("course_name") or "").strip()
    description = (form.get("description") or "").strip()
    if not course_name or not description:
        return {"success": False, "message": "Course and a new description are required"}
    if isinstance(db_model.readCourseDB(course_name), str):
        return {"success": False, "message": "Selected course does not exist"}

    result = db_model.writeCourseDB(
        course_name, None, "EDIT", [("Description", description)], SYSTEM_USER, SYSTEM_PASS
    )
    if isinstance(result, str) and result.startswith("Error"):
        return {"success": False, "message": result}
    return {"success": True, "message": f"Course {course_name} has been updated."}


# Student registration. The model (writeScheduleDB) owns the rules — prerequisites,
# seat availability, time conflicts — and adjusts seat counts. The controller builds
# the desired schedule (one section per course) and reports the outcome.
def register_for_course(email, course_index, section_id=None):
    password = _password_for(email)
    courses = get_courses()
    try:
        selected = courses[int(course_index)]
    except (TypeError, ValueError, IndexError):
        return {"success": False, "message": "Please select a valid course"}

    course = db_model.readCourseDB(selected["course_name"])
    name = course["Name"]
    sections = course.get("Sections", [])
    if not sections:
        return {"success": False, "message": "This course has no available section"}

    # Pick the section the student chose; default to the first one.
    if section_id in (None, ""):
        chosen = sections[0]
    else:
        try:
            wanted = int(section_id)
        except (TypeError, ValueError):
            wanted = section_id
        chosen = next((s for s in sections if s.get("SectionID") == wanted), None)
        if chosen is None:
            return {"success": False, "message": "Please select a valid time/section"}

    schedule = db_model.readScheduleDB(email, password)
    current = [] if isinstance(schedule, str) else list(schedule.get("Current", []))

    target = {"Course": name, "SectionID": chosen["SectionID"]}
    if target in current:
        return {"success": False, "message": f"You are already enrolled in {name} (this section)."}

    # One section per course: drop any other section of this course, then add the chosen one.
    desired = [item for item in current if item.get("Course") != name]
    desired.append(target)

    # writeScheduleDB applies prerequisite / seat / time-conflict rules and silently
    # drops anything that fails, so re-read the schedule to report the real outcome.
    db_model.writeScheduleDB(email, desired, password)
    after = db_model.readScheduleDB(email, password)
    after_current = [] if isinstance(after, str) else after.get("Current", [])

    if target in after_current:
        return {
            "success": True,
            "message": f"You are now enrolled in {name} ({_format_meeting_days(chosen)}). It has been added to My Courses.",
        }
    return {
        "success": False,
        "message": (
            f"Could not register for {name}. It may be full, missing a prerequisite, "
            f"or conflict with your current schedule."
        ),
    }


def drop_course(email, course_name, section_id=None):
    """Remove a course (optionally a specific section) from the student's schedule.
    The model returns the freed seat(s)."""
    if not course_name:
        return {"success": False, "message": "No course specified to drop"}

    password = _password_for(email)
    schedule = db_model.readScheduleDB(email, password)
    current = [] if isinstance(schedule, str) else list(schedule.get("Current", []))

    def matches(item):
        if item.get("Course") != course_name:
            return False
        if section_id in (None, ""):
            return True
        try:
            return item.get("SectionID") == int(section_id)
        except (TypeError, ValueError):
            return str(item.get("SectionID")) == str(section_id)

    desired = [item for item in current if not matches(item)]
    if len(desired) == len(current):
        return {"success": False, "message": f"You are not enrolled in {course_name}"}

    db_model.writeScheduleDB(email, desired, password)
    return {"success": True, "message": f"You have dropped {course_name}."}


# Get full info on the student's enrolled courses (professor, location, meeting times) for the "My courses" page
def get_current_schedule(email):
    schedule = db_model.readScheduleDB(email, _password_for(email))
    if isinstance(schedule, str):
        return []

    current_courses = []
    for registration in schedule.get("Current", []):
        course_name = registration.get("Course")
        section_id = registration.get("SectionID")
        course = db_model.readCourseDB(course_name)
        if isinstance(course, str):
            current_courses.append({
                "course_name": course_name,
                "section_id": section_id,
                "description": "",
                "professor": "",
                "location": "",
                "meeting_time": "",
            })
            continue

        section = next(
            (
                item for item in course.get("Sections", [])
                if item.get("SectionID") == section_id
            ),
            {},
        )
        current_courses.append({
            "course_name": course_name,
            "section_id": section_id,
            "description": course.get("Description", ""),
            "professor": section.get("Professor", ""),
            "location": section.get("Location", ""),
            "meeting_time": _format_meeting_days(section),
        })
    return current_courses
