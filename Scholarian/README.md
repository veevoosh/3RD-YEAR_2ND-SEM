# Scholarian 🎓

A web-based scholarship management system for LPU Cavite, built with Flask. Students can browse open scholarships, check eligibility, submit applications with supporting documents, and chat with an AI assistant (ScholarBot). Admins can manage scholarships, review applications, and approve or reject submissions.

---

## Features

- **Student portal** — register/login, browse scholarships, apply, upload requirements, track application status
- **Admin dashboard** — create/edit/delete scholarships with custom per-scholarship requirements, review and approve or reject applications
- **ScholarBot** — AI chat assistant powered by NVIDIA Nemotron (nvidia/nemotron-mini-4b-instruct) to answer scholarship-related questions
- **Eligibility checker** — AI-powered tool that evaluates a student's profile against open scholarships and gives personalized guidance
- **One-scholarship rule** — approving a student auto-rejects their other pending applications

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| ORM | Flask-SQLAlchemy |
| Database | MySQL (via PyMySQL) |
| AI | NVIDIA Nemotron API (OpenAI-compatible) |
| Auth | Werkzeug password hashing, Flask sessions |
| Frontend | Jinja2 templates, custom CSS |

---

## Project Structure

```
scholarian/
├── app.py                  # Main application — routes, models, AI integration
├── .env                    # Environment variables (not committed)
├── setup.sql               # Database creation and sample seed data
├── SETUP_GUIDE.md          # Quick-start instructions
├── static/
│   ├── css/
│   │   └── style.css
│   └── uploads/            # Student-uploaded requirement files (auto-created)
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

---

## Setup

### 1. Clone / place files

Put all project files under a single folder (e.g. `scholarian/`).

### 2. Create `.env`

```env
SECRET_KEY=scholarian-secret-2024
DATABASE_URL=mysql+pymysql://root:@localhost/scholario
NVIDIA_API_KEY=your_nvidia_api_key_here
```

Get a free NVIDIA API key at [https://build.nvidia.com](https://build.nvidia.com).

### 3. Install dependencies

```bash
pip install flask flask-sqlalchemy pymysql werkzeug openai python-dotenv
```

### 4. Set up the database

Open phpMyAdmin or your MySQL CLI and run `setup.sql`, then:

```bash
flask init-db
```

This creates all tables and seeds the default admin account.

### 5. Seed scholarship data (optional but recommended)

In phpMyAdmin, run the seed block from `SETUP_GUIDE.md` to populate four sample scholarships (JPL, GenTri City, Entrance, Athletic Grant) with their requirements.

### 6. Run

```bash
python app.py
```

Visit [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Default Credentials

| Role | Username | Password |
|---|---|---|
| Admin | `admin_lpu` | `admin123` |
| Student | *(register at `/register`)* | — |

---

## Database Models

| Model | Description |
|---|---|
| `User` | Login credentials and role (`applicant` or `admin`) |
| `Applicant` | Student profile linked to a user (name, student no., GPA, course, year level) |
| `Scholarship` | Scholarship listing with slots, deadline, and open/closed status |
| `Requirement` | Per-scholarship required documents |
| `Application` | A student's application for a scholarship (`draft → pending → approved/rejected`) |
| `ApplicantRequirement` | Tracks uploaded files per requirement per application |
| `ChatbotLog` | Persists all ScholarBot conversations |

---

## Key Routes

| Route | Access | Description |
|---|---|---|
| `/` | Public | Redirects to dashboard or login |
| `/register` | Public | Student registration |
| `/login` / `/logout` | Public | Auth |
| `/dashboard` | Student | Personal dashboard |
| `/scholarships` | Student | Browse open scholarships |
| `/apply/<id>` | Student | Apply and upload documents |
| `/my-applications` | Student | View application statuses |
| `/chat` | Student | ScholarBot AI chat |
| `/eligibility` | Student | AI eligibility checker |
| `/admin` | Admin | Dashboard with summary stats |
| `/admin/scholarships` | Admin | Manage scholarships |
| `/admin/applications` | Admin | Review and update applications |
| `/api/chat` | Student (POST) | ScholarBot JSON endpoint |
| `/api/check-eligibility` | Student (POST) | Eligibility check JSON endpoint |

---

## File Uploads

Uploaded requirement documents are stored at:

```
static/uploads/<application_id>/<ar_id>_<original_filename>
```

Allowed types: `pdf`, `jpg`, `jpeg`, `png`. The folder is created automatically on first upload.

---

## Notes

- Applications start as `draft` while the student uploads documents. Submitting changes the status to `pending` for admin review.
- When an admin approves an application, all other pending applications for that same student are automatically rejected.
- ScholarBot maintains a rolling 6-message history per session for context-aware replies.
- The AI chat uses a low temperature (0.2) to keep responses focused and consistent.
