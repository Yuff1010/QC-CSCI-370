'''
Model layer (data access + registration business rules).

Based on the team's shared model design:
  * writeCourseDB authenticates that the caller is an Admin.
  * readScheduleDB / writeScheduleDB authenticate that the caller is a Student.
  * writeScheduleDB runs the full registration pipeline:
        checkUnregister -> checkRegistered -> checkPreReqs -> seatAvailable
        -> checkTimeConflicts, and adjusts AvailableSeats.
Internal seat writes are authorised with the built-in "System" Admin account.

Local adaptations (so the web app + tests work):
  * all file access goes through _data_path()/DATA_DIR (CWD-independent + test isolation),
  * updateAccountDB() is kept (used by the profile-edit feature),
  * fixed the time-conflict section lookup and the seat-availability filter.
'''

import json
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent


def _data_path(filename):
    return DATA_DIR / filename


# Built-in service account used for internal, system-initiated course writes
# (e.g. adjusting seat counts during registration).
SYSTEM_USER = "System"
SYSTEM_PASS = "SystemPass"


''' COURSE DATABASE METHODS '''
def readCourseDB(courseName):
    ''' Read from course Database. Pass None to get a list of all course names. '''
    with open(_data_path('courses.json'), 'r') as file:
        data = json.load(file)
        data = data["Courses"]

        if (courseName == None):
            allCourses = []
            for course in data:
                allCourses.append(course["Name"])
            return(allCourses)

        for course in data:
            if (course["Name"] == courseName):
                return course
        return "Error: Course not in database"


def traverseCourseDB(courseName, sectionID):
    ''' Locate a course/section. Returns (data, courseIndex, sectionIndex).
        courseIndex -1 = course not found; sectionIndex -1 = section not found,
        None = section not specified or course not found. '''
    with open(_data_path('courses.json'), 'r') as file:
        data = json.load(file)

        courseIndex = None
        for i in range(len(data["Courses"])):
            if (data["Courses"][i]["Name"] == courseName):
                courseIndex = i
                break
        if (courseIndex == None): return data, -1, None
        if (sectionID == None): return data, courseIndex, None

        sectionIndex = None
        for i in range(len(data["Courses"][courseIndex]["Sections"])):
            if (data["Courses"][courseIndex]["Sections"][i]["SectionID"] == sectionID):
                sectionIndex = i
                break
        if (sectionIndex == None): return data, courseIndex, -1
        return data, courseIndex, sectionIndex


def writeCourseDB(courseName, sectionID, writeType, courseDetailsArr, username, password):
    ''' Handles all writes to the courseDB. Requires Admin credentials. '''
    # Authenticate that user is admin
    verify = authSignIn({"Email": username, "Password": password})
    if (verify["Success"] == False): return (verify["Message"])
    elif (verify["Type"] != "Admin"): return ("Error: User is not an admin")

    data, courseIndex, sectionIndex = traverseCourseDB(courseName, sectionID)
    if (writeType == "EDIT" or writeType == "REMOVE"):
        if (courseIndex == -1): return ("Error: Removal or Edit target course not in database")
        elif (sectionIndex == -1): return ("Error: Removal or Edit target section not in database")
    elif (writeType == "ADD"):
        if (courseIndex != -1 and sectionIndex == None): return ("Error: Course Name already in database")
        elif (courseIndex != -1 and sectionIndex != -1): return ("Error: Section ID already in database")

    if (writeType == "ADD"):
        # Add course template if the course does not exist yet
        courseExists = readCourseDB(courseName)
        if (type(courseExists) == str):
            template = {
                "Name": courseName,
                "Description": "Description",
                "PreReqs": [],
                "Sections": []
            }
            with open(_data_path('courses.json'), "w") as file:
                data["Courses"].append(template)
                file.seek(0)
                json.dump(data, file, indent=4)

        # Add a section template
        if (sectionID != None):
            data, courseIndex, sectionIndex = traverseCourseDB(courseName, sectionID)
            template = {
                "SectionID": sectionID,
                "Professor": "Professor",
                "Location": "Location",
                "MaxSeats": "Max Seats",
                "AvailableSeats": "Remaining Seats",
                "MeetingDays": []
            }
            with open(_data_path('courses.json'), "w") as file:
                data["Courses"][courseIndex]["Sections"].append(template)
                file.seek(0)
                json.dump(data, file, indent=4)
        return

    elif (writeType == "EDIT"):
        # Editing course information
        if (sectionIndex == None):
            for change in courseDetailsArr:
                key = change[0]
                value = change[1]
                data["Courses"][courseIndex][key] = value

        # Editing section information
        elif (sectionIndex != None):
            for change in courseDetailsArr:
                key = change[0]
                value = change[1]
                if (key == "SectionID"):
                    data, courseIndex, sectionIndex = traverseCourseDB(courseName, sectionID)
                    if (sectionIndex != -1): return ("Error: Section ID already in database")
                # Increase available seats by one (student unenrolled)
                if (key == "AvailableSeats" and value == "+1"):
                    currValue = int(data["Courses"][courseIndex]["Sections"][sectionIndex][key])
                    data["Courses"][courseIndex]["Sections"][sectionIndex][key] = currValue + 1
                # Decrease available seats by one (student enrolled)
                elif (key == "AvailableSeats" and value == "-1"):
                    currValue = int(data["Courses"][courseIndex]["Sections"][sectionIndex][key])
                    data["Courses"][courseIndex]["Sections"][sectionIndex][key] = currValue - 1
                else:
                    data["Courses"][courseIndex]["Sections"][sectionIndex][key] = value

        with open(_data_path('courses.json'), "w") as file:
            json.dump(data, file, indent=4)
        return

    elif (writeType == "REMOVE"):
        if (sectionIndex == None): data["Courses"].pop(courseIndex)
        elif (sectionIndex != None): data["Courses"][courseIndex]["Sections"].pop(sectionIndex)
        with open(_data_path('courses.json'), "w") as file:
            json.dump(data, file, indent=4)
    return


''' ACCOUNT DATABASE METHODS '''
def readAccountDB(username):
    ''' Returns the account dict for username, or None. '''
    with open(_data_path('accounts.json'), 'r') as file:
        data = json.load(file)
        data = data["Accounts"]

        for account in data:
            if (account["Email"] == username):
                return account
        return None


def writeAccountDB(username, password, type):
    ''' Creates a new account. Errors if the username already exists. '''
    data = None
    with open(_data_path('accounts.json'), 'r') as file:
        data = json.load(file)

        for i in range(len(data["Accounts"])):
            if (data["Accounts"][i]["Email"] == username):
                return ("Error: Existing account associated with username")

    with open(_data_path('accounts.json'), 'w') as file:
        template = {
            "Email": username,
            "Password": password,
            "Type": type
        }
        data["Accounts"].append(template)
        file.seek(0)
        json.dump(data, file, indent=4)
        return ("Account Created")
    return ("Error in AccountDB write")


# Update one or more fields (e.g. Password, Phone, Education) on an existing account.
def updateAccountDB(username, updates):
    with open(_data_path('accounts.json'), 'r') as file:
        data = json.load(file)

    userIndex = -1
    for i in range(len(data["Accounts"])):
        if (data["Accounts"][i]["Email"] == username):
            userIndex = i
            break
    if (userIndex == -1):
        return ("Error: Account not found")

    for key, value in updates.items():
        data["Accounts"][userIndex][key] = value

    with open(_data_path('accounts.json'), 'w') as file:
        json.dump(data, file, indent=4)
    return ("Account updated")


''' SCHEDULE DATABASE METHODS '''
def readScheduleDB(studentEmail, password):
    ''' Read schedule after verifying student sign-in. '''
    verify = authSignIn({"Email": studentEmail, "Password": password})
    if (verify["Success"] == False): return (verify["Message"])
    elif (verify["Type"] != "Student"): return ("Error: User is not a student")

    with open(_data_path('schedules.json'), 'r') as file:
        data = json.load(file)
        data = data["Students"]

        for student in data:
            if (student["Email"] == studentEmail):
                return student
        return ("Error: Student schedule not in database")


def writeScheduleDB(studentEmail, courseList, password):
    ''' Write schedule after verifying student sign-in. courseList is the full
        desired "Current" list; the pipeline reconciles it against the existing
        schedule (dropping, deduping, prereqs, seats, time conflicts). '''
    data = None
    studentIndex = -1

    verify = authSignIn({"Email": studentEmail, "Password": password})
    if (verify["Success"] == False): return (verify["Message"])
    elif (verify["Type"] != "Student"): return ("Error: User is not a student")

    with open(_data_path('schedules.json'), 'r') as file:
        data = json.load(file)

        for i in range(len(data["Students"])):
            if (data["Students"][i]["Email"] == studentEmail):
                studentIndex = i
                break

    # If student has no schedule yet, set up a template first
    if (studentIndex == -1):
        with open(_data_path('schedules.json'), 'w') as file:
            template = {
                "Email": studentEmail,
                "Completed": [],
                "Current": []
            }
            data["Students"].append(template)
            studentIndex = len(data["Students"]) - 1
            json.dump(data, file, indent=4)

    # Reconcile the requested list against the rules
    currSchedule = checkUnregister(courseList, studentEmail, password)
    newCourseList = checkRegistered(courseList, studentEmail, password)
    newCourseList = checkPreReqs(newCourseList, studentEmail, password)
    newCourseList = seatAvailable(newCourseList)
    newCourseList = checkTimeConflicts(newCourseList, currSchedule)

    # Take a seat in every newly added section
    for course in newCourseList:
        if course not in currSchedule:
            writeCourseDB(course["Course"], course["SectionID"], "EDIT",
                          [("AvailableSeats", "-1")], SYSTEM_USER, SYSTEM_PASS)

    currSchedule.extend(newCourseList)

    with open(_data_path('schedules.json'), 'w') as file:
        data["Students"][studentIndex]["Current"] = currSchedule
        json.dump(data, file, indent=4)
    return


def checkRegistered(courseList, studentEmail, password):
    ''' Remove courses the student is already enrolled in. '''
    newCourseList = courseList.copy()
    popIndices = []
    for courseCandidate in range(len(newCourseList)):
        scheduleInfo = readScheduleDB(studentEmail, password)
        if (newCourseList[courseCandidate] in scheduleInfo["Current"]):
            popIndices.insert(0, courseCandidate)
    for index in popIndices:
        newCourseList.pop(index)
    return(newCourseList)


def checkPreReqs(courseList, studentEmail, password):
    ''' Remove courses the student lacks the prerequisites for. '''
    newCourseList = courseList.copy()
    popIndices = []
    for courseCandidate in range(len(newCourseList)):
        scheduleInfo = readScheduleDB(studentEmail, password)
        courseInfo = readCourseDB(newCourseList[courseCandidate]["Course"])
        for prereq in courseInfo["PreReqs"]:
            if (prereq not in scheduleInfo["Completed"]):
                popIndices.insert(0, courseCandidate)
                break
    for index in popIndices:
        newCourseList.pop(index)
    return(newCourseList)


def checkUnregister(courseList, studentEmail, password):
    ''' Drop courses that are in the current schedule but not in the requested
        list, returning the seat for each dropped section. '''
    newCourseList = courseList.copy()
    popIndices = []

    scheduleInfo = readScheduleDB(studentEmail, password)
    currSchedule = scheduleInfo["Current"]
    for currCourse in range(len(currSchedule)):
        if (currSchedule[currCourse] not in newCourseList):
            writeCourseDB(currSchedule[currCourse]["Course"], currSchedule[currCourse]["SectionID"],
                          "EDIT", [("AvailableSeats", "+1")], SYSTEM_USER, SYSTEM_PASS)
            popIndices.insert(0, currCourse)
    for index in popIndices:
        currSchedule.pop(index)
    return (currSchedule)


def seatAvailable(courseList):
    ''' Keep only sections that still have a seat available. '''
    newCourseList = []
    for course in courseList:
        courseInfo = readCourseDB(course["Course"])
        hasSeat = True
        for section in courseInfo["Sections"]:
            if (section["SectionID"] == course["SectionID"]):
                try:
                    hasSeat = int(section["AvailableSeats"]) > 0
                except (TypeError, ValueError):
                    hasSeat = True
                break
        if (hasSeat):
            newCourseList.append(course)
    return (newCourseList)


def checkTimeConflicts(courseList, currSchedule):
    ''' Keep only candidate courses whose meeting times do not overlap the
        current schedule (or each other). '''
    newCourseList = []
    newCurrSchedule = currSchedule.copy()
    for candidate in courseList:
        conflict = False
        cData, cCourse, cSection = traverseCourseDB(candidate["Course"], candidate["SectionID"])
        if (cCourse == -1 or cSection in (None, -1)):
            continue
        candidateMeetings = cData["Courses"][cCourse]["Sections"][cSection]["MeetingDays"]

        for cm in candidateMeetings:
            for currCourse in newCurrSchedule:
                sData, sCourse, sSection = traverseCourseDB(currCourse["Course"], currCourse["SectionID"])
                if (sCourse == -1 or sSection in (None, -1)):
                    continue
                for sm in sData["Courses"][sCourse]["Sections"][sSection]["MeetingDays"]:
                    # Standard interval overlap on the same day
                    if (cm["Day"] == sm["Day"]
                            and cm["StartTime"] < sm["EndTime"]
                            and sm["StartTime"] < cm["EndTime"]):
                        conflict = True
                        break
                if (conflict): break
            if (conflict): break

        if (not conflict):
            newCurrSchedule.append(candidate)
            newCourseList.append(candidate)
    return (newCourseList)


''' AUTHENTICATION '''
def authSignIn(userInfo):
    username = userInfo["Email"]
    password = userInfo["Password"]

    account = readAccountDB(username)

    if (account == None):
        return {
            "Success": False,
            "Message": "Email not found"
        }

    if (account["Password"] != password):
        return {
            "Success": False,
            "Message": "Wrong password"
        }

    return {
        "Success": True,
        "Message": "Login successful",
        "Email": account["Email"],
        "Type": account["Type"]
    }


def createNewAccount(username, password, type):
    if (username == "" or password == ""):
        return {
            "Success": False,
            "Message": "Email and password are required"
        }

    if (type != "Student" and type != "Admin"):
        return {
            "Success": False,
            "Message": "Account type must be Student or Admin"
        }

    existingAccount = readAccountDB(username)

    if (existingAccount != None):
        return {
            "Success": False,
            "Message": "Email already exists"
        }

    result = writeAccountDB(username, password, type)

    return {
        "Success": True,
        "Message": result,
        "Email": username,
        "Type": type
    }
