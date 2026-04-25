# Emotion Detection System

A comprehensive emotion detection system built with Flask, SQLAlchemy, and TensorFlow/Keras. This project provides both a web-based dashboard for tracking user emotions over time and a real-time webcam testing script.

## Features

- **Real-time Emotion Detection**: Capture video from a webcam and detect emotions using a pre-trained CNN model.
- **User Authentication**: Secure registration and login system with password hashing and session management.
- **User Dashboard**: Track emotional trends with weekly summaries and detection history.
- **Biodata Management**: Store and update user profile information.
- **History & Logs**: View detailed logs of user activity and past emotion detections.

## Project Structure

- `app.py`: Main Flask application handling routes, user sessions, and database interactions.
- `emotion_model.py`: Core logic for emotion detection using TensorFlow and OpenCV.
- `database/init_db.py`: SQLAlchemy models for Users, Biodata, EmotionData, and WeeklySummaries.
- `realtime_test.py`: Standalone script for real-time webcam emotion detection.
- `static/`: Contains CSS, JavaScript, and uploaded profile pictures.
- `templates/`: HTML templates for the web interface.

## Setup Instructions

### Prerequisites

- Python 3.8+
- Webcam (for emotion detection)

### Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install flask flask-sqlalchemy flask-migrate flask-wtf wtforms werkzeug pillow opencv-python numpy tensorflow python-dotenv
   ```

4. **Configure Environment Variables**:
   Copy `.env.example` to `.env` and update the values:
   ```bash
   cp .env.example .env
   ```
   Edit `.env`:
   - `SECRET_KEY`: A secure random string for Flask sessions.
   - `DATABASE_URL`: Your database connection string (defaults to SQLite).

5. **Initialize the Database**:
   ```bash
   flask db init
   flask db migrate
   flask db upgrade
   ```
   *Note: The app will also automatically create tables on first run via `db.create_all()`.*

## Usage

### Running the Web Application

Start the Flask development server:
```bash
python app.py
```
Open your browser and navigate to `http://127.0.0.1:5000/`.

### Running Real-time Detection

To test the emotion detection model directly via your webcam:
```bash
python realtime_test.py
```
Press `q` to exit the webcam window.

## Security Note

This project uses `.env` files to manage sensitive configurations. Ensure `.env` is never committed to version control (it is included in `.gitignore`).

## License

[MIT License](LICENSE)
