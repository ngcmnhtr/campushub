-- Upgrade a database created before the case-insensitive unique indexes.
-- New databases created from schema.sql do not need this file.
--
-- If existing records are duplicates once cleaned, a statement fails with
-- a unique violation and nothing is changed. Resolve them, then run again.

BEGIN;

UPDATE students
SET email = lower(btrim(email))
WHERE email <> lower(btrim(email));

UPDATE registrations
SET semester = initcap(regexp_replace(btrim(semester), '\s+', ' ', 'g'))
WHERE semester <> initcap(regexp_replace(btrim(semester), '\s+', ' ', 'g'));

CREATE UNIQUE INDEX students_email_lower_key
    ON students (lower(email));

CREATE UNIQUE INDEX registrations_semester_lower_key
    ON registrations (student_id, course_id, lower(semester));

COMMIT;
