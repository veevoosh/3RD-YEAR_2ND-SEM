-- Run this in phpMyAdmin or MySQL CLI to set up the database
-- Then run: flask init-db   (to create the SQLAlchemy tables)

CREATE DATABASE IF NOT EXISTS scholarship_sis
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE scholarship_sis;

-- SQLAlchemy will create the tables automatically via flask init-db
-- but you can also seed some sample data here after running that:

-- Sample students
INSERT INTO students (student_no, full_name, gpa, year_level, course, is_enrolled) VALUES
  ('2021-00001', 'Maria Santos',    1.75, 2, 'BS Computer Science', 1),
  ('2021-00002', 'Juan dela Cruz',  2.50, 3, 'BS Information Technology', 1),
  ('2022-00010', 'Ana Reyes',       1.25, 1, 'BS Nursing', 1);

-- Sample scholarships
INSERT INTO scholarships (name, description, min_gpa, min_year, max_year, slots, deadline) VALUES
  ('Academic Excellence Award',
   'For students with outstanding academic performance.',
   1.50, 1, 4, 10, 'March 31, 2025'),
  ('STEM Scholars Grant',
   'For STEM students with strong academic standing.',
   1.75, 2, 4, 5,  'April 15, 2025'),
  ('Financial Assistance Program',
   'Need-based aid for enrolled students.',
   3.00, 1, 4, 20, 'Rolling basis');
