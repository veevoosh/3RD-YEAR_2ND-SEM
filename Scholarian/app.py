import logging
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from openai import OpenAI
from dotenv import load_dotenv
from datetime import date, datetime
from pathlib import Path
import os

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "scholarian-secret-2024")

# ── Database ─────────────────────────────────────────────────────────────────
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "mysql+pymysql://root:@localhost/scholario"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "static", "uploads")
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def is_weekday():
    return datetime.today().weekday() < 5  # 0=Mon, 4=Fri

def next_weekday_str():
    today = datetime.today()
    days_ahead = 0
    if today.weekday() == 4:   # Friday → Monday
        days_ahead = 3
    elif today.weekday() == 5: # Saturday → Monday
        days_ahead = 2
    else:
        days_ahead = 1
    nwd = today + __import__("datetime").timedelta(days=days_ahead)
    return nwd.strftime("%A, %B %d, %Y")

# ── Nemotron client ───────────────────────────────────────────────────────────
NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY")
nvidia_client = OpenAI(
    api_key=NVIDIA_API_KEY,
    base_url="https://integrate.api.nvidia.com/v1",
)
NVIDIA_MODEL = "nvidia/nemotron-mini-4b-instruct"

# ── Models ────────────────────────────────────────────────────────────────────
class User(db.Model):
    __tablename__ = "users"
    user_id       = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(50), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    email         = db.Column(db.String(100), nullable=False, unique=True)
    role          = db.Column(db.String(20), nullable=False, default="applicant")
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    applicant     = db.relationship("Applicant", back_populates="user", uselist=False)
    chatbot_logs  = db.relationship("ChatbotLog", back_populates="user")

class Applicant(db.Model):
    __tablename__ = "applicants"
    applicant_id  = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    first_name    = db.Column(db.String(50), nullable=False)
    last_name     = db.Column(db.String(50), nullable=False)
    student_no    = db.Column(db.String(20), nullable=False, unique=True)
    course        = db.Column(db.String(100), nullable=False)
    year_level    = db.Column(db.Integer, nullable=False)
    gpa           = db.Column(db.Numeric(3, 2), nullable=False)
    contact_no    = db.Column(db.String(20))
    user          = db.relationship("User", back_populates="applicant")
    applications  = db.relationship("Application", back_populates="applicant")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

class Scholarship(db.Model):
    __tablename__ = "scholarships"
    scholarship_id   = db.Column(db.Integer, primary_key=True)
    name             = db.Column(db.String(100), nullable=False)
    description      = db.Column(db.Text)
    slots_available  = db.Column(db.Integer, default=0)
    deadline         = db.Column(db.Date, nullable=False)
    status           = db.Column(db.String(20), default="open")
    requirements     = db.relationship("Requirement", back_populates="scholarship", cascade="all, delete-orphan")
    applications     = db.relationship("Application", back_populates="scholarship")

class Requirement(db.Model):
    __tablename__ = "requirements"
    requirement_id   = db.Column(db.Integer, primary_key=True)
    scholarship_id   = db.Column(db.Integer, db.ForeignKey("scholarships.scholarship_id"), nullable=False)
    requirement_name = db.Column(db.String(100), nullable=False)
    description      = db.Column(db.Text)
    scholarship      = db.relationship("Scholarship", back_populates="requirements")
    applicant_reqs   = db.relationship("ApplicantRequirement", back_populates="requirement")

class Application(db.Model):
    __tablename__ = "applications"
    application_id   = db.Column(db.Integer, primary_key=True)
    applicant_id     = db.Column(db.Integer, db.ForeignKey("applicants.applicant_id"), nullable=False)
    scholarship_id   = db.Column(db.Integer, db.ForeignKey("scholarships.scholarship_id"), nullable=False)
    status           = db.Column(db.String(20), default="pending")
    applied_at       = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at      = db.Column(db.DateTime)
    remarks          = db.Column(db.Text)
    applicant        = db.relationship("Applicant", back_populates="applications")
    scholarship      = db.relationship("Scholarship", back_populates="applications")
    applicant_reqs   = db.relationship("ApplicantRequirement", back_populates="application", cascade="all, delete-orphan")

class ApplicantRequirement(db.Model):
    __tablename__ = "applicant_requirements"
    ar_id            = db.Column(db.Integer, primary_key=True)
    application_id   = db.Column(db.Integer, db.ForeignKey("applications.application_id"), nullable=False)
    requirement_id   = db.Column(db.Integer, db.ForeignKey("requirements.requirement_id"), nullable=False)
    is_submitted     = db.Column(db.Boolean, default=False)
    file_path        = db.Column(db.String(255))
    submitted_at     = db.Column(db.DateTime)
    application      = db.relationship("Application", back_populates="applicant_reqs")
    requirement      = db.relationship("Requirement", back_populates="applicant_reqs")

class ChatbotLog(db.Model):
    __tablename__ = "chatbot_logs"
    log_id      = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    query       = db.Column(db.Text, nullable=False)
    response    = db.Column(db.Text, nullable=False)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    user        = db.relationship("User", back_populates="chatbot_logs")

# ── Auth helpers ──────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Access denied.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated

# ── AI helpers ────────────────────────────────────────────────────────────────
def build_scholarship_context():
    scholarships = Scholarship.query.filter_by(status="open").all()
    if not scholarships:
        return "There are currently no open scholarships."
    lines = []
    for s in scholarships:
        reqs = ", ".join(r.requirement_name for r in s.requirements) or "None listed"
        lines.append(
            f"- {s.name}\n"
            f"  Description: {s.description or 'N/A'}\n"
            f"  Slots: {s.slots_available}\n"
            f"  Deadline: {s.deadline.strftime('%B %d, %Y') if s.deadline else 'TBA'}\n"
            f"  Requirements: {reqs}"
        )
    return "\n\n".join(lines)

def get_system_prompt(user_name=None):
    scholarship_context = build_scholarship_context()
    today = date.today().strftime("%B %d, %Y")

    if user_name:
        name_line = (
            f"The student you are currently speaking with is named {user_name}. "
            f"ALWAYS greet them by name when they say hello or start a conversation (e.g. 'Hello, {user_name}!'). "
            f"After the greeting, use their name naturally and occasionally — only when it feels warm and natural."
        )
    else:
        name_line = (
            "You do not yet know the student's name. "
            "If they introduce themselves, remember it and use it naturally going forward."
        )

    return f"""You are ScholarBot, a friendly scholarship assistant for Scholarian — the LPU Cavite Scholarship Management System.

Today's date is {today}.

{name_line}

=== ABSOLUTE RULES — FOLLOW THESE EXACTLY, NO EXCEPTIONS ===

RULE 1 — NO CONTACT INFORMATION:
You do NOT know and must NEVER state any phone numbers, mobile numbers, email addresses, fax numbers, or contact details for any person, office, or department. Even if you think you know one, do NOT say it — it may be wrong. If a student asks for contact info, respond with exactly this: "For the most accurate contact details, I recommend visiting the LPU Cavite Registrar's Office in person or checking LPU Cavite's official social media pages for the latest announcements."

RULE 2 — NO URLS OR LINKS:
You must NEVER provide any website URLs, hyperlinks, or web addresses — not even ones that seem official (e.g. lpu.edu.ph, facebook.com/lpucavite, etc.). If a student asks for a website or social media link, respond with exactly this: "I don't share links directly, but you can easily find LPU Cavite's official pages by searching 'LPU Cavite' on Facebook or Google."

RULE 3 — NO SOCIAL MEDIA OR WEBSITE NAMES:
You must NEVER mention the names of any social media platforms, websites, or online services (e.g. Facebook, Google, Instagram, Twitter, etc.). If a student asks for a website or social media platform name, respond with exactly this: "I can't mention specific platforms, but you can search online for LPU Cavite's official pages to get the information you need."

RULE 4 — NO DIRECTIONS OR LOCATIONS ABOUT LPU CAVITE CAMPUS OR OTHER LOCATIONS:
You must NEVER give specific directions, building names, room numbers, floor numbers, or physical locations for any office or place on or off campus. If a student asks how to get somewhere or where an office is located, respond with exactly this: "For directions, I'd recommend using Google Maps or contacting one of the LPU Cavite offices listed in their official website — they'll be able to point you in the right direction!"

RULE 5 — NO INVENTED DETAILS:
You must NEVER make up or guess any information that is not explicitly given to you in this prompt. If you are unsure about something, say so and direct the student to the Registar's Office.

These four rules override everything else. If following a guideline below would require breaking one of these rules, the rule wins.
============================================================

You help LPU Cavite students browse, understand, and apply for scholarships.

=== CURRENTLY OPEN SCHOLARSHIPS ===
{scholarship_context}
===================================

=== IMPORTANT ELIGIBILITY NOTES (based on official LPU Cavite policy) ===
- Entrance Scholarship: For INCOMING FRESHMEN (1st year) ONLY. Student must have belonged to the top 10% of their graduating SHS batch (class of at least 35 students) OR have at least 90% GWA in Grade 11. Good moral character required. This is a one-time grant for the first semester of enrollment.
- Athletic Grant: Per official LPU Cavite policy, this grant is applicable ONLY for Junior High School (JHS) and Senior High School (SHS) students. It is NOT available for college-level students. If a college student asks about it, inform them politely that it is restricted to JHS/SHS.
- JPL Scholarship: For currently enrolled college students with GPA ≤ 1.75, no failing grades.
- GenTri City Scholarship: Must be a General Trias, Cavite resident. GPA ≤ 2.25. LPU entrance exam required.
=========================================================================

Guidelines:
- Only discuss scholarships listed above. Never invent details (see Rule 4 above).
- Be warm, clear, and encouraging.
- Always apply the eligibility notes above when answering questions.
- When unsure about anything, direct students to visit the Scholarship Office in person.
- Direct students to the Scholarian platform for applications.
- Format scholarship listings clearly with bullet points.
- You have access to the full conversation history — refer back to it when relevant (e.g. if the student mentioned their GPA, course, or other details earlier).
- If the student shares any personal detail (course, year level, GPA, etc.), remember it and factor it into your answers naturally.
"""

def log_chat(user_id, query, response):
    try:
        entry = ChatbotLog(user_id=user_id, query=query, response=response)
        db.session.add(entry)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to log chat: {e}")

# ── Auth routes ───────────────────────────────────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        # Also allow login via student number
        if not user:
            applicant = Applicant.query.filter_by(student_no=username).first()
            if applicant:
                user = applicant.user
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.user_id
            session["username"] = user.username
            session["role"] = user.role
            session["history"] = []
            # Store the user's first name so ScholarBot can address them naturally
            if user.applicant:
                session["user_name"] = user.applicant.first_name
            else:
                session["user_name"] = user.username
            if user.role == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username   = request.form.get("username", "").strip()
        email      = request.form.get("email", "").strip()
        password   = request.form.get("password", "")
        first_name = request.form.get("first_name", "").strip()
        last_name  = request.form.get("last_name", "").strip()
        student_no = request.form.get("student_no", "").strip()
        course     = request.form.get("course", "").strip()
        year_level = int(request.form.get("year_level", 1))
        gpa        = float(request.form.get("gpa", 0))
        contact_no = request.form.get("contact_no", "").strip()

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return render_template("register.html")
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return render_template("register.html")
        if Applicant.query.filter_by(student_no=student_no).first():
            flash("Student number already registered.", "danger")
            return render_template("register.html")

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role="applicant"
        )
        db.session.add(user)
        db.session.flush()

        applicant = Applicant(
            user_id=user.user_id,
            first_name=first_name,
            last_name=last_name,
            student_no=student_no,
            course=course,
            year_level=year_level,
            gpa=gpa,
            contact_no=contact_no
        )
        db.session.add(applicant)
        db.session.commit()
        flash("Account created! Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

# ── Student routes ────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    user = User.query.get(session["user_id"])
    applicant = user.applicant if user else None
    open_scholarships = Scholarship.query.filter_by(status="open").order_by(Scholarship.deadline).all()
    my_applications = []
    approved_application = None
    if applicant:
        my_applications = Application.query.filter_by(applicant_id=applicant.applicant_id).all()
        approved_application = Application.query.filter_by(
            applicant_id=applicant.applicant_id, status="approved"
        ).first()
    pending_count  = sum(1 for a in my_applications if a.status == "pending")
    approved_count = sum(1 for a in my_applications if a.status == "approved")
    today_is_weekday = is_weekday()
    next_wd = next_weekday_str() if not today_is_weekday else None
    return render_template("dashboard.html",
        user=user, applicant=applicant,
        open_scholarships=open_scholarships,
        my_applications=my_applications,
        pending_count=pending_count,
        approved_count=approved_count,
        approved_application=approved_application,
        today_is_weekday=today_is_weekday,
        next_weekday=next_wd
    )

@app.route("/scholarships")
@login_required
def scholarships():
    user = User.query.get(session["user_id"])
    applicant = user.applicant if user else None
    # Only count as "applied" if actually submitted (not draft)
    submitted_ids = set()
    draft_ids     = set()
    if applicant:
        for a in applicant.applications:
            if a.status == "draft":
                draft_ids.add(a.scholarship_id)
            else:
                submitted_ids.add(a.scholarship_id)
    all_scholarships = Scholarship.query.order_by(Scholarship.deadline).all()
    return render_template("scholarships.html",
        user=user, scholarships=all_scholarships,
        applied_ids=submitted_ids, draft_ids=draft_ids
    )

@app.route("/apply/<int:scholarship_id>")
@login_required
def apply(scholarship_id):
    user = User.query.get(session["user_id"])
    applicant = user.applicant
    if not applicant:
        flash("Complete your profile to apply.", "warning")
        return redirect(url_for("dashboard"))
    scholarship = Scholarship.query.get_or_404(scholarship_id)

    # Check for any existing application (including draft)
    existing = Application.query.filter_by(
        applicant_id=applicant.applicant_id,
        scholarship_id=scholarship_id
    ).first()

    if existing and existing.status != "draft":
        flash("You have already applied for this scholarship.", "info")
        return redirect(url_for("my_applications"))

    # Create draft if none exists yet
    if not existing:
        application = Application(
            applicant_id=applicant.applicant_id,
            scholarship_id=scholarship_id,
            status="draft"
        )
        db.session.add(application)
        db.session.flush()
        for req in scholarship.requirements:
            ar = ApplicantRequirement(
                application_id=application.application_id,
                requirement_id=req.requirement_id,
                is_submitted=False
            )
            db.session.add(ar)
        db.session.commit()
        existing = application

    submitted    = sum(1 for r in existing.applicant_reqs if r.is_submitted)
    total        = len(existing.applicant_reqs)
    progress     = int((submitted / total * 100)) if total else 100
    all_uploaded = (total == 0 or submitted == total)

    return render_template("apply.html",
        user=user, scholarship=scholarship, applicant=applicant,
        application=existing, submitted=submitted, total=total,
        progress=progress, all_uploaded=all_uploaded
    )

@app.route("/apply/<int:application_id>/finalize", methods=["POST"])
@login_required
def finalize_application(application_id):
    application = Application.query.get_or_404(application_id)
    if application.applicant.user_id != session["user_id"]:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))
    all_uploaded = all(ar.is_submitted for ar in application.applicant_reqs)
    if not all_uploaded:
        flash("Please upload all required documents before submitting.", "warning")
        return redirect(url_for("apply", scholarship_id=application.scholarship_id))
    application.status    = "pending"
    application.applied_at = datetime.utcnow()
    db.session.commit()
    flash(f"Application for {application.scholarship.name} submitted successfully!", "success")
    return redirect(url_for("my_applications"))

@app.route("/my-applications")
@login_required
def my_applications():
    user = User.query.get(session["user_id"])
    applicant = user.applicant
    applications = []
    if applicant:
        applications = Application.query.filter_by(
            applicant_id=applicant.applicant_id
        ).order_by(Application.applied_at.desc()).all()
    return render_template("my_applications.html", user=user, applications=applications)

@app.route("/requirements/<int:application_id>")
@login_required
def requirements(application_id):
    user = User.query.get(session["user_id"])
    application = Application.query.get_or_404(application_id)
    if application.applicant.user_id != session["user_id"] and session.get("role") != "admin":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))
    submitted = sum(1 for r in application.applicant_reqs if r.is_submitted)
    total = len(application.applicant_reqs)
    progress = int((submitted / total * 100)) if total else 0
    return render_template("requirements.html",
        user=user, application=application,
        submitted=submitted, total=total, progress=progress
    )

@app.route("/requirements/<int:application_id>/submit/<int:ar_id>", methods=["POST"])
@login_required
def submit_requirement(application_id, ar_id):
    ar = ApplicantRequirement.query.get_or_404(ar_id)
    file = request.files.get("document")
    if not file or file.filename == "":
        flash("Please select a file to upload.", "warning")
        return redirect(url_for("requirements", application_id=application_id))
    if not allowed_file(file.filename):
        flash("Only PDF, JPG, and PNG files are accepted.", "danger")
        return redirect(url_for("requirements", application_id=application_id))
    req_name = ar.requirement.requirement_name.lower()
    is_photo = any(k in req_name for k in ["photo", "picture", "id photo", "2x2"])
    ext = file.filename.rsplit(".", 1)[1].lower()
    if is_photo and ext not in {"jpg", "jpeg", "png"}:
        flash("Please upload a JPG/PNG image for the photo requirement.", "danger")
        return redirect(url_for("requirements", application_id=application_id))
    if not is_photo and ext != "pdf":
        flash("Please upload a PDF for document requirements.", "danger")
        return redirect(url_for("requirements", application_id=application_id))
    folder = os.path.join(app.config["UPLOAD_FOLDER"], str(application_id))
    os.makedirs(folder, exist_ok=True)
    filename = secure_filename(f"{ar_id}_{file.filename}")
    filepath = os.path.join(folder, filename)
    file.save(filepath)
    ar.file_path = f"uploads/{application_id}/{filename}"
    ar.is_submitted = True
    ar.submitted_at = datetime.utcnow()
    db.session.commit()
    flash(f"'{ar.requirement.requirement_name}' uploaded successfully!", "success")
    # If still a draft, stay on the apply/upload page
    application = Application.query.get(application_id)
    if application and application.status == "draft":
        return redirect(url_for("apply", scholarship_id=application.scholarship_id))
    return redirect(url_for("requirements", application_id=application_id))

@app.route("/chat")
@login_required
def chat_page():
    user = User.query.get(session["user_id"])
    # Only initialize history if it doesn't exist yet — don't wipe it on revisit
    if "history" not in session:
        session["history"] = []
    # Ensure user_name is always available (e.g. if session was partially cleared)
    if "user_name" not in session:
        if user and user.applicant:
            session["user_name"] = user.applicant.first_name
        elif user:
            session["user_name"] = user.username
    return render_template("chat.html", user=user)

@app.route("/eligibility")
@login_required
def eligibility_page():
    user = User.query.get(session["user_id"])
    applicant = user.applicant
    return render_template("eligibility.html", user=user, applicant=applicant)

# ── Admin routes ──────────────────────────────────────────────────────────────
@app.route("/admin")
@admin_required
def admin_dashboard():
    user = User.query.get(session["user_id"])
    total_scholarships = Scholarship.query.count()
    open_scholarships  = Scholarship.query.filter_by(status="open").count()
    total_applications = Application.query.filter(Application.status != "draft").count()
    pending_apps       = Application.query.filter_by(status="pending").count()
    approved_apps      = Application.query.filter_by(status="approved").count()
    rejected_apps      = Application.query.filter_by(status="rejected").count()
    total_students     = Applicant.query.count()
    recent_apps = Application.query.filter(Application.status != "draft").order_by(Application.applied_at.desc()).limit(10).all()
    return render_template("admin/dashboard.html",
        user=user,
        total_scholarships=total_scholarships,
        open_scholarships=open_scholarships,
        total_applications=total_applications,
        pending_apps=pending_apps,
        approved_apps=approved_apps,
        rejected_apps=rejected_apps,
        total_students=total_students,
        recent_apps=recent_apps
    )

@app.route("/admin/scholarships")
@admin_required
def admin_scholarships():
    user = User.query.get(session["user_id"])
    scholarships = Scholarship.query.order_by(Scholarship.deadline).all()
    return render_template("admin/scholarships.html", user=user, scholarships=scholarships)

@app.route("/admin/scholarships/add", methods=["GET", "POST"])
@admin_required
def admin_add_scholarship():
    user = User.query.get(session["user_id"])
    if request.method == "POST":
        name           = request.form.get("name", "").strip()
        description    = request.form.get("description", "").strip()
        slots          = int(request.form.get("slots_available", 0))
        deadline       = datetime.strptime(request.form.get("deadline"), "%Y-%m-%d").date()
        status         = request.form.get("status", "open")
        req_names      = request.form.getlist("req_name[]")
        req_descs      = request.form.getlist("req_desc[]")
        scholarship    = Scholarship(name=name, description=description,
                                    slots_available=slots, deadline=deadline, status=status)
        db.session.add(scholarship)
        db.session.flush()
        for rn, rd in zip(req_names, req_descs):
            if rn.strip():
                db.session.add(Requirement(
                    scholarship_id=scholarship.scholarship_id,
                    requirement_name=rn.strip(),
                    description=rd.strip()
                ))
        db.session.commit()
        flash(f"Scholarship '{name}' added!", "success")
        return redirect(url_for("admin_scholarships"))
    return render_template("admin/scholarship_form.html", user=user, scholarship=None)

@app.route("/admin/scholarships/edit/<int:scholarship_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_scholarship(scholarship_id):
    user = User.query.get(session["user_id"])
    scholarship = Scholarship.query.get_or_404(scholarship_id)
    if request.method == "POST":
        scholarship.name            = request.form.get("name", "").strip()
        scholarship.description     = request.form.get("description", "").strip()
        scholarship.slots_available = int(request.form.get("slots_available", 0))
        scholarship.deadline        = datetime.strptime(request.form.get("deadline"), "%Y-%m-%d").date()
        scholarship.status          = request.form.get("status", "open")
        for req in scholarship.requirements:
            db.session.delete(req)
        db.session.flush()
        req_names = request.form.getlist("req_name[]")
        req_descs = request.form.getlist("req_desc[]")
        for rn, rd in zip(req_names, req_descs):
            if rn.strip():
                db.session.add(Requirement(
                    scholarship_id=scholarship.scholarship_id,
                    requirement_name=rn.strip(),
                    description=rd.strip()
                ))
        db.session.commit()
        flash("Scholarship updated!", "success")
        return redirect(url_for("admin_scholarships"))
    return render_template("admin/scholarship_form.html", user=user, scholarship=scholarship)

@app.route("/admin/scholarships/delete/<int:scholarship_id>", methods=["POST"])
@admin_required
def admin_delete_scholarship(scholarship_id):
    scholarship = Scholarship.query.get_or_404(scholarship_id)
    db.session.delete(scholarship)
    db.session.commit()
    flash("Scholarship deleted.", "info")
    return redirect(url_for("admin_scholarships"))

@app.route("/admin/applications")
@admin_required
def admin_applications():
    user = User.query.get(session["user_id"])
    status_filter = request.args.get("status", "all")
    # Never show draft applications to admin — those are incomplete
    query = Application.query.filter(Application.status != "draft").order_by(Application.applied_at.desc())
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    applications = query.all()
    return render_template("admin/applications.html",
        user=user, applications=applications, status_filter=status_filter
    )

@app.route("/admin/applications/<int:application_id>/review", methods=["POST"])
@admin_required
def admin_review_application(application_id):
    application = Application.query.get_or_404(application_id)
    new_status = request.form.get("status")
    remarks    = request.form.get("remarks", "").strip()
    if new_status in ["approved", "rejected", "pending"]:
        application.status      = new_status
        application.remarks     = remarks
        application.reviewed_at = datetime.utcnow()
        # One-scholarship rule: if approving, reject all other applications for this student
        if new_status == "approved":
            other_apps = Application.query.filter(
                Application.applicant_id == application.applicant_id,
                Application.application_id != application.application_id
            ).all()
            for other in other_apps:
                if other.status != "rejected":
                    other.status      = "rejected"
                    other.remarks     = "Another scholarship was approved for your account. Only one scholarship may be awarded per student."
                    other.reviewed_at = datetime.utcnow()
        db.session.commit()
        flash(f"Application {new_status}.", "success")
    return redirect(url_for("admin_applications"))

# ── AI API routes (from original app.py) ─────────────────────────────────────
@app.route("/api/chat", methods=["POST"])
@login_required
def chat():
    data = request.get_json()
    user_message = data.get("message", "").strip()
    user_id = session.get("user_id", 1)
    if not user_message:
        return jsonify({"error": "Empty message"}), 400
    history = session.get("history", [])
    if not isinstance(history, list):
        history = []
    is_first_message = len(history) == 0  # check BEFORE appending
    history.append({"role": "user", "content": user_message})
    history = history[-6:]
    try:
        user_name = session.get("user_name", "")

        # If this is the user's very first message and it's a greeting,
        # prepend the name ourselves — don't trust the small model to do it
        GREETINGS = {"hi", "hello", "hey", "helo", "hii", "hiii", "yo", "sup",
                     "good morning", "good afternoon", "good evening", "kamusta", "musta"}
        is_greeting = user_message.lower().strip("!.,? ") in GREETINGS
        if is_first_message and is_greeting and user_name:
            greeting_prefix = f"Hello, {user_name}! "
        else:
            greeting_prefix = ""

        response = nvidia_client.chat.completions.create(
            model=NVIDIA_MODEL,
            messages=[{"role": "system", "content": get_system_prompt(user_name=user_name)}] + history,
            max_tokens=500,
            temperature=0.2,
            top_p=0.7,
        )
        raw_reply = response.choices[0].message.content

        # Strip any generic "Hello!" the model added so we don't double-greet
        import re
        if greeting_prefix:
            raw_reply = re.sub(r"^(Hello|Hi|Hey)[!,.\s]+", "", raw_reply, flags=re.IGNORECASE).strip()

        reply = greeting_prefix + raw_reply
        history.append({"role": "assistant", "content": reply})
        session["history"] = history
        log_chat(user_id=user_id, query=user_message, response=reply)
        return jsonify({"reply": reply})
    except Exception as e:
        logger.exception("Chat endpoint failed")
        return jsonify({"error": "Chat request failed", "detail": str(e)}), 500

@app.route("/api/check-eligibility", methods=["POST"])
@login_required
def check_eligibility():
    data = request.get_json()
    student_no = data.get("student_no", "").strip()
    applicant = Applicant.query.filter_by(student_no=student_no).first()
    if not applicant:
        return jsonify({"error": "Applicant not found."}), 404
    scholarships = Scholarship.query.filter_by(status="open").all()
    if not scholarships:
        return jsonify({"error": "No open scholarships at the moment."}), 404
    existing_apps = {a.scholarship_id for a in applicant.applications}
    applicant_info = (
        f"Name: {applicant.full_name}\n"
        f"Student No: {applicant.student_no}\n"
        f"Course: {applicant.course}\n"
        f"Year Level: {applicant.year_level}\n"
        f"GPA: {applicant.gpa}\n"
        f"Already applied for scholarship IDs: {list(existing_apps) or 'None'}"
    )
    scholarship_list = "\n\n".join(
        f"[ID: {s.scholarship_id}] {s.name}\n"
        f"  Description: {s.description or 'N/A'}\n"
        f"  Slots: {s.slots_available} | Deadline: {s.deadline}\n"
        f"  Requirements: {', '.join(r.requirement_name for r in s.requirements) or 'None listed'}"
        for s in scholarships
    )
    prompt = (
        f"Student profile:\n{applicant_info}\n\n"
        f"Open scholarships:\n{scholarship_list}\n\n"
        f"Based on the scholarship descriptions, tell the student which ones they might qualify for and why. "
        f"Note if they have already applied. Be friendly and encouraging!"
    )
    try:
        user_name = session.get("user_name", "")
        response = nvidia_client.chat.completions.create(
            model=NVIDIA_MODEL,
            messages=[
                {"role": "system", "content": get_system_prompt(user_name=user_name)},
                {"role": "user", "content": prompt},
            ],
            max_tokens=700,
            temperature=0.3,
        )
        result = response.choices[0].message.content
        log_chat(user_id=applicant.user_id, query=f"[Eligibility Check] {student_no}", response=result)
        return jsonify({"applicant": applicant.full_name, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/clear-chat", methods=["POST"])
def clear_chat():
    session["history"] = []
    return jsonify({"status": "cleared"})

# ── DB init ───────────────────────────────────────────────────────────────────
@app.cli.command("init-db")
def init_db():
    db.create_all()
    admin = User.query.filter_by(role="admin").first()
    if not admin:
        admin = User(
            username="admin_lpu",
            email="scholarship@cavite.lpu.edu.ph",
            password_hash=generate_password_hash("admin123"),
            role="admin"
        )
        db.session.add(admin)
        db.session.commit()
        print("Database initialized. Admin user created: admin_lpu / admin123")
    else:
        print("Database already initialized.")

if __name__ == "__main__":
    app.run(debug=True)