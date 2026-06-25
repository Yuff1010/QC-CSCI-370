"""
Backend admin-account creator.

Public sign-up (the website) can only create Student accounts. Admin accounts
are provisioned here, from the server side, by running this script. It reuses
the same model function the rest of the app uses, so the new admin is written
to model/accounts.json in exactly the same format.

Usage (from the project root):
    python create_admin.py <email> <password>

Example:
    python create_admin.py dean@school.org SuperSecret123
"""

import sys

from model import model as db_model


def main():
    if len(sys.argv) != 3:
        print("Usage: python create_admin.py <email> <password>")
        sys.exit(1)

    email, password = sys.argv[1], sys.argv[2]
    result = db_model.createNewAccount(email, password, "Admin")

    if result["Success"]:
        print(f"Admin account created: {email}")
    else:
        print(f"Could not create admin: {result['Message']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
