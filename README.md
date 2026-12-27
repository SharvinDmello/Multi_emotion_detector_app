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
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   Copy `.env.example` to `.env` and update the values:
   ```bash
   cp .env.example .env
   ```
   Edit `.env`:
   - `SECRET_KEY`: Required. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`.
   - `DATABASE_URL`: Your database connection string (defaults to SQLite). For PostgreSQL, also `pip install psycopg2-binary`.
   - `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`: SMTP server for password reset codes. If `MAIL_HOST` is empty, codes are printed in the server console.
   - `FLASK_DEBUG`: Set to `1` for local development only.

5. **Add the trained model**:
   Put `emotion_detection_model.h5` in the project root. It is not included in this repository; to create it, run `model.ipynb` with the training images in `Datastet/train` and `Datastet/test`, one subfolder per emotion. Without it the site runs, but emotion detection is disabled.

6. **Initialize the Database**:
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
