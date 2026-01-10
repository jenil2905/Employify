import os
from dotenv import load_dotenv
import requests
import time
import threading

# Load environment variables from .env file
load_dotenv()

from datetime import datetime, timedelta, timezone
import pytz
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from urllib.parse import urlparse
import logging
import random
from werkzeug.utils import secure_filename
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import StringField, DecimalField, TextAreaField, FileField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Regexp
from flask_wtf.csrf import CSRFError
from flask_wtf.csrf import generate_csrf
from flask_migrate import Migrate

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'default-secret-key')

# Database configuration
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'employify.db')
os.makedirs(os.path.dirname(db_path), exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Session configuration
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=60)

# CSRF Configuration
app.config['WTF_CSRF_ENABLED'] = True
app.config['WTF_CSRF_TIME_LIMIT'] = 7200  # 2 hours, increased from default 1 hour
app.config['WTF_CSRF_SSL_STRICT'] = False  # Disable SSL strict mode for development
app.config['WTF_CSRF_CHECK_DEFAULT'] = True

# Initialize CSRF Protection
csrf = CSRFProtect(app)

# CSRF error handler
@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    logger.error(f"CSRF Error: {str(e)}")
    flash('The form submission failed due to a security check. Please try again.', 'danger')
    return redirect(request.full_path)

# Initialize SQLAlchemy
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Model definitions - User must be first
class User(UserMixin, db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    registration_date = db.Column(db.DateTime, default=datetime.utcnow)
    points = db.Column(db.Integer, default=0)
    is_admin = db.Column(db.Boolean, default=False)
    last_login_date = db.Column(db.DateTime, default=datetime.utcnow)
    profile_photo = db.Column(db.String(200))
    full_name = db.Column(db.String(100))
    course = db.Column(db.String(100))
    university = db.Column(db.String(100))
    marks_10th = db.Column(db.Float)
    marks_12th = db.Column(db.Float)
    current_cgpa = db.Column(db.Float)
    address = db.Column(db.Text)
    contact_number = db.Column(db.String(15))
    whatsapp_number = db.Column(db.String(15))
    parents_contact = db.Column(db.String(15))
    profile_completed = db.Column(db.Boolean, default=False)
    skills = db.Column(db.Text)
    experience = db.Column(db.Float, default=0.0)
    preferred_job_type = db.Column(db.String(50))
    preferred_location = db.Column(db.String(100))
    resume_url = db.Column(db.String(200))
    quiz_attempts = db.relationship('QuizAttempt', backref='user', lazy=True)
    daily_challenges = db.relationship('DailyChallengeAttempt', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return str(self.id)

class DailyChallenge(db.Model):
    __tablename__ = 'daily_challenge'
    id = db.Column(db.Integer, primary_key=True)
    wp_id = db.Column(db.Integer, unique=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    points = db.Column(db.Integer, default=0)
    difficulty = db.Column(db.String(50))
    category = db.Column(db.String(50))
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    external_url = db.Column(db.String(500))
    featured_image = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    attempts = db.relationship('DailyChallengeAttempt', backref='challenge', lazy=True)

class DailyChallengeAttempt(db.Model):
    __tablename__ = 'daily_challenge_attempt'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('daily_challenge.id'), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    score = db.Column(db.Integer, default=0)
    attempt_date = db.Column(db.DateTime, default=datetime.utcnow)
    points_earned = db.Column(db.Integer, default=0)

@login_manager.user_loader
def load_user(user_id):
    try:
        return User.query.get(int(user_id))
    except ValueError:
        return None

def init_db():
    """Initialize the database."""
    with app.app_context():
        # Create all tables if they don't exist
        db.create_all()
        print("Database tables initialized successfully!")

# Initialize database only if tables don't exist
with app.app_context():
    # Check if any tables exist by trying to query the User table
    inspector = db.inspect(db.engine)
    if not inspector.get_table_names():
        init_db()

# Certificate upload configuration
CERTIFICATE_UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'certificates')
CERTIFICATE_ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

app.config['CERTIFICATE_UPLOAD_FOLDER'] = CERTIFICATE_UPLOAD_FOLDER

# Create upload folder if it doesn't exist
os.makedirs(CERTIFICATE_UPLOAD_FOLDER, exist_ok=True)

def allowed_certificate_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in CERTIFICATE_ALLOWED_EXTENSIONS

# Certificate Model
class Certificate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    organization = db.Column(db.String(100), nullable=False)
    certificate_name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    description = db.Column(db.Text, nullable=False)
    certificate_file = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# File upload configuration
UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Job Model
class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    company = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(100), nullable=False)
    salary = db.Column(db.String(100))
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    employer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    required_skills = db.Column(db.Text)
    job_type = db.Column(db.String(50))
    experience_required = db.Column(db.Float, default=0.0)
    education_required = db.Column(db.String(100))
    application_deadline = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)

    def get_required_skills_list(self):
        """Return required skills as a cleaned list."""
        try:
            return [s.strip() for s in (self.required_skills or '').split(',') if s.strip()]
        except Exception:
            return []

# Job Application Model
class JobApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job.id'), nullable=False)
    applicant_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(50), default='pending')
    applied_date = db.Column(db.DateTime, default=datetime.utcnow)
    cover_letter = db.Column(db.Text)
    resume_url = db.Column(db.String(200))
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

# Code Challenge Model
class CodeChallenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(50), nullable=False)
    points = db.Column(db.Integer, default=0)
    test_cases = db.Column(db.Text)
    solution = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Challenge Submission Model
class ChallengeSubmission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('code_challenge.id'), nullable=False)
    code = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, default=0)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

# Resume Builder Models
class Education(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    resume_id = db.Column(db.Integer, db.ForeignKey('resume.id'), nullable=False)
    level = db.Column(db.String(50), nullable=False)
    institution_name = db.Column(db.String(100), nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    marksheet_path = db.Column(db.String(200), nullable=False)
    degree = db.Column(db.String(100))

# Quiz Models
class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    difficulty_level = db.Column(db.String(20), nullable=False)
    total_marks = db.Column(db.Integer, nullable=False)
    passing_marks = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    questions = db.relationship('Question', backref='quiz', lazy=True)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    question_type = db.Column(db.String(20), nullable=False)  # 'mcq' or 'descriptive'
    marks = db.Column(db.Integer, nullable=False)
    options = db.relationship('QuestionOption', backref='question', lazy=True)

class QuestionOption(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    option_text = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False)

class QuizAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    end_time = db.Column(db.DateTime)
    score = db.Column(db.Integer)
    status = db.Column(db.String(20), default='in_progress')  # in_progress, completed, abandoned
    answers = db.relationship('QuizAnswer', backref='attempt', lazy=True)

class QuizAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('quiz_attempt.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    selected_option_id = db.Column(db.Integer, db.ForeignKey('question_option.id'), nullable=True)
    descriptive_answer = db.Column(db.Text)
    marks_obtained = db.Column(db.Integer, default=0)

# Resume Model
class Resume(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    linkedin = db.Column(db.String(100))
    photo_path = db.Column(db.String(200))
    skills = db.Column(db.Text)
    interests = db.Column(db.Text)
    about = db.Column(db.Text)
    summary = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    education = db.relationship('Education', backref='resume', lazy=True)

# Interview questions for different levels
INTERVIEW_QUESTIONS = {
    'basic': [
        "Tell me about yourself.",
        "What are your strengths and weaknesses?",
        "Why do you want to work in this field?",
        "Where do you see yourself in 5 years?",
        "What is your greatest achievement?",
    ],
    'intermediate': [
        "Describe a challenging project you worked on.",
        "How do you handle conflicts in a team?",
        "Explain your problem-solving approach.",
        "What's your experience with agile methodologies?",
        "How do you stay updated with industry trends?",
    ],
    'tough': [
        "Describe a time you had to make a difficult technical decision.",
        "How would you improve our current product?",
        "How do you handle tight deadlines and pressure?",
        "What's your approach to system design and scalability?",
        "How do you ensure code quality and maintainability?",
    ]
}

# Required perks for each level
INTERVIEW_PERKS = {
    'basic': 100,
    'intermediate': 200,
    'tough': 350
}

# Interview session management
class InterviewSession:
    def __init__(self, level):
        self.level = level
        self.questions = INTERVIEW_QUESTIONS[level].copy()
        self.current_question_index = 0
        self.responses = []
        self.score = 0
        random.shuffle(self.questions)

    def get_current_question(self):
        if self.current_question_index < len(self.questions):
            return self.questions[self.current_question_index]
        return None

    def add_response(self, response):
        self.responses.append(response)
        self.current_question_index += 1
        # Simple scoring based on response length and keywords
        score = min(len(response.split()) / 10, 5)  # Up to 5 points for length
        keywords = ['experience', 'project', 'team', 'learn', 'improve', 'success', 'challenge']
        score += sum(2 for keyword in keywords if keyword.lower() in response.lower())  # 2 points per keyword
        self.score += min(score, 10)  # Cap score at 10 points per answer

    def is_complete(self):
        return self.current_question_index >= len(self.questions)

    def get_final_score(self):
        return int(self.score)

# Profile Form
class ProfileForm(FlaskForm):
    profile_photo = FileField('Profile Photo')
    full_name = StringField('Full Name', validators=[DataRequired()])
    course = StringField('Course', validators=[DataRequired()])
    university = StringField('University', validators=[DataRequired()])
    marks_10th = DecimalField('10th Marks', validators=[
        DataRequired(),
        NumberRange(min=0, max=100, message='10th marks must be between 0 and 100')
    ])
    marks_12th = DecimalField('12th Marks', validators=[
        DataRequired(),
        NumberRange(min=0, max=100, message='12th marks must be between 0 and 100')
    ])
    current_cgpa = DecimalField('Current CGPA', validators=[
        DataRequired(),
        NumberRange(min=0, max=10, message='CGPA must be between 0 and 10')
    ])
    address = TextAreaField('Address', validators=[DataRequired()])
    contact_number = StringField('Contact Number', validators=[
        DataRequired(),
        Regexp(r'^\d{10}$', message='Contact number must be 10 digits')
    ])
    whatsapp_number = StringField('WhatsApp Number', validators=[
        DataRequired(),
        Regexp(r'^\d{10}$', message='WhatsApp number must be 10 digits')
    ])
    parents_contact = StringField('Parents Contact', validators=[
        DataRequired(),
        Regexp(r'^\d{10}$', message='Parents contact must be 10 digits')
    ])

# Routes
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('dashboard'))
    
    role = request.args.get('role', '')  # 'student' or 'admin'
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        # Scenario 1 & 2: Check if user exists and password is correct
        if not user:
            if role == 'admin':
                flash('Admin account not found. Invalid credentials.', 'error')
            else:
                flash('Invalid username or password.', 'error')
            return render_template('login.html', role=role)
        
        if not user.check_password(password):
            if role == 'admin':
                flash('Invalid admin credentials. Please try again.', 'error')
            else:
                flash('Invalid username or password.', 'error')
            return render_template('login.html', role=role)
        
        # Scenario 3: Student login with admin account
        if role == 'student' and user.is_admin:
            flash('This account is an admin account. Please use "Login as Admin" option.', 'warning')
            return render_template('login.html', role=role)
        
        # Scenario 4: Admin login with student account
        if role == 'admin' and not user.is_admin:
            flash('Only admin accounts can access the admin panel. This is a student account.', 'danger')
            return render_template('login.html', role=role)
        
        # Scenario 5: Valid login
        login_user(user, remember=True)
        user.last_login_date = datetime.utcnow()
        db.session.commit()
        
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            if user.is_admin:
                next_page = url_for('admin_dashboard')
            else:
                next_page = url_for('dashboard')
        
        if role == 'admin':
            flash(f'Welcome Admin {username}!', 'success')
        else:
            flash(f'Welcome {username}!', 'success')
        
        return redirect(next_page)
    
    return render_template('login.html', role=role)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        logger.debug(f"Registration attempt for username: {username}, email: {email}")
        
        if User.query.filter_by(username=username).first():
            logger.debug("Username already exists")
            flash('Username already exists', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            logger.debug("Email already registered")
            flash('Email already registered', 'error')
            return redirect(url_for('register'))
        
        # Create user with initial 10 points
        user = User(
            username=username,
            email=email,
            points=10,  # Initial registration points
            profile_completed=False
        )
        user.set_password(password)
        
        try:
            db.session.add(user)
            db.session.commit()
            logger.debug("User registered successfully with 10 points")
            flash('Registration successful! You have earned 10 points for joining. Please login to continue.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            logger.error(f"Error during registration: {str(e)}")
            flash('An error occurred during registration. Please try again.', 'error')
            return redirect(url_for('register'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/jobs')
def jobs():
    search_query = request.args.get('q', '')
    location = request.args.get('location', '')
    job_type = request.args.get('type', '')
    
    query = Job.query.filter_by(is_active=True)
    
    if search_query:
        query = query.filter(
            db.or_(
                Job.title.like(f'%{search_query}%'),
                Job.description.like(f'%{search_query}%'),
                Job.required_skills.like(f'%{search_query}%')
            )
        )
    
    if location:
        query = query.filter(Job.location.like(f'%{location}%'))
    
    if job_type:
        query = query.filter_by(job_type=job_type)
    
    jobs = query.order_by(Job.posted_date.desc())
    return render_template('jobs.html', jobs=jobs)

@app.route('/post-job', methods=['GET', 'POST'])
@login_required
def post_job():
    if request.method == 'POST':
        new_job = Job(
            title=request.form.get('title'),
            company=request.form.get('company'),
            description=request.form.get('description'),
            requirements=request.form.get('requirements'),
            location=request.form.get('location'),
            salary=request.form.get('salary'),
            employer_id=current_user.id
        )
        db.session.add(new_job)
        db.session.commit()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('jobs'))
    return render_template('post_job.html')

@app.route('/job/<int:job_id>')
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    return render_template('job_detail.html', job=job)

@app.route('/perks')
@login_required
def perks():
    # Calculate points from completed challenges
    base_points = current_user.points  # This already includes registration points
    profile_points = 0  # Initialize profile points to 0
    
    # Only add profile points if not already included in base_points
    if current_user.profile_completed and base_points < 40:  # 10 (registration) + 30 (profile)
        profile_points = 30
    
    total_points = base_points

    # Define interview levels
    interview_levels = [
        {
            'name': 'Basic',
            'required_points': 100,
            'available': total_points >= 100,
            'points_needed': max(0, 100 - total_points),
            'stars': 1,
            'color': '#FFD700'  # Gold color
        },
        {
            'name': 'Intermediate',
            'required_points': 200,
            'available': total_points >= 200,
            'points_needed': max(0, 200 - total_points),
            'stars': 2,
            'color': '#C0C0C0'  # Silver color
        },
        {
            'name': 'Hard',
            'required_points': 350,
            'available': total_points >= 350,
            'points_needed': max(0, 350 - total_points),
            'stars': 3,
            'color': '#CD7F32'  # Bronze color
        }
    ]
    
    return render_template('perks.html',
                         total_points=total_points,
                         base_points=base_points - profile_points,  # Show only non-profile points as base
                         profile_points=profile_points,
                         interview_levels=interview_levels)

@app.route('/interview/<level>')
@login_required
def interview(level):
    if level not in INTERVIEW_QUESTIONS:
        flash('Invalid interview level', 'error')
        return redirect(url_for('perks'))
    
    required_perks = INTERVIEW_PERKS[level]
    has_access = current_user.points >= required_perks
    
    if not has_access:
        flash(f'You need {required_perks} perks to access this interview level', 'warning')
        return render_template('interview.html', 
                             level=level,
                             has_access=False,
                             current_perks=current_user.points,
                             required_perks=required_perks)
    
    # Initialize or get existing interview session
    if 'interview_session' not in session:
        session['interview_session'] = InterviewSession(level).__dict__
    
    interview_session = InterviewSession(level)
    interview_session.__dict__ = session['interview_session']
    
    messages = []
    if not interview_session.is_complete():
        current_question = interview_session.get_current_question()
        messages.append({
            'sender': 'ai',
            'content': current_question,
            'time': datetime.utcnow().strftime('%H:%M')
        })
    
    return render_template('interview.html',
                         level=level,
                         has_access=True,
                         current_perks=current_user.points,
                         required_perks=required_perks,
                         messages=messages)

@app.route('/interview/respond', methods=['POST'])
@login_required
def interview_respond():
    data = request.get_json()
    if not data or 'message' not in data or 'level' not in data:
        return jsonify({'error': 'Invalid request'}), 400
    
    if 'interview_session' not in session:
        return jsonify({'error': 'No active interview session'}), 400
    
    interview_session = InterviewSession(data['level'])
    interview_session.__dict__ = session['interview_session']
    
    # Process the response
    interview_session.add_response(data['message'])
    session['interview_session'] = interview_session.__dict__
    
    if interview_session.is_complete():
        # Interview complete - award points
        final_score = interview_session.get_final_score()
        points_earned = final_score * 2  # 2 points per score point
        current_user.points += points_earned
        db.session.commit()
        session.pop('interview_session', None)
        return jsonify({
            'response': f'Interview complete! You earned {points_earned} points based on your performance.',
            'complete': True
        })
    
    # Get next question
    next_question = interview_session.get_current_question()
    
    # Generate AI feedback based on the previous response
    feedback = generate_interview_feedback(data['message'])
    response = f"{feedback}\n\nNext question: {next_question}"
    
    return jsonify({'response': response})

def generate_interview_feedback(response):
    """Generate simple feedback based on the response."""
    feedback = []
    
    # Length-based feedback
    words = len(response.split())
    if words < 20:
        feedback.append("Try to provide more detailed responses.")
    elif words > 100:
        feedback.append("Good detailed response!")
    
    # Content-based feedback
    keywords = ['experience', 'project', 'team', 'learn', 'improve', 'success', 'challenge']
    used_keywords = [k for k in keywords if k.lower() in response.lower()]
    
    if used_keywords:
        feedback.append(f"Good use of key terms: {', '.join(used_keywords)}!")
    
    if not feedback:
        feedback.append("Thank you for your response.")
    
    return ' '.join(feedback)

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm()
    
    if form.validate_on_submit():
        try:
            was_profile_completed = current_user.profile_completed
            
            # Handle profile photo upload
            if form.profile_photo.data:
                file = form.profile_photo.data
                if file and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{filename}"
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    # Delete old profile photo if it exists
                    if current_user.profile_photo:
                        old_photo_path = os.path.join(app.config['UPLOAD_FOLDER'], current_user.profile_photo)
                        if os.path.exists(old_photo_path):
                            os.remove(old_photo_path)
                    current_user.profile_photo = filename

            # Update user profile
            current_user.full_name = form.full_name.data
            current_user.course = form.course.data
            current_user.university = form.university.data
            current_user.marks_10th = float(form.marks_10th.data)
            current_user.marks_12th = float(form.marks_12th.data)
            current_user.current_cgpa = float(form.current_cgpa.data)
            current_user.address = form.address.data
            current_user.contact_number = form.contact_number.data
            current_user.whatsapp_number = form.whatsapp_number.data
            current_user.parents_contact = form.parents_contact.data

            # Add 30 points if profile is being completed for the first time
            if not was_profile_completed:
                current_user.points += 30
                current_user.profile_completed = True
                flash('Congratulations! You earned 30 points for completing your profile!', 'success')
            else:
                flash('Profile updated successfully!', 'success')

            db.session.commit()
            return redirect(url_for('profile'))

        except Exception as e:
            flash(f'Error updating profile: {str(e)}', 'error')
            app.logger.error(f"Profile update error: {str(e)}")
            return render_template('profile.html', form=form)

    # For both GET requests and failed form submissions
    if request.method == 'GET' and current_user.profile_completed:
        # Pre-fill form with existing data
        form.full_name.data = current_user.full_name
        form.course.data = current_user.course
        form.university.data = current_user.university
        form.marks_10th.data = current_user.marks_10th
        form.marks_12th.data = current_user.marks_12th
        form.current_cgpa.data = current_user.current_cgpa
        form.address.data = current_user.address
        form.contact_number.data = current_user.contact_number
        form.whatsapp_number.data = current_user.whatsapp_number
        form.parents_contact.data = current_user.parents_contact

    return render_template('profile.html', form=form)

# Add profile link check to navbar
@app.context_processor
def inject_profile_status():
    if current_user.is_authenticated:
        return {'profile_completed': current_user.profile_completed}
    return {'profile_completed': False}

@app.route('/challenges')
@app.route('/challenges/<level>')
@login_required
def challenges(level=None):
    challenges_list = []
    # Map student-facing levels to admin difficulty levels
    difficulty_map = {
        'basic': 'easy',
        'intermediate': 'medium',
        'tough': 'hard'
    }
    
    if level and level in difficulty_map:
        admin_difficulty = difficulty_map[level]
        challenges_list = DailyChallenge.query.filter_by(difficulty=admin_difficulty).all()
    elif level == 'basic':  # Backward compatibility
        challenges_list = DailyChallenge.query.filter_by(difficulty='easy').all()
    
    # Get all available levels for display
    levels = ['basic', 'intermediate', 'tough']
    
    return render_template('challenges.html', level=level, challenges_list=challenges_list, levels=levels)


@app.route('/placements')
def placements():
    # List active job postings as placements
    jobs = Job.query.filter_by(is_active=True).order_by(Job.posted_date.desc()).all()

    eligible = {}
    applied = {}
    for job in jobs:
        # Default not eligible
        eligible[job.id] = False
        applied[job.id] = False

        # Check application status if user logged in
        if current_user.is_authenticated:
            # Check if already applied
            existing = JobApplication.query.filter_by(job_id=job.id, applicant_id=current_user.id).first()
            applied[job.id] = True if existing else False

            # Eligibility: any one skill match OR meet cgpa/experience/location
            try:
                user_skills = [s.strip().lower() for s in (current_user.skills or '').split(',') if s.strip()]
            except Exception:
                user_skills = []

            job_skills = [s.strip().lower() for s in (job.required_skills or '').split(',') if s.strip()]

            skill_match = any(s in user_skills for s in job_skills) if job_skills else True

            cgpa_ok = True
            if job.education_required and current_user.current_cgpa is not None:
                try:
                    cgpa_ok = current_user.current_cgpa >= 0  # Keep default true unless specific min cgpa is added to Job
                except Exception:
                    cgpa_ok = True

            experience_ok = True
            try:
                experience_ok = (current_user.experience or 0) >= (job.experience_required or 0)
            except Exception:
                experience_ok = True

            location_ok = True
            if current_user.preferred_location and job.location:
                location_ok = current_user.preferred_location.lower() in job.location.lower()

            # Final eligibility decision: require skill_match and experience_ok
            eligible[job.id] = skill_match and experience_ok and location_ok

    return render_template('placements.html', jobs=jobs, eligible=eligible, applied=applied)

@app.route('/challenge/<int:challenge_id>')
@login_required
def challenge_detail(challenge_id):
    challenge = DailyChallenge.query.get_or_404(challenge_id)
    user_attempt = DailyChallengeAttempt.query.filter_by(
        user_id=current_user.id,
        challenge_id=challenge_id
    ).first()
    
    return render_template('challenge_detail.html', challenge=challenge, attempt=user_attempt)

@app.route('/challenge/<int:challenge_id>/submit', methods=['POST'])
@login_required
def submit_challenge(challenge_id):
    challenge = DailyChallenge.query.get_or_404(challenge_id)
    
    # Create or get existing attempt
    attempt = DailyChallengeAttempt.query.filter_by(
        user_id=current_user.id,
        challenge_id=challenge_id
    ).first()
    
    if not attempt:
        attempt = DailyChallengeAttempt(
            user_id=current_user.id,
            challenge_id=challenge_id
        )
        db.session.add(attempt)
    
    # Mark as completed and award points
    attempt.completed = True
    attempt.points_earned = challenge.points
    attempt.attempt_date = datetime.utcnow()
    
    # Add points to user
    current_user.points += challenge.points
    
    db.session.commit()
    
    flash(f'Challenge completed! You earned {challenge.points} points!', 'success')
    return redirect(url_for('challenges', level=challenge.difficulty))

@app.route('/jobs/matched')
@login_required
def matched_jobs():
    user_skills = current_user.skills.split(',')
    user_location = current_user.preferred_location
    user_job_type = current_user.preferred_job_type
    
    # Get all active jobs
    query = Job.query.filter_by(is_active=True)
    
    # Filter by location if user has preference
    if user_location:
        query = query.filter(Job.location.like(f'%{user_location}%'))
    
    # Filter by job type if user has preference
    if user_job_type:
        query = query.filter_by(job_type=user_job_type)
    
    jobs = query.all()
    
    # Calculate match score for each job
    matched_jobs = []
    for job in jobs:
        required_skills = job.required_skills.split(',')
        matching_skills = set(user_skills) & set(required_skills)
        match_score = len(matching_skills) / len(required_skills) if required_skills else 0
        
        if match_score > 0:  # Only include jobs with at least one matching skill
            matched_jobs.append({
                'job': job,
                'match_score': match_score,
                'matching_skills': list(matching_skills)
            })
    
    # Sort by match score
    matched_jobs.sort(key=lambda x: x['match_score'], reverse=True)
    
    return render_template('matched_jobs.html', matched_jobs=matched_jobs)

@app.route('/jobs/<int:job_id>/apply', methods=['GET', 'POST'])
@login_required
def apply_job(job_id):
    job = Job.query.get_or_404(job_id)
    
    # Check if user has already applied
    existing_application = JobApplication.query.filter_by(
        job_id=job_id,
        applicant_id=current_user.id
    ).first()
    
    if existing_application:
        flash('You have already applied for this job!', 'info')
        return redirect(url_for('job_detail', job_id=job_id))
    
    if request.method == 'POST':
        application = JobApplication(
            job_id=job_id,
            applicant_id=current_user.id,
            cover_letter=request.form.get('cover_letter'),
            resume_url=current_user.resume_url
        )
        
        db.session.add(application)
        db.session.commit()
        
        flash('Your application has been submitted successfully!', 'success')
        return redirect(url_for('job_detail', job_id=job_id))
    
    return render_template('apply_job.html', job=job)

@app.route('/applications')
@login_required
def my_applications():
    applications = JobApplication.query.filter_by(applicant_id=current_user.id)\
        .order_by(JobApplication.applied_date.desc())
    return render_template('my_applications.html', applications=applications)

@app.route('/jobs/<int:job_id>/applications')
@login_required
def job_applications(job_id):
    job = Job.query.get_or_404(job_id)
    
    # Check if current user is the employer
    if job.employer_id != current_user.id:
        flash('You are not authorized to view these applications.', 'error')
        return redirect(url_for('jobs'))
    
    applications = JobApplication.query.filter_by(job_id=job_id)\
        .order_by(JobApplication.applied_date.desc())
    return render_template('job_applications.html', job=job, applications=applications)

@app.route('/applications/<int:application_id>/update-status', methods=['POST'])
@login_required
def update_application_status(application_id):
    application = JobApplication.query.get_or_404(application_id)
    job = application.job
    
    # Check if current user is the employer
    if job.employer_id != current_user.id:
        flash('You are not authorized to update this application.', 'error')
        return redirect(url_for('jobs'))
    
    new_status = request.form.get('status')
    if new_status in ['pending', 'accepted', 'rejected']:
        application.status = new_status
        db.session.commit()
        flash('Application status updated successfully!', 'success')
    
    return redirect(url_for('job_applications', job_id=job.id))

@app.route('/resume-builder', methods=['GET', 'POST'])
@login_required
def resume_builder():
    if request.method == 'POST':
        try:
            # Create resume entry
            resume = Resume(
                user_id=current_user.id,
                name=request.form['name'],
                contact=request.form['contact'],
                email=request.form['email'],
                linkedin=request.form['linkedin'],
                skills=request.form['skills'],
                interests=request.form['interests'],
                about=request.form['about'],
                summary=request.form['summary']
            )

            # Handle photo upload
            if 'photo' in request.files:
                photo = request.files['photo']
                if photo.filename:
                    filename = secure_filename(f"{current_user.id}_photo_{int(datetime.utcnow().timestamp())}{os.path.splitext(photo.filename)[1]}")
                    photo_path = os.path.join('static', 'uploads', 'photos', filename)
                    os.makedirs(os.path.dirname(photo_path), exist_ok=True)
                    photo.save(photo_path)
                    resume.photo_path = photo_path

            db.session.add(resume)
            db.session.commit()

            # Handle 10th education
            tenth_marksheet = request.files['tenth_marksheet']
            if tenth_marksheet.filename:
                filename = secure_filename(f"{current_user.id}_10th_{int(datetime.utcnow().timestamp())}{os.path.splitext(tenth_marksheet.filename)[1]}")
                marksheet_path = os.path.join('static', 'uploads', 'marksheets', filename)
                os.makedirs(os.path.dirname(marksheet_path), exist_ok=True)
                tenth_marksheet.save(marksheet_path)
                
                education_10th = Education(
                    user_id=current_user.id,
                    resume_id=resume.id,
                    level='10th',
                    institution_name=request.form['tenth_school'],
                    percentage=float(request.form['tenth_percentage']),
                    year=int(request.form['tenth_year']),
                    marksheet_path=marksheet_path
                )
                db.session.add(education_10th)

            # Handle 12th education
            twelfth_marksheet = request.files['twelfth_marksheet']
            if twelfth_marksheet.filename:
                filename = secure_filename(f"{current_user.id}_12th_{int(datetime.utcnow().timestamp())}{os.path.splitext(twelfth_marksheet.filename)[1]}")
                marksheet_path = os.path.join('static', 'uploads', 'marksheets', filename)
                os.makedirs(os.path.dirname(marksheet_path), exist_ok=True)
                twelfth_marksheet.save(marksheet_path)
                
                education_12th = Education(
                    user_id=current_user.id,
                    resume_id=resume.id,
                    level='12th',
                    institution_name=request.form['twelfth_school'],
                    percentage=float(request.form['twelfth_percentage']),
                    year=int(request.form['twelfth_year']),
                    marksheet_path=marksheet_path
                )
                db.session.add(education_12th)

            # Handle college education (multiple entries possible)
            college_names = request.form.getlist('college_name[]')
            college_degrees = request.form.getlist('college_degree[]')
            college_cgpas = request.form.getlist('college_cgpa[]')
            college_years = request.form.getlist('college_year[]')
            college_marksheets = request.files.getlist('college_marksheet[]')

            for i in range(len(college_names)):
                if college_marksheets[i].filename:
                    filename = secure_filename(f"{current_user.id}_college_{i}_{int(datetime.utcnow().timestamp())}{os.path.splitext(college_marksheets[i].filename)[1]}")
                    marksheet_path = os.path.join('static', 'uploads', 'marksheets', filename)
                    os.makedirs(os.path.dirname(marksheet_path), exist_ok=True)
                    college_marksheets[i].save(marksheet_path)
                    
                    college_edu = Education(
                        user_id=current_user.id,
                        resume_id=resume.id,
                        level='college',
                        institution_name=college_names[i],
                        degree=college_degrees[i],
                        percentage=float(college_cgpas[i]),
                        year=int(college_years[i]),
                        marksheet_path=marksheet_path
                    )
                    db.session.add(college_edu)

            db.session.commit()
            flash('Resume created successfully!', 'success')
            return redirect(url_for('dashboard'))

        except Exception as e:
            flash(f'Error creating resume: {str(e)}', 'danger')
            return redirect(url_for('resume_builder'))

    return render_template('resume_builder.html')

@app.route("/results")
def results():
    if not current_user.is_authenticated:
        flash('Please log in to view your results.', 'danger')
        return redirect(url_for('login'))

    # Query completed quiz attempts for the current user
    attempts = QuizAttempt.query.filter_by(user_id=current_user.id, status='completed').all()
    results = []
    for attempt in attempts:
        quiz = Quiz.query.get(attempt.quiz_id)
        results.append({
            "challenge_name": quiz.title if quiz else "Unknown Quiz",
            "score": attempt.score,
            "date_attempted": attempt.end_time if attempt.end_time else attempt.start_time,
            "status": "Passed" if attempt.score >= quiz.passing_marks else "Failed" if quiz else "Unknown"
        })
    return render_template("results.html", results=results)

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user's recent activities (you can customize this based on your needs)
    activities = []  # You can populate this with actual user activities
    return render_template('dashboard.html', activities=activities)

@app.route('/certificates', methods=['GET'])
@login_required
def certificates():
    """
    Show certificates earned by the app for the current user.
    The upload/add form has been removed from the UI — certificates
    are created automatically when users meet criteria (e.g. points thresholds).
    """
    try:
        user_certificates = Certificate.query.filter_by(user_id=current_user.id).order_by(Certificate.date.desc()).all()
        return render_template('certificates.html', certificates=user_certificates)
    except Exception as e:
        flash(f'Error loading certificates: {str(e)}', 'danger')
        return render_template('certificates.html', certificates=[])


def _award_point_threshold_certificates(user):
    """
    Award simple certificates when the user's total points crosses configured thresholds.
    This is a lightweight implementation — adjust names/thresholds as needed.
    """
    THRESHOLDS = [100, 200, 500]
    for thresh in THRESHOLDS:
        # Check if user has a certificate for this threshold
        cert_name = f"{thresh} Points Achieved"
        exists = Certificate.query.filter_by(user_id=user.id, certificate_name=cert_name).first()
        if user.points >= thresh and not exists:
            try:
                new_cert = Certificate(
                    user_id=user.id,
                    organization='Employify',
                    certificate_name=cert_name,
                    date=datetime.utcnow(),
                    description=f'Awarded for reaching {thresh} points on Employify.',
                    certificate_file=''  # no uploaded file for generated certificates
                )
                db.session.add(new_cert)
                db.session.commit()
            except Exception:
                db.session.rollback()
                logger.exception('Failed to create threshold certificate for user %s', user.id)

# Quiz Routes
@app.route('/quiz-contest')
@login_required
def quiz_contest():
    # Get available quizzes grouped by category
    quizzes = db.session.query(Quiz).order_by(Quiz.category, Quiz.difficulty_level).all()
    
    # Group quizzes by category
    quiz_categories = {}
    for quiz in quizzes:
        if quiz.category not in quiz_categories:
            quiz_categories[quiz.category] = []
        quiz_categories[quiz.category].append(quiz)
    
    # Get user's quiz attempts and scores
    user_attempts = QuizAttempt.query.filter_by(user_id=current_user.id).all()
    attempted_quiz_ids = {attempt.quiz_id for attempt in user_attempts}
    
    # Create a dictionary of best scores for each attempted quiz
    user_scores = {}
    attempts_count = {}
    for attempt in user_attempts:
        if attempt.status == 'completed':
            if attempt.quiz_id not in user_scores or attempt.score > user_scores[attempt.quiz_id]:
                user_scores[attempt.quiz_id] = attempt.score
            attempts_count[attempt.quiz_id] = attempts_count.get(attempt.quiz_id, 0) + 1
    
    return render_template('quiz_contest.html', 
                         quiz_categories=quiz_categories,
                         attempted_quiz_ids=attempted_quiz_ids,
                         user_scores=user_scores,
                         attempts_count=attempts_count)

@app.route('/quiz/<int:quiz_id>')
@login_required
def quiz_detail(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    previous_attempts = QuizAttempt.query.filter_by(
        user_id=current_user.id,
        quiz_id=quiz_id,
        status='completed'
    ).order_by(QuizAttempt.end_time.desc()).all()
    
    return render_template('quiz_detail.html', 
                         quiz=quiz,
                         previous_attempts=previous_attempts)

@app.route('/quiz/<int:quiz_id>/start', methods=['POST'])
@login_required
def start_quiz(quiz_id):
    try:
        # Debug logging
        logger.debug(f"Starting quiz {quiz_id} for user {current_user.id}")
        logger.debug(f"CSRF Token in form: {request.form.get('csrf_token')}")
        logger.debug(f"Session CSRF Token: {session.get('csrf_token')}")
        logger.debug(f"Request method: {request.method}")
        logger.debug(f"Request form data: {request.form}")
        
        quiz = Quiz.query.get_or_404(quiz_id)
        
        # Check if there's an ongoing attempt
        ongoing_attempt = QuizAttempt.query.filter_by(
            user_id=current_user.id,
            quiz_id=quiz_id,
            status='in_progress'
        ).first()
        
        if ongoing_attempt:
            return redirect(url_for('take_quiz', quiz_id=quiz_id, attempt_id=ongoing_attempt.id))
        
        # Check number of completed attempts
        completed_attempts = QuizAttempt.query.filter_by(
            user_id=current_user.id,
            quiz_id=quiz_id,
            status='completed'
        ).count()
        
        MAX_ATTEMPTS = 3  # Maximum number of attempts allowed
        if completed_attempts >= MAX_ATTEMPTS:
            flash(f'You have reached the maximum number of attempts ({MAX_ATTEMPTS}) for this quiz.', 'warning')
            return redirect(url_for('quiz_detail', quiz_id=quiz_id))
        
        # Create new attempt
        attempt = QuizAttempt(
            user_id=current_user.id,
            quiz_id=quiz_id,
            start_time=datetime.utcnow()
        )
        db.session.add(attempt)
        db.session.commit()
        
        return redirect(url_for('take_quiz', quiz_id=quiz_id, attempt_id=attempt.id))
    except Exception as e:
        logger.error(f"Error in start_quiz: {str(e)}")
        flash('An error occurred while starting the quiz. Please try again.', 'danger')
        return redirect(url_for('quiz_detail', quiz_id=quiz_id))

@app.route('/quiz/<int:quiz_id>/attempt/<int:attempt_id>')
@login_required
def take_quiz(quiz_id, attempt_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    attempt = QuizAttempt.query.get_or_404(attempt_id)
    
    # Verify attempt belongs to current user
    if attempt.user_id != current_user.id:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('quiz_contest'))
    
    # Check if attempt is still valid
    if attempt.status != 'in_progress':
        flash('This quiz attempt has already been completed', 'info')
        return redirect(url_for('quiz_detail', quiz_id=quiz_id))
    
    # Calculate time remaining
    time_elapsed = datetime.utcnow() - attempt.start_time
    time_remaining = max(0, quiz.duration_minutes * 60 - time_elapsed.total_seconds())
    
    # Auto-submit if time is up
    if time_remaining <= 0:
        return submit_quiz(quiz_id, attempt_id)
    
    return render_template('take_quiz.html',
                         quiz=quiz,
                         attempt=attempt,
                         time_remaining=int(time_remaining))

@app.route('/quiz/<int:quiz_id>/attempt/<int:attempt_id>/submit', methods=['POST'])
@login_required
def submit_quiz(quiz_id, attempt_id):
    try:
        quiz = Quiz.query.get_or_404(quiz_id)
        attempt = QuizAttempt.query.get_or_404(attempt_id)
        
        # Verify attempt belongs to current user
        if attempt.user_id != current_user.id:
            flash('Unauthorized access', 'danger')
            return redirect(url_for('quiz_contest'))
        
        # Check if attempt is already completed
        if attempt.status != 'in_progress':
            flash('This quiz attempt has already been completed', 'info')
            return redirect(url_for('quiz_detail', quiz_id=quiz_id))
        
        # Check if time is up
        time_elapsed = datetime.utcnow() - attempt.start_time
        time_remaining = quiz.duration_minutes * 60 - time_elapsed.total_seconds()
        if time_remaining <= 0:
            flash('Time is up! Your quiz has been auto-submitted.', 'info')
        
        # Process answers
        total_score = 0
        for question in quiz.questions:
            answer = request.form.get(f'question_{question.id}')
            
            if question.question_type == 'mcq':
                selected_option_id = int(answer) if answer else None
                if selected_option_id:
                    selected_option = QuestionOption.query.get(selected_option_id)
                    marks = question.marks if selected_option and selected_option.is_correct else 0
                else:
                    marks = 0
            else:
                # For descriptive questions, store answer for manual evaluation
                selected_option_id = None
                marks = 0
            
            quiz_answer = QuizAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_option_id=selected_option_id,
                descriptive_answer=answer if question.question_type == 'descriptive' else None,
                marks_obtained=marks
            )
            db.session.add(quiz_answer)
            total_score += marks
        
        # Update attempt
        attempt.end_time = datetime.utcnow()
        attempt.score = total_score
        attempt.status = 'completed'
        
        # Award points based on performance
        points_earned = total_score // 2  # 1 point for every 2 marks
        current_user.points += points_earned
        
        db.session.commit()
        
        flash(f'Quiz submitted successfully! You earned {points_earned} points.', 'success')
        return redirect(url_for('quiz_result', quiz_id=quiz_id, attempt_id=attempt_id))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while submitting your quiz. Please try again.', 'danger')
        return redirect(url_for('take_quiz', quiz_id=quiz_id, attempt_id=attempt_id))

@app.route('/quiz/<int:quiz_id>/attempt/<int:attempt_id>/result')
@login_required
def quiz_result(quiz_id, attempt_id):
    try:
        quiz = Quiz.query.get_or_404(quiz_id)
        attempt = QuizAttempt.query.get_or_404(attempt_id)
        
        # Verify attempt belongs to current user
        if attempt.user_id != current_user.id:
            flash('Unauthorized access', 'danger')
            return redirect(url_for('quiz_contest'))
        
        # Check if attempt is completed
        if attempt.status != 'completed':
            flash('This quiz attempt is not yet completed', 'info')
            return redirect(url_for('quiz_detail', quiz_id=quiz_id))
        
        # Get completed attempts count
        completed_attempts = QuizAttempt.query.filter_by(
            user_id=current_user.id,
            quiz_id=quiz_id,
            status='completed'
        ).count()
        
        return render_template('quiz_result.html',
                             quiz=quiz,
                             attempt=attempt,
                             completed_attempts=completed_attempts)
    except Exception as e:
        flash('An error occurred while loading the quiz results. Please try again.', 'danger')
        return redirect(url_for('quiz_contest'))

@app.route('/get_csrf_token')
def get_csrf_token():
    return jsonify({'csrf_token': generate_csrf()})

@app.route('/sync-wordpress')
def sync_wordpress():
    try:
        sync_challenges_from_wordpress()
        return jsonify({'status': 'success', 'message': 'Successfully synced challenges from WordPress.com'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# Admin user management routes
@app.route('/admin/users')
@login_required
def admin_users():
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/users/delete/<int:user_id>')
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    user = User.query.get(user_id)
    if user:
        db.session.delete(user)
        db.session.commit()
        flash('User deleted.', 'success')
    else:
        flash('User not found.', 'danger')
    return redirect(url_for('admin_users'))

@app.route('/admin/users/promote/<int:user_id>')
@login_required
def promote_user(user_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    user = User.query.get(user_id)
    if user and not user.is_admin:
        user.is_admin = True
        db.session.commit()
        flash('User promoted to admin.', 'success')
    else:
        flash('User not found or already admin.', 'danger')
    return redirect(url_for('admin_users'))

# Admin challenge management routes
@app.route('/admin/challenges', methods=['GET', 'POST'])
@login_required
def admin_add_challenge():
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        difficulty = request.form.get('difficulty')  # easy, medium, hard

        # Automatically categorize by difficulty for student access
        category_map = {
            'easy': 'Basic',
            'medium': 'Intermediate',
            'hard': 'Tough'
        }
        category = category_map.get(difficulty, 'General')

        # Points mapping: easy=20, medium=40, hard=60
        points_map = {
            'easy': 20,
            'medium': 40,
            'hard': 60
        }
        points_val = points_map.get(difficulty, 10)

        challenge = DailyChallenge(
            title=title,
            description=description,
            category=category,
            difficulty=difficulty,
            points=points_val,
            start_date=datetime.utcnow(),
            end_date=datetime.utcnow() + timedelta(days=30),
            is_active=True
        )
        db.session.add(challenge)
        db.session.commit()
        flash('Challenge added successfully!', 'success')
        return redirect(url_for('admin_add_challenge'))
    challenges = DailyChallenge.query.order_by(DailyChallenge.id.desc()).all()
    return render_template('admin_challenges.html', challenges=challenges)


@app.route('/admin/challenges/edit/<int:challenge_id>', methods=['GET', 'POST'])
@login_required
def admin_edit_challenge(challenge_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    challenge = DailyChallenge.query.get_or_404(challenge_id)
    if request.method == 'POST':
        challenge.title = request.form.get('title')
        challenge.description = request.form.get('description')
        challenge.category = request.form.get('category')
        challenge.difficulty = request.form.get('difficulty')
        # Update points automatically based on difficulty
        points_map = {
            'easy': 20,
            'medium': 40,
            'hard': 60
        }
        challenge.points = points_map.get(challenge.difficulty, challenge.points)
        db.session.commit()
        flash('Challenge updated successfully!', 'success')
        return redirect(url_for('admin_add_challenge'))
    return render_template('admin_edit_challenge.html', challenge=challenge)


@app.route('/admin/challenges/delete/<int:challenge_id>')
@login_required
def admin_delete_challenge(challenge_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    challenge = DailyChallenge.query.get(challenge_id)
    if challenge:
        db.session.delete(challenge)
        db.session.commit()
        flash('Challenge deleted.', 'success')
    else:
        flash('Challenge not found.', 'danger')
    return redirect(url_for('admin_add_challenge'))

@app.route('/admin/seed_python_basics')
@login_required
def seed_python_basics():
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    lessons = [
        {
            "title": "Introduction & Variables",
            "description": "What is Python? Setting up Python. Printing output. Variables and data types (int, float, string, bool)",
            "challenge": "Input: name = 'Alice'\nOutput: Hello, Alice!",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Operators & Expressions",
            "description": "Arithmetic operators (+ - * / % // **). Comparison operators (== != < > <= >=). Logical operators (and, or, not)",
            "challenge": "Input: a = 10, b = 5\nOutput: Sum = 15\nDifference = 5",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Conditional Statements",
            "description": "if, elif, else. Indentation in Python. Nested conditions",
            "challenge": "Input: marks = 75\nOutput: Grade: B",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Loops",
            "description": "for loop (range, lists, strings). while loop. break and continue",
            "challenge": "Input: n = 5\nOutput: 1\n2\n3\n4\n5",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Functions",
            "description": "Defining functions. Parameters and return values. Default arguments",
            "challenge": "Function add(a, b)\nInput: add(3, 4)\nOutput: 7",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Lists",
            "description": "Creating lists. Indexing and slicing. Adding/removing items (append, remove, pop). Iterating over lists",
            "challenge": "Input: [10, 20, 30]\nOutput: Sum = 60",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Strings",
            "description": "String indexing and slicing. Common methods (lower(), upper(), replace(), split()). f-strings for formatting",
            "challenge": "Input: 'HELLO'\nOutput: 'OLLEH'",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Dictionaries",
            "description": "Key-value pairs. Adding and removing items. Looping through dictionaries",
            "challenge": "Input: {'a': 1, 'b': 2}\nOutput: Keys: a, b\nValues: 1, 2",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Tuples & Sets",
            "description": "Tuples: immutable sequences. Sets: unique elements, set operations (union, intersection)",
            "challenge": "Input: [1, 2, 2, 3]\nOutput: {1, 2, 3}",
            "category": "Python Basics",
            "difficulty": "easy"
        },
        {
            "title": "Final Project",
            "description": "Combine all concepts into a small project. Example Project: Simple Calculator",
            "challenge": "Input: 2 + 3\nOutput: 5",
            "category": "Python Basics",
            "difficulty": "easy"
        }
    ]
    for lesson in lessons:
        # Points mapping: easy=20, medium=40, hard=60
        points_map = {
            'easy': 20,
            'medium': 40,
            'hard': 60
        }
        challenge = DailyChallenge(
            title=lesson["title"],
            description=lesson["description"] + "\nChallenge:\n" + lesson["challenge"],
            category=lesson["category"],
            difficulty=lesson["difficulty"],
            points=points_map.get(lesson["difficulty"], 10),
            start_date=datetime.utcnow(),
            end_date=datetime.utcnow() + timedelta(days=30),
            is_active=True
        )
        db.session.add(challenge)
    db.session.commit()
    flash('Python Basics course and challenges added!', 'success')
    return redirect(url_for('admin_add_challenge'))


# Admin job management routes
@app.route('/admin/jobs', methods=['GET', 'POST'])
@login_required
def admin_jobs():
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    if request.method == 'POST':
        title = request.form.get('title')
        company = request.form.get('company')
        description = request.form.get('description')
        # Some templates use 'required_skills' while model expects 'requirements'.
        # Fallback to 'required_skills' and ensure non-null to satisfy DB constraints.
        requirements = request.form.get('requirements') or request.form.get('required_skills') or ''
        location = request.form.get('location')
        salary = request.form.get('salary')
        required_skills = request.form.get('required_skills')
        experience_required = request.form.get('experience_required') or 0

        # Basic server-side validation
        if not title or not company:
            flash('Title and Company are required fields.', 'danger')
            return redirect(url_for('admin_jobs'))
        job = Job(
            title=title,
            company=company,
            description=description,
            requirements=requirements,
            location=location,
            salary=salary,
            employer_id=current_user.id,
            required_skills=required_skills,
            experience_required=float(experience_required)
        )
        db.session.add(job)
        db.session.commit()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('admin_jobs'))
    jobs = Job.query.order_by(Job.posted_date.desc()).all()
    return render_template('admin_jobs.html', jobs=jobs)
    

# Student-facing Daily Challenges list
@app.route('/daily_challenges')
@login_required
def daily_challenges():
    now = datetime.utcnow()
    # show active challenges within date range
    challenges = DailyChallenge.query.filter(DailyChallenge.is_active == True,
                                            DailyChallenge.start_date <= now,
                                            DailyChallenge.end_date >= now).order_by(DailyChallenge.start_date.desc()).all()
    return render_template('daily_challenges.html', challenges=challenges)


# Daily challenge detail and completion
@app.route('/daily_challenges/<int:challenge_id>')
@login_required
def daily_challenge_detail(challenge_id):
    challenge = DailyChallenge.query.get_or_404(challenge_id)
    # find existing attempt by current user
    attempt = DailyChallengeAttempt.query.filter_by(user_id=current_user.id, challenge_id=challenge.id).first()
    return render_template('daily_challenge_detail.html', challenge=challenge, attempt=attempt)


@app.route('/daily_challenges/complete/<int:challenge_id>', methods=['POST'])
@login_required
def complete_daily_challenge(challenge_id):
    challenge = DailyChallenge.query.get_or_404(challenge_id)
    # prevent double awarding: if user already completed, skip
    attempt = DailyChallengeAttempt.query.filter_by(user_id=current_user.id, challenge_id=challenge.id).first()
    if attempt and attempt.completed:
        flash('You have already completed this challenge.', 'info')
        return redirect(url_for('daily_challenge_detail', challenge_id=challenge.id))

    if not attempt:
        attempt = DailyChallengeAttempt(user_id=current_user.id, challenge_id=challenge.id)

    # mark completed and award points
    attempt.completed = True
    attempt.attempt_date = datetime.utcnow()
    attempt.score = challenge.points  # store score as points for now
    attempt.points_earned = challenge.points

    # add points to user account
    current_user.points = (current_user.points or 0) + challenge.points

    db.session.add(attempt)
    db.session.add(current_user)
    db.session.commit()

    # Award any automatic certificates based on new point totals
    try:
        _award_point_threshold_certificates(current_user)
    except Exception:
        logger.exception('Error awarding threshold certificates')

    flash(f'Challenge marked complete. You earned {challenge.points} points!', 'success')
    return redirect(url_for('daily_challenge_detail', challenge_id=challenge.id))
    


@app.route('/admin/jobs/edit/<int:job_id>', methods=['GET', 'POST'])
@login_required
def admin_edit_job(job_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    job = Job.query.get_or_404(job_id)
    if request.method == 'POST':
        job.title = request.form.get('title')
        job.company = request.form.get('company')
        job.description = request.form.get('description')
        job.requirements = request.form.get('requirements')
        job.location = request.form.get('location')
        job.salary = request.form.get('salary')
        job.required_skills = request.form.get('required_skills')
        try:
            job.experience_required = float(request.form.get('experience_required') or 0)
        except Exception:
            job.experience_required = 0
        db.session.commit()
        flash('Job updated successfully!', 'success')
        return redirect(url_for('admin_jobs'))
    return render_template('admin_edit_job.html', job=job)


@app.route('/admin/jobs/delete/<int:job_id>')
@login_required
def admin_delete_job(job_id):
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    job = Job.query.get(job_id)
    if job:
        db.session.delete(job)
        db.session.commit()
        flash('Job deleted.', 'success')
    else:
        flash('Job not found.', 'danger')
    return redirect(url_for('admin_jobs'))

# Admin dashboard route
@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('Access denied: Admins only.', 'danger')
        return redirect(url_for('index'))
    user_count = User.query.count()
    quiz_count = Quiz.query.count()
    result_count = QuizAttempt.query.count()
    return render_template('admin_dashboard.html', user_count=user_count, quiz_count=quiz_count, result_count=result_count)

if __name__ == '__main__':
    # Use environment variables for host and port
    port = int(os.environ.get('PORT', 3000))
    app.run(host='127.0.0.1', port=port, debug=True)
