from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, DateField, FloatField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from email.message import EmailMessage
from io import BytesIO
import base64
import math
import os
import secrets
import smtplib
from PIL import Image, ImageOps
from flask_migrate import Migrate
from werkzeug.utils import secure_filename
import cv2
import numpy as np
from emotion_model import EmotionDetector, MODEL_PATH
from database.init_db import db, User, Biodata, EmotionData, UserActivity, WeeklySummary, PasswordReset
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
if not app.config['SECRET_KEY']:
    raise RuntimeError(
        'SECRET_KEY is not set. Copy .env.example to .env and set it to the output of: '
        'python -c "import secrets; print(secrets.token_hex(32))"'
    )
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///project.db')
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 20 * 1024 * 1024  # 20 MB per request

OTP_LIFETIME = timedelta(minutes=10)
OTP_MAX_ATTEMPTS = 5

db.init_app(app)
csrf = CSRFProtect(app)
migrate = Migrate(app, db)

with app.app_context():
    db.create_all()

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Without the trained model the rest of the site still works; detection reports the problem.
emotion_detector = None
if os.path.isfile(MODEL_PATH):
    emotion_detector = EmotionDetector()
else:
    print(f"WARNING: {MODEL_PATH} not found. Emotion detection is disabled until you add it (see README).")

def log_user_activity(user_id, activity_type, details=""):
    new_activity = UserActivity(
        user_id=user_id,
        activity_type=activity_type,
        details=details
    )
    db.session.add(new_activity)
    db.session.commit()

def send_otp_email(recipient, otp):
    """Email the OTP, or print it to the server console when no mail server is configured."""
    host = os.getenv('MAIL_HOST')
    if not host:
        print(f"MAIL_HOST is not set. Password reset OTP for {recipient}: {otp}", flush=True)
        return

    username = os.getenv('MAIL_USERNAME')
    message = EmailMessage()
    message['Subject'] = 'Your EmotionLogix password reset code'
    message['From'] = os.getenv('MAIL_FROM') or username
    message['To'] = recipient
    message.set_content(f'Your password reset code is {otp}. It expires in 10 minutes.')
    with smtplib.SMTP(host, int(os.getenv('MAIL_PORT') or 587), timeout=10) as server:
        server.starttls()
        if username:
            server.login(username, os.getenv('MAIL_PASSWORD', ''))
        server.send_message(message)

def open_image(source):
    """Open an uploaded image as upright RGB. Raises if it is not a real image."""
    return ImageOps.exif_transpose(Image.open(source)).convert('RGB')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class RegistrationForm(FlaskForm):
    fname = StringField('First Name', validators=[DataRequired(), Length(max=50)])
    middle_name = StringField('Middle Name', validators=[Length(max=50)])
    lname = StringField('Last Name', validators=[DataRequired(), Length(max=50)])
    email = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    dob = DateField('Date of Birth', validators=[DataRequired()], format='%Y-%m-%d')
    profession = StringField('Profession', validators=[Length(max=100)])
    weight = FloatField('Weight', validators=[Optional()])
    height = FloatField('Height', validators=[Optional()])
    phone_number = StringField('Phone Number', validators=[Length(max=15)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

class ForgotPasswordForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Send OTP')

class ResetPasswordForm(FlaskForm):
    otp = StringField('OTP', validators=[DataRequired(), Length(min=6, max=6)])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('Reset Password')


class ChangeEmailForm(FlaskForm):
    new_email = StringField('New Email', validators=[DataRequired(), Email(), Length(max=120)])
    submit = SubmitField('Change Email')

class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('Change Password')

class DeleteAccountForm(FlaskForm):
    password = PasswordField('Enter Password to Confirm', validators=[DataRequired()])
    submit = SubmitField('Delete Account')


# Main Routes
@app.route('/')
def index():
    return redirect(url_for('login'))

# login page route
@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            session['email'] = form.email.data  # Set the session email
            log_user_activity(user.user_id, "login", "User logged in successfully")
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password. Please try again.', 'danger')
    return render_template('login.html', form=form)


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        # Check if the email already exists
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered. Please use a different email.', 'danger')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(form.password.data, method='pbkdf2:sha256')

        new_user = User(email=form.email.data, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()

        # Create biodata for the user
        new_biodata = Biodata(
            user_id=new_user.user_id,
            fname=form.fname.data,
            middle_name=form.middle_name.data,
            lname=form.lname.data,
            dob=form.dob.data,
            profession=form.profession.data,
            weight=form.weight.data,
            height=form.height.data,
            phone_number=form.phone_number.data
        )
        db.session.add(new_biodata)
        db.session.commit()

        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            now = datetime.utcnow()
            reset = PasswordReset.query.filter_by(user_id=user.user_id).first()
            # Only one code per 10 minutes, so guesses can't be refreshed by asking for new codes
            if not reset or reset.expires_at < now:
                otp = f'{secrets.randbelow(10**6):06d}'
                if not reset:
                    reset = PasswordReset(user_id=user.user_id)
                    db.session.add(reset)
                reset.otp_hash = generate_password_hash(otp, method='pbkdf2:sha256')
                reset.expires_at = now + OTP_LIFETIME
                reset.attempts = 0
                try:
                    send_otp_email(user.email, otp)
                    db.session.commit()
                except (OSError, smtplib.SMTPException) as e:
                    db.session.rollback()
                    print(f"Error sending password reset email: {e}")

        # Same answer whether or not the account exists
        session['reset_email'] = form.email.data
        flash('If that email is registered, a 6-digit code has been sent to it. '
              'It is valid for 10 minutes, and a new one can be requested after that.', 'success')
        return redirect(url_for('reset_password'))
    return render_template('forgot_password.html', form=form)

def otp_is_valid(user, otp):
    """Check an OTP, counting every try before looking at the code."""
    if not user:
        return False
    counted = PasswordReset.query.filter(
        PasswordReset.user_id == user.user_id,
        PasswordReset.expires_at >= datetime.utcnow(),
        PasswordReset.attempts < OTP_MAX_ATTEMPTS
    ).update({PasswordReset.attempts: PasswordReset.attempts + 1}, synchronize_session=False)
    db.session.commit()
    if not counted:
        return False
    reset = PasswordReset.query.filter_by(user_id=user.user_id).first()
    return reset is not None and check_password_hash(reset.otp_hash, otp)

@app.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    email = session.get('reset_email')
    if not email:
        flash('Enter your email to get a reset code first.', 'danger')
        return redirect(url_for('forgot_password'))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=email).first()
        if otp_is_valid(user, form.otp.data):
            user.password = generate_password_hash(form.new_password.data, method='pbkdf2:sha256')
            PasswordReset.query.filter_by(user_id=user.user_id).delete()
            db.session.commit()
            session.pop('reset_email', None)
            flash('Password reset successfully! Please login with your new password.', 'success')
            return redirect(url_for('login'))
        flash('Invalid or expired OTP. Please try again.', 'danger')
    return render_template('reset_password.html', form=form)

# Dashboard Route
@app.route('/dashboard')
def dashboard():
    if 'email' not in session:
        flash('You must be logged in to access the dashboard.', 'danger')
        return redirect(url_for('login'))
    return render_template('dashboard.html')

# Biodata Route
@app.route('/biodata')
def biodata():
    if 'email' not in session:
        flash('You must be logged in to view your biodata.', 'danger')
        return redirect(url_for('login'))

    user = User.query.filter_by(email=session.get('email')).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('login'))

    biodata = Biodata.query.filter_by(user_id=user.user_id).first()
    return render_template('biodata.html', biodata=biodata, user=user)  # Pass `user` to the template
    
@app.route('/summary')
def summary():
    if 'email' not in session:
        flash('You must be logged in to view the summary.', 'danger')
        return redirect(url_for('login'))

    user = User.query.filter_by(email=session['email']).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('login'))

    # Instead of filtering by week_start_date, fetch the latest summary entry
    weekly_summary = WeeklySummary.query.filter_by(user_id=user.user_id).order_by(WeeklySummary.summary_id.desc()).first()

    if not weekly_summary:
        flash('No summary data available.', 'warning')
        return render_template('summary.html', emotion_percentages=None, most_frequent_emotion="None", total_detections=0)

    emotion_percentages = {
        'happy': weekly_summary.happy_percentage or 0.0,
        'sad': weekly_summary.sad_percentage or 0.0,
        'angry': weekly_summary.angry_percentage or 0.0,
        'neutral': weekly_summary.neutral_percentage or 0.0,
        'disgust': weekly_summary.disgust_percentage or 0.0,
        'fear': weekly_summary.fear_percentage or 0.0,
        'surprise': weekly_summary.surprise_percentage or 0.0
    }

    return render_template('summary.html',
                           emotion_percentages=emotion_percentages,
                           most_frequent_emotion=weekly_summary.most_frequent_emotion,
                           total_detections=weekly_summary.total_detections)

# Account Route
@app.route('/account', methods=['GET', 'POST'])
def account():
    if 'email' not in session:
        flash('You must be logged in to access your account.', 'danger')
        return redirect(url_for('login'))

    user = User.query.filter_by(email=session.get('email')).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('login'))

    change_email_form = ChangeEmailForm()
    change_password_form = ChangePasswordForm()
    delete_account_form = DeleteAccountForm() 
    # Both forms post here, so only validate the one that was submitted
    if 'new_email' in request.form:
        if change_email_form.validate_on_submit():
            new_email = change_email_form.new_email.data
            existing = User.query.filter_by(email=new_email).first()
            if existing and existing.user_id != user.user_id:
                flash('Email already registered. Please use a different email.', 'danger')
            else:
                user.email = new_email
                db.session.commit()
                session['email'] = user.email
                flash('Email updated successfully!', 'success')
            return redirect(url_for('account'))
    elif change_password_form.validate_on_submit():
        if check_password_hash(user.password, change_password_form.current_password.data):
            user.password = generate_password_hash(change_password_form.new_password.data, method='pbkdf2:sha256')
            db.session.commit()
            flash('Password updated successfully!', 'success')
            return redirect(url_for('account'))
        else:
            flash('Incorrect current password.', 'danger')

    return render_template(
        'account.html',
        change_email_form=change_email_form,
        change_password_form=change_password_form,
        delete_account_form=delete_account_form  
    )

# Logout Route
@app.route('/logout')
def logout():
    if 'email' in session:
        user = User.query.filter_by(email=session['email']).first()
        if user:
            log_user_activity(user.user_id, "logout", "User logged out")

    session.pop('email', None)  # Remove the user's email from the session
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))


# Emotion Detection Route
@app.route('/emotion_detection')
def emotion_detection():
    if 'email' not in session:
        flash('You must be logged in to access emotion detection.', 'danger')
        return redirect(url_for('login'))
    return render_template('emotion_detection.html')

@app.route('/update_biodata/<field>', methods=['POST'])
def update_biodata(field):
    if 'email' not in session:
        return jsonify(success=False, message="You must be logged in to update biodata.")

    user = User.query.filter_by(email=session.get('email')).first()
    if not user:
        return jsonify(success=False, message="User not found.")

    biodata = Biodata.query.filter_by(user_id=user.user_id).first()
    if not biodata:
        return jsonify(success=False, message="Biodata not found.")

    data = request.get_json()
    value = str(data.get('value') or '').strip()
    max_lengths = {'profession': 100, 'phone_number': 15}
    if field in max_lengths:
        if len(value) > max_lengths[field]:
            return jsonify(success=False, message=f"Must be at most {max_lengths[field]} characters.")
        setattr(biodata, field, value)
    elif field in ('weight', 'height'):
        try:
            number = float(value) if value else None
        except ValueError:
            number = math.nan
        if number is not None and not (math.isfinite(number) and number > 0):
            return jsonify(success=False, message="Please enter a positive number.")
        setattr(biodata, field, number)
    else:
        return jsonify(success=False, message="Invalid field.")

    db.session.commit()
    return jsonify(success=True)

@app.route('/upload_profile_pic', methods=['POST'])
def upload_profile_pic():
    if 'email' not in session:
        flash('You must be logged in to upload a profile picture.', 'danger')
        return redirect(url_for('biodata'))

    user = User.query.filter_by(email=session.get('email')).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('biodata'))

    biodata = Biodata.query.filter_by(user_id=user.user_id).first()
    if not biodata:
        flash('Biodata not found.', 'danger')
        return redirect(url_for('biodata'))

    if 'profile_pic' not in request.files:
        flash('No file uploaded.', 'danger')
        return redirect(url_for('biodata'))

    file = request.files['profile_pic']
    if file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('biodata'))

    try:
        image = open_image(file.stream)
    except Exception:
        flash('That file is not a supported image.', 'danger')
        return redirect(url_for('biodata'))

    try:
        # Ensure the uploads folder exists inside static/
        upload_folder = os.path.join(app.static_folder, 'uploads')
        os.makedirs(upload_folder, exist_ok=True)

        # Re-encode so only real image data is ever served, whatever was uploaded
        image.thumbnail((512, 512))
        filename = f"profile_{user.user_id}.jpg"
        image.save(os.path.join(upload_folder, filename), 'JPEG')

        # Update the database with the new profile picture filename
        biodata.profile_pic = filename
        db.session.commit()

        flash('Profile picture uploaded successfully!', 'success')
    except Exception as e:
        print(f"Error uploading profile picture: {e}")
        flash('An error occurred while uploading the profile picture. Please try again.', 'danger')

    return redirect(url_for('biodata'))

@app.route('/detect_emotion', methods=['POST'])
def detect_emotion():
    if 'email' not in session:
        return jsonify(success=False, message="You must be logged in.")

    user = User.query.filter_by(email=session['email']).first()
    if not user:
        return jsonify(success=False, message="User not found.")

    if emotion_detector is None:
        return jsonify(success=False, message="The emotion model file is missing on the server.")

    data = request.get_json()
    image_data = data.get('image')

    if not image_data:
        return jsonify(success=False, message="No image data received.")

    try:
        # Decode Base64 Image
        if image_data.startswith('data:image'):
            image_data = image_data.split(',')[1]
        image_data = base64.b64decode(image_data)

        # Open the image from the decoded bytes
        image = np.array(open_image(BytesIO(image_data)))
        image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

        # Save Image
        filename = secure_filename(f"{str(datetime.utcnow().timestamp())}.png")
        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        cv2.imwrite(upload_path, image)

        # Detect Faces
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = emotion_detector.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

        if len(faces) == 0:
            return jsonify(success=False, message="No face detected.")

        # Find the largest face
        (x, y, w, h) = max(faces, key=lambda f: f[2] * f[3])
        face_img = image[y:y+h, x:x+w]

        # Process Detected Face
        processed_face = emotion_detector.preprocess_face(face_img)
        predictions = emotion_detector.model.predict(processed_face)
        emotion_percentages = {emotion: float(predictions[0][i] * 100) for i, emotion in enumerate(emotion_detector.emotion_labels)}

        # Find the most dominant emotion
        most_frequent_emotion = max(emotion_percentages, key=emotion_percentages.get)

        # Save Emotion Data to `EmotionData`
        new_emotion_data = EmotionData(
            user_id=user.user_id,
            image_path=upload_path,
            detected_at=datetime.utcnow(),
            happy=emotion_percentages.get('Happy', 0),
            sad=emotion_percentages.get('Sad', 0),
            angry=emotion_percentages.get('Angry', 0),
            neutral=emotion_percentages.get('Neutral', 0),
            disgust=emotion_percentages.get('Disgust', 0),
            fear=emotion_percentages.get('Fear', 0),
            surprise=emotion_percentages.get('Surprise', 0)
        )
        db.session.add(new_emotion_data)

        # Get start and end of the current week
        today = datetime.today().date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6) 

        weekly_summary = WeeklySummary.query.filter(
            WeeklySummary.user_id == user.user_id,
            WeeklySummary.week_start_date == start_of_week
        ).first()

        if weekly_summary:
            prev_count = weekly_summary.total_detections
            weekly_summary.total_detections += 1 

            #Rolling average calculation
            weekly_summary.happy_percentage = ((weekly_summary.happy_percentage * prev_count) + emotion_percentages['Happy']) / weekly_summary.total_detections
            weekly_summary.sad_percentage = ((weekly_summary.sad_percentage * prev_count) + emotion_percentages['Sad']) / weekly_summary.total_detections
            weekly_summary.angry_percentage = ((weekly_summary.angry_percentage * prev_count) + emotion_percentages['Angry']) / weekly_summary.total_detections
            weekly_summary.neutral_percentage = ((weekly_summary.neutral_percentage * prev_count) + emotion_percentages['Neutral']) / weekly_summary.total_detections
            weekly_summary.disgust_percentage = ((weekly_summary.disgust_percentage * prev_count) + emotion_percentages['Disgust']) / weekly_summary.total_detections
            weekly_summary.fear_percentage = ((weekly_summary.fear_percentage * prev_count) + emotion_percentages['Fear']) / weekly_summary.total_detections
            weekly_summary.surprise_percentage = ((weekly_summary.surprise_percentage * prev_count) + emotion_percentages['Surprise']) / weekly_summary.total_detections

            #Update most frequent emotion
            all_emotions = {
                'Happy': weekly_summary.happy_percentage,
                'Sad': weekly_summary.sad_percentage,
                'Angry': weekly_summary.angry_percentage,
                'Neutral': weekly_summary.neutral_percentage,
                'Disgust': weekly_summary.disgust_percentage,
                'Fear': weekly_summary.fear_percentage,
                'Surprise': weekly_summary.surprise_percentage
            }
            weekly_summary.most_frequent_emotion = max(all_emotions, key=all_emotions.get)

        else:
            # Create a new row if none exists
            weekly_summary = WeeklySummary(
                user_id=user.user_id,
                week_start_date=start_of_week,
                week_end_date=end_of_week,
                total_detections=1,
                most_frequent_emotion=most_frequent_emotion,
                happy_percentage=emotion_percentages['Happy'],
                sad_percentage=emotion_percentages['Sad'],
                angry_percentage=emotion_percentages['Angry'],
                neutral_percentage=emotion_percentages['Neutral'],
                disgust_percentage=emotion_percentages['Disgust'],
                fear_percentage=emotion_percentages['Fear'],
                surprise_percentage=emotion_percentages['Surprise']
            )
            db.session.add(weekly_summary)

        db.session.commit()

        return jsonify(success=True, results=emotion_percentages)

    except Exception as e:
        db.session.rollback()
        print(f"Error processing image: {e}")
        return jsonify(success=False, message="Error processing the image. Try again.")

@app.route('/delete_account', methods=['POST'])
def delete_account():
    if 'email' not in session:
        flash('You must be logged in to delete your account.', 'danger')
        return redirect(url_for('login'))

    user = User.query.filter_by(email=session.get('email')).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('account'))

    form = DeleteAccountForm()
    if form.validate_on_submit():
        if check_password_hash(user.password, form.password.data):
            # Delete user data
            Biodata.query.filter_by(user_id=user.user_id).delete()
            EmotionData.query.filter_by(user_id=user.user_id).delete()
            UserActivity.query.filter_by(user_id=user.user_id).delete()
            WeeklySummary.query.filter_by(user_id=user.user_id).delete()
            PasswordReset.query.filter_by(user_id=user.user_id).delete()
            User.query.filter_by(user_id=user.user_id).delete()
            db.session.commit()
            
            session.pop('email', None)  # Log out the user
            flash('Your account has been deleted successfully.', 'success')
            return redirect(url_for('register'))
        else:
            flash('Incorrect password. Account deletion failed.', 'danger')

    return redirect(url_for('account'))

# Run the application
if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')