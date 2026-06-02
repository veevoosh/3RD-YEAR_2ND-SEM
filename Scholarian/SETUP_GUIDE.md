# Scholarian — Setup Guide
## How to run the project and take screenshots

### Folder Structure (put everything here)
```
scholarian/
├── app.py
├── .env
├── setup.sql
├── static/
│   └── css/
│       └── style.css
└── templates/
    ├── base.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── scholarships.html
    ├── apply.html
    ├── my_applications.html
    ├── requirements.html
    ├── chat.html
    ├── eligibility.html
    └── admin/
        ├── dashboard.html
        ├── scholarships.html
        ├── scholarship_form.html
        └── applications.html
```

### Step 1 — Create your .env file
Create a file named `.env` in the same folder as `app.py`:
```
SECRET_KEY=scholarian-secret-2024
DATABASE_URL=mysql+pymysql://root:@localhost/scholario
NVIDIA_API_KEY=your_nvidia_api_key_here
```

### Step 2 — Install dependencies
```bash
pip install flask flask-sqlalchemy pymysql werkzeug openai python-dotenv
```

### Step 3 — Set up the database
1. Open phpMyAdmin or MySQL CLI
2. Run `setup.sql` to create the database
3. Then run: `flask init-db`
   This creates all tables and adds the admin user.

### Step 4 — Seed the scholarship data
In phpMyAdmin, run this after `flask init-db`:
```sql
USE scholario;

INSERT INTO scholarships (name, description, slots_available, deadline, status) VALUES
('JPL (Jose P. Laurel) Scholarship', '100% tuition + misc fees. For currently enrolled students with GPA ≤ 1.75, no failing grades.', 10, '2026-05-30', 'open'),
('GenTri City Scholarship', '100% tuition + misc fees. Must be GenTri resident with GPA ≤ 2.25. LPU entrance exam required.', 10, '2026-05-30', 'open'),
('Entrance Scholarship', 'Partial tuition discount for incoming freshmen with honors.', 20, '2026-06-15', 'open'),
('Athletic Grant', 'For varsity athletes with coach recommendation and passed tryout.', 5, '2026-06-01', 'open');

INSERT INTO requirements (scholarship_id, requirement_name, description) VALUES
(1, 'Certificate of Grades (1st Semester)', 'Certified true copy from Registrar'),
(1, 'Certificate of Good Moral Character', 'From Student Affairs Office (SAO)'),
(1, 'Certificate of Grades (2nd Semester)', 'Required for renewal'),
(1, '2x2 ID Photo', 'White background, formal attire'),
(2, 'Proof of Residency', 'Barangay certificate or similar'),
(2, 'Certificate of Grades', 'Latest grades'),
(2, 'LPU Entrance Exam Result', 'Official result slip');
```

### Step 5 — Run the app
```bash
python app.py
```
Go to: http://127.0.0.1:5000

### Login credentials
- **Admin:** username `admin_lpu` / password `admin123`
- **Student:** Register a new account at /register

### Screenshots to take for Week 2 Docs
1. **Dashboard** — Log in as student, go to /dashboard
2. **Core Module (Scholarships CRUD)** — Log in as admin, go to /admin/scholarships
3. **AI Feature in Action** — Go to /chat (ScholarBot), type a message
4. **Any Other Notable Screen** — Admin applications page or eligibility checker
