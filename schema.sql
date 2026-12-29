
BEGIN;

-- Create students table
CREATE TABLE students (
    student_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
        CHECK (btrim(full_name) <> ''),
    email VARCHAR(120) UNIQUE NOT NULL
        CHECK (btrim(email) <> ''),
    program VARCHAR(100) NOT NULL
        CHECK (btrim(program) <> '')
);

-- Create courses table
CREATE TABLE courses (
    course_id SERIAL PRIMARY KEY,
    course_code VARCHAR(20) UNIQUE NOT NULL
        CHECK (btrim(course_code) <> ''),
    course_title VARCHAR(150) NOT NULL
        CHECK (btrim(course_title) <> '')
);

-- Create registrations table
CREATE TABLE registrations (
    registration_id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    course_id INTEGER NOT NULL
        REFERENCES courses(course_id)
        ON DELETE CASCADE,
    semester VARCHAR(30) NOT NULL
        CHECK (btrim(semester) <> ''),
    status VARCHAR(30) NOT NULL DEFAULT 'Registered'
        CHECK (status IN (
            'Registered', 'Pending', 'Completed',
            'Cancelled', 'Dropped'
        )),
    registered_on DATE NOT NULL DEFAULT CURRENT_DATE,
    UNIQUE (student_id, course_id, semester)
);

-- Create login accounts table (passwords are stored only as hashes)
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL
        CHECK (username <> '' AND username = lower(btrim(username))),
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('admin', 'viewer'))
);

-- Prevent duplicates that differ only by letter case
CREATE UNIQUE INDEX students_email_lower_key
    ON students (lower(email));

CREATE UNIQUE INDEX registrations_semester_lower_key
    ON registrations (student_id, course_id, lower(semester));

-- Insert sample students
INSERT INTO students (full_name, email, program) VALUES
('Jack Wilson', 'jack.wilson@example.com', 'Computer Science'),
('Alex Chen', 'alex.chen@example.com', 'Information Technology'),
('John Smith', 'john.smith@example.com', 'Software Engineering'),
('Pejman Azadi', 'pejman.azadi@example.com', 'Cloud Data Program'),
('Ali Rezaei', 'ali.rezaei@example.com', 'Computer Science'),
('Sara Mohammadi', 'sara.mohammadi@example.com', 'Information Technology');

-- Insert sample courses
INSERT INTO courses (course_code, course_title) VALUES
('420-715-VA', 'Cloud Database Servers'),
('420-LS3-AS', 'Scripting Language');

-- Insert sample registrations
INSERT INTO registrations
(student_id, course_id, semester, status) VALUES
(1, 1, 'Winter 2026', 'Registered'),
(2, 2, 'Winter 2026', 'Registered'),
(4, 1, 'Winter 2026', 'Registered');

COMMIT;
