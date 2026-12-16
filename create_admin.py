"""Promote an existing user to administrator:  python create_admin.py <username>"""
import sys
from database_setup import get_connection, initialize_database

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python create_admin.py <username>")
    initialize_database(verbose=False)
    conn = get_connection()
    cur = conn.execute("UPDATE users SET role='admin' WHERE username=?;", (sys.argv[1],))
    conn.commit()
    print("Done." if cur.rowcount else f"No user named '{sys.argv[1]}'.")
