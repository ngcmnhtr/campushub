
import os
import psycopg
from dotenv import load_dotenv

load_dotenv()

with psycopg.connect(
    os.getenv("DATABASE_URL"),
    connect_timeout=5
) as conn:

    with conn.cursor() as cur:

        cur.execute("SELECT current_database(), current_user;")
        print("Connection successful!")
        print(cur.fetchone())

        cur.execute("SELECT COUNT(*) FROM students;")
        print("Total students:", cur.fetchone()[0])

        cur.execute("SELECT COUNT(*) FROM courses;")
        print("Total courses:", cur.fetchone()[0])

        cur.execute("SELECT COUNT(*) FROM registrations;")
        print("Total registrations:", cur.fetchone()[0])
