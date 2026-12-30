
# CampusHub

### College Registration Management System

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![HTML](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white)
![CSS](https://img.shields.io/badge/CSS3-1572B6?logo=css3&logoColor=white)

## Project Overview

CampusHub is a database-driven web application designed
to help college administrators manage students, courses,
and course registrations.

The application combines relational database management,
backend development, data analytics, and business reporting
within a responsive web interface.

The project originated from an academic database laboratory
and was extended with additional features to demonstrate
practical business information system development.

## Dashboard

![CampusHub Dashboard](screenshots/dashboard.png)

## Key Features

### Student Management

- Create and view student records.
- Validate student information.
- Prevent duplicate email addresses.

### Course Management

- Create and view college courses.
- Enforce unique course codes.
- Maintain course information.

### Registration Management

- Create, read, update, and delete registrations.
- Associate students with courses.
- Manage registration semesters and statuses.
- Prevent duplicate registrations.

### Dynamic Dashboard

- Show how many registrations need a decision.
- List the oldest pending registrations, with a review link for admins.
- Total registrations by status, linked to the filtered list.
- Compare courses by status in a course ledger.
- Retrieve every figure from PostgreSQL on each visit.

### Search and Filtering

- Search by student name.
- Search by course code or course title.
- Filter by semester.
- Filter by registration status.
- Combine multiple search conditions.
- Display matching record counts.

### Business Reporting

- Export registration records to CSV.
- Export records matching active filters.
- Support further analysis in Excel and Power BI.

### Security and Data Integrity

- Login required, with admin and read-only roles.
- Passwords stored as salted hashes.
- Environment-based database configuration.
- Parameterized SQL queries.
- CSRF protection for form submissions.
- Server-side input validation.
- Database integrity constraints.
- Basic spreadsheet formula injection mitigation.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend application logic |
| Flask | Web framework |
| PostgreSQL | Relational database |
| Psycopg | Python database connectivity |
| SQL | Database queries and analytics |
| Jinja2 | Dynamic HTML templates |
| HTML5 | Website structure |
| CSS3 | Responsive interface |
| GitHub Desktop | Version control |
| VS Code | Development environment |

## System Architecture

```mermaid
flowchart TB
    browser["Presentation layer<br/>Web browser<br/>127.0.0.1:5000"]
    flask["Application layer<br/>Python + Flask + Jinja"]
    psycopg["Database adapter<br/>Psycopg 3"]
    db[("Data layer<br/>PostgreSQL: campushub_db<br/>students, courses,<br/>registrations, users")]

    browser <-->|"HTTP GET / POST"| flask
    flask <-->|"SQL + parameters"| psycopg
    psycopg <-->|"TCP | localhost:4314"| db
```

The application follows a three-layer architecture:

1. Presentation layer: HTML, CSS, and Jinja2 templates.
2. Application layer: Python and Flask.
3. Data layer: PostgreSQL relational database.

Psycopg provides connectivity between the application
and the database.

## Database Design

```mermaid
erDiagram
    students ||--o{ registrations : has
    courses ||--o{ registrations : has

    students {
        serial student_id PK
        varchar full_name
        varchar email UK
        varchar program
    }
    courses {
        serial course_id PK
        varchar course_code UK
        varchar course_title
    }
    registrations {
        serial registration_id PK
        integer student_id FK
        integer course_id FK
        varchar semester
        varchar status
        date registered_on
    }
    users {
        serial user_id PK
        varchar username UK
        text password_hash
        varchar role
    }
```

PK marks a primary key, FK a foreign key, and UK a unique value.
A student can register for a course only once per semester.

The users table stores login accounts and is not linked to the
other tables. The registration data has three main entities:

| Entity | Description |
|---|---|
| Students | Stores student information |
| Courses | Stores course information |
| Registrations | Associates students with courses |

The Registrations table resolves the many-to-many
relationship between Students and Courses.

Database integrity is maintained through:

- Primary keys
- Foreign keys
- UNIQUE constraints
- NOT NULL constraints
- CHECK constraints
- Cascading deletion rules

## SQL Concepts Demonstrated

- CREATE TABLE
- SELECT
- INSERT
- UPDATE
- DELETE
- INNER JOIN
- LEFT JOIN
- COUNT
- GROUP BY
- ORDER BY
- DISTINCT
- WHERE
- ILIKE
- Parameterized queries
- Transaction management

## Application Screenshots

### Student Management

![Students](screenshots/students.png)

### Course Management

![Courses](screenshots/courses.png)

### Registration Management

![Registrations](screenshots/registrations.png)

### Search and Filtering

![Search and Filters](screenshots/search-filters.png)

### Add Registration

![Add Registration](screenshots/add-registration.png)

### Edit Registration

![Edit Registration](screenshots/edit-registration.png)

### CSV Reporting

![CSV Export](screenshots/csv-export.png)

## Installation Guide

### Prerequisites

- Python
- PostgreSQL
- Git or GitHub Desktop

### 1. Clone the Repository

Clone this repository using GitHub Desktop
or download the project files.

### 2. Create a Virtual Environment

On Windows:

```cmd
py -m venv venv
venv\Scripts\activate.bat
```

### 3. Install Dependencies

```cmd
python -m pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Create a PostgreSQL application user and a database
named campushub_db.

Ensure the application user owns the database
or has the required permissions.

Connect to campushub_db using the application user
and execute schema.sql to initialize the database.

If you created the database with an earlier version,
execute the files in the migrations folder instead, in
number order, skipping any you have already run.

### 5. Configure Environment Variables

Copy .env.example to .env.

Configure the database connection and secret key
using your local PostgreSQL credentials.

Example:

```env
DATABASE_URL=postgresql://your_user:your_password@localhost:5432/campushub_db
SECRET_KEY=your_random_secret_key
```

Replace the username, password, port, and secret key
with your own configuration.

The development environment used a custom
PostgreSQL port of 4314.

Never commit the .env file to version control.

### 6. Test Database Connectivity

```cmd
python test_connection.py
```

### 7. Create Login Accounts

Each command prompts for a password of at least 12 characters.

```cmd
python -m flask --app app create-user your_admin_name --role admin
python -m flask --app app create-user your_viewer_name --role viewer
```

Admins can add, edit, and delete records. Viewers can only
browse, search, and export them.

To reset a forgotten password, delete the account's row from the
users table and create the account again.

### 8. Run the Application

```cmd
python app.py
```

Open the application in your browser:

http://127.0.0.1:5000

## Business Value

CampusHub demonstrates how database technology can
support administrative activities and business decisions.

The system centralizes student and registration data,
reduces manual record management, improves data consistency,
and supports reporting through SQL analytics and CSV exports.

## Learning Outcomes

This project demonstrates practical experience with:

- Relational database modeling
- Database integrity management
- Backend application development
- Business information systems
- Data visualization
- Business reporting
- Software testing
- Version control
- Technical documentation

## Original Project Extensions

The following features were added beyond the
academic reference laboratory with AI-assisted development:

- CampusHub branding and responsive interface
- Separate development database
- Dynamic management dashboard
- SQL enrollment analytics
- Registration search and filtering
- Registration status markers
- Filtered CSV export
- Portfolio documentation

## Future Improvements

- Login rate limiting
- Student and course editing
- Pagination for large datasets
- Automated integration testing
- Production deployment

## Academic Acknowledgment

The initial application was developed as part of
an academic database laboratory.

The original laboratory materials and reference code
belong to their respective authors.

Additional functionality was developed as an
AI-assisted personal learning and portfolio exercise.

## Project Status

Functional local development prototype.

This application is intended for educational and
portfolio demonstration purposes. It is not intended
to store real student records in a production environment.
