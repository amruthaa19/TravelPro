from getpass import getpass
from database_setup import get_connection, initialize_database
from utils.helpers import hash_password

initialize_database(verbose=False)

username = input("Username to reset: ").strip()
password = getpass("Enter new password: ")

if not password:
    print("Password cannot be empty.")
else:
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE users SET password_hash = ? WHERE username = ?",
            (hash_password(password), username)
        )
        conn.commit()

        if cur.rowcount:
            print("Password updated successfully.")
        else:
            print(f"No user named '{username}' found.")
    finally:
        conn.close()