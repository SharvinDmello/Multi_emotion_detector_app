from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# Create a SQLAlchemy instance
db = SQLAlchemy()

# Define the User table
class User(db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

# Define the Biodata table
class Biodata(db.Model):
    __tablename__ = 'biodata'
    biodata_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    fname = db.Column(db.String(50), nullable=False)
    middle_name = db.Column(db.String(50))
    lname = db.Column(db.String(50), nullable=False)
    dob = db.Column(db.Date, nullable=False)
    profession = db.Column(db.String(100))
    weight = db.Column(db.Float)
    height = db.Column(db.Float)
    phone_number = db.Column(db.String(15))
    updated_at = db.Column(db.DateTime, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    profile_pic = db.Column(db.String(200))  # New column for profile picture

# Define the EmotionData table
class EmotionData(db.Model):
    __tablename__ = 'emotion_data'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    image_path = db.Column(db.String(255))
    detected_at = db.Column(db.DateTime, nullable=False)
    happy = db.Column(db.Float, default=0)
    sad = db.Column(db.Float, default=0)
    angry = db.Column(db.Float, default=0)
    neutral = db.Column(db.Float, default=0)
    disgust = db.Column(db.Float, default=0)
    fear = db.Column(db.Float, default=0)
    surprise = db.Column(db.Float, default=0)

    user = db.relationship('User', backref=db.backref('emotion_data', lazy=True))

# Define the Weekly Summary table
class WeeklySummary(db.Model):
    __tablename__ = 'weekly_summary'
    summary_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    week_start_date = db.Column(db.Date, nullable=False)
    week_end_date = db.Column(db.Date, nullable=False)
    happy_percentage = db.Column(db.Float, default=0.0)
    sad_percentage = db.Column(db.Float, default=0.0)
    angry_percentage = db.Column(db.Float, default=0.0)
    neutral_percentage = db.Column(db.Float, default=0.0)
    disgust_percentage = db.Column(db.Float, default=0.0) 
    fear_percentage = db.Column(db.Float, default=0.0)  
    surprise_percentage = db.Column(db.Float, default=0.0) 
    total_detections = db.Column(db.Integer, default=0)
    most_frequent_emotion = db.Column(db.String(50), default="None")
    user = db.relationship('User', backref=db.backref('weekly_summaries', lazy=True))

# Define the User Activity Log table
class UserActivity(db.Model):
    __tablename__ = 'user_activity'
    activity_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)
    activity_time = db.Column(db.DateTime, default=db.func.current_timestamp())
    details = db.Column(db.String(200))  # Additional details about the activity

# Define the Password Reset table (one pending OTP per user)
class PasswordReset(db.Model):
    __tablename__ = 'password_resets'
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), primary_key=True)
    otp_hash = db.Column(db.String(120), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
