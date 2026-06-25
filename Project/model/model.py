'''
CourseDB functions:
    readCourseDB(courseName) → Return specific course for more detailed viewing
    writeCourseDB(courseName, section ID, courseDetailsArr) → Add/edit/remove courses

ScheduleDB functions:
    readScheduleDB(student ID) → Return specific student schedule
    writeScheduleDB(student ID, courseList) → Overwrite/edit student schedule

AccountDB functions - More/difference function implementation if split database:
    readAccountDB(username) → return password or hashed password?
    writeAccountDB(username, password, student/admin?)
'''

import json


''' COURSE DATABASE METHODS '''
# Pass None parameter to get basic information on all courses (names)
# Up to the controller to manage multiple reads
def readCourseDB(courseName):
    with open('courses.json', 'r') as file:
        # Locate course
        data = json.load(file)
        data = data["Courses"]

        # If no specified course, return basic information for all courses
        if (courseName == None): 
            allCourses = []
            for course in data:
                allCourses.append(course["Name"])
            return(allCourses)

        # Otherwise, return all info for only the specified course
        for course in data:
            if (course["Name"] == courseName):
                return course
        return("Error: Course not found in database")
'''
readCourseDB(None)
readCourseDB("MATH 201")
readCourseDB("CS 101")
readCourseDB("ENG 220")
readCourseDB("CS 100")
'''

def traverseCourseDB(courseName, sectionID):
    with open('courses.json', 'r') as file:
        data = json.load(file)
        
        # Find matching course
        courseIndex = None
        for i in range (len(data["Courses"])):
            if (data["Courses"][i]["Name"] == courseName):
                courseIndex = i
                break
        if (courseIndex == None): return data, -1, None
        if (sectionID == None): return data, courseIndex, None

        # Find matching section
        sectionIndex = None
        for i in range (len(data["Courses"][courseIndex]["Sections"])):
            if (data["Courses"][courseIndex]["Sections"][i]["SectionID"] == sectionID):
                sectionIndex = i
                break
        if (sectionIndex == None): return data, courseIndex, -1
        return data, courseIndex, sectionIndex

def writeCourseDB(courseName, sectionID, writeType, courseDetailsArr):
    # Check if the courseName and sectionID pair is already defined
    data, courseIndex, sectionIndex = traverseCourseDB(courseName, sectionID)
    if (writeType == "EDIT" or writeType == "REMOVE"):
        if (courseIndex == -1): return ("Error: Removal or Edit target course not in database")
        elif (sectionIndex == -1): return ("Error: Removal or Edit target section not in database")
    elif (writeType == "ADD"):
        if (courseIndex != -1 and sectionIndex == None): return ("Error: Course Name already in database")
        elif (courseIndex != -1 and sectionIndex != -1): return ("Error: Section ID already in database")

    if (writeType == "ADD"):
        # Add course template only
        if (sectionID == None):
            template = {
                "Name": courseName,
                "Description": "Description",
                "PreReqs": [],
                "Sections": []
            }
            # Write the new course and return from here
            with open('courses.json', "w") as file:
                data["Courses"].append(template)
                file.seek(0)
                json.dump(data, file, indent=4)
            return

        # Add section template only
        else:
            template = {
                        "SectionID": sectionID,
                        "Professor": "Professor",
                        "Location": "Location",
                        "MaxSeats": "Max Seats",
                        "AvailableSeats": "Remaining Seats",
                        "MeetingDays": []
                    }
            # Write the new section and return from here
            with open('courses.json', "w") as file:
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
                # If changing section ID, check that it is available
                if (key == "SectionID"):
                    data, courseIndex, sectionIndex = traverseCourseDB(courseName, sectionID)
                    if (sectionIndex != -1): return ("Error: Section ID already in database")
                data["Courses"][courseIndex]["Sections"][sectionIndex][key] = value
        
        with open('courses.json', "w") as file:
            json.dump(data, file, indent=4)
        return


    elif (writeType == "REMOVE"):
        # Removing Course
        if (sectionIndex == None): data["Courses"].pop(courseIndex)
        # Removing Section
        elif (sectionIndex != None): data["Courses"][courseIndex]["Sections"].pop(sectionIndex)

    # indent this backwards and should work already for edit and remove, now just for add
        with open('courses.json', "w") as file:
            json.dump(data, file, indent=4)
    return
#writeCourseDB("CS 101", 1240, "REMOVE", None)
#writeCourseDB("CS 101", None, "REMOVE", None)
#writeCourseDB("SOC 300", 9999, "REMOVE", None)
#writeCourseDB("SOC 300", None, "ADD", None)
#writeCourseDB("SOC 300", 9999, "ADD", None)
#writeCourseDB("SOC 300", None, "EDIT", [("Description", "Advanced Sociology"), ("PreReqs", ["SOC 200"])])
#writeCourseDB("SOC 300", 9999, "EDIT", [("SectionID", 5000), ("Professor", "George Foreman"), ("Location", "Liberal Arts 200"), ("MaxSeats", 50), ("AvailableSeats", 10)])
#writeCourseDB("SOC 300", 5000, "EDIT", [("MeetingDays", [{"Day": "Monday", "Start": 1015, "End": 1200}, {"Day": "Wednesday", "Start": 1015, "End": 1200}]   )])

''' ACCOUNT DATABASE METHODS '''
def readAccountDB(username):
    with open('accounts.json', 'r') as file:
        data = json.load(file)
        data = data["Accounts"]

        for account in data:
            if (account["Email"] == username):
                return account

# If implementing changing password feature,  need to check passwords and add extra paramters in this method
def writeAccountDB(username, password, type):
    data = None,
    userIndex = -1

    # Find if username is already used
    with open('accounts.json', 'r') as file:
        data = json.load(file)

        for i in range(len(data["Accounts"])):
            if (data["Accounts"][i]["Email"] == username):
                userIndex = i
                break
    
    with open('accounts.json', 'w') as file:
        # Change password on existing account <---- Examine this
        if (userIndex != -1):
            data["Accounts"][userIndex]["Password"] = password
            json.dump(data, file, indent=4)
            return ("Password changed")
        
        # Create new account
        else:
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
#writeAccountDB("johndoe3591@school.org", "Zombie123")
#writeAccountDB("marrypoppins@school.org", "mygreatpass")

''' SCHEDULE DATABASE METHODS '''
def readScheduleDB(studentEmail):
    with open('schedules.json', 'r') as file:
        data = json.load(file)
        data = data["Students"]

        for student in data:
            if (student["Email"] == studentEmail):
                return student
        return ("Error: Student schedule not in database")

''' Need to include checks on writing schedules:
checkTimeConflicts()
checkPreReqs()
checkSeats() --> Needs to also subtract seats
'''
def writeScheduleDB(studentEmail, courseList):
    data = None,
    studentIndex = -1

    # Find if student already has schedule
    with open('schedules.json', 'r') as file:
        data = json.load(file)

        for i in range(len(data["Students"])):
            if (data["Students"][i]["Email"] == studentEmail):
                studentIndex = i
                break

    with open('schedules.json', 'w') as file:
        # If student doesn't have existing schedule in database, set up template first
        if (studentIndex == -1):
            template = {
                "Email": studentEmail,
                "Completed": [],
                "Current": []
            }
            data["Students"].append(template)
            # Index must be at the end
            studentIndex = len(data["Students"])-1

        # Update an existing schedule
        data["Students"][studentIndex]["Current"] = courseList
        json.dump(data, file, indent=4)
    return
#writeScheduleDB("johndoe3591@school.org", [{"Course": "MATH 201", "SectionID": 2315}, {"Course": "HIST 110", "SectionID": 5284}])
#writeScheduleDB("bobross1999@school.org", [{"Course": "HIST 110", "SectionID": 5284}])