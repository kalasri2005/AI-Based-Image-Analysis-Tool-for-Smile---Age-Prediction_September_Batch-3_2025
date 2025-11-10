from flask import Flask, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from tensorflow.keras.models import load_model
import cv2
import numpy as np
import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this to a secure key in production
app.config['SESSION_COOKIE_SAMESITE'] = 'None'
app.config['SESSION_COOKIE_SECURE'] = False
CORS(app, supports_credentials=True)  # Enable CORS for frontend-backend communication with credentials

# Load models (assuming they are in models/ directory)
MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', 'models')
try:
    smile_model = load_model(os.path.join(MODEL_DIR, 'smile_model.h5'))
    age_model = load_model(os.path.join(MODEL_DIR, 'age_model.h5'))
    models_loaded = True
except Exception as e:
    print(f"Warning: Could not load models: {e}. Using dummy predictions.")
    smile_model = None
    age_model = None
    models_loaded = False

# Load Haar cascade for face detection - try multiple cascades for better detection
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
if face_cascade.empty():
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt.xml')
    if face_cascade.empty():
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_alt2.xml')
        if face_cascade.empty():
            print("Error: Could not load any Haar cascade for face detection.")
        else:
            print("Using haarcascade_frontalface_alt2.xml")
    else:
        print("Using haarcascade_frontalface_alt.xml")
else:
    print("Using haarcascade_frontalface_default.xml")

def preprocess_image(img):
    # Convert to grayscale for face detection
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Try different parameters for better detection
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
    if len(faces) == 0:
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.05, minNeighbors=3, minSize=(20, 20))
    if len(faces) == 0:
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=2, minSize=(15, 15))

    print(f"Detected {len(faces)} faces")  # Debug logging
    if len(faces) == 0:
        return None, None

    # Take the largest face
    faces = sorted(faces, key=lambda x: x[2] * x[3], reverse=True)
    x, y, w, h = faces[0]
    face_roi = img[y:y+h, x:x+w]
    # Resize to model input size (assume 64x64 for simplicity, adjust as needed)
    face_roi = cv2.resize(face_roi, (64, 64))
    face_roi = face_roi / 255.0  # Normalize
    face_roi = np.expand_dims(face_roi, axis=0)
    return face_roi, (x, y, w, h)

@app.route('/predict', methods=['POST'])
def predict():
    if 'image' not in request.files:
        print("No image in request.files")
        return jsonify({'error': 'No image provided'}), 400
    file = request.files['image']
    print(f"Received file: {file.filename}")
    file_data = file.read()
    print(f"File size: {len(file_data)} bytes")
    img = cv2.imdecode(np.frombuffer(file_data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        print("Failed to decode image")
        return jsonify({'error': 'Invalid image'}), 400
    print(f"Image shape: {img.shape}")

    face_roi, face_coords = preprocess_image(img)
    if face_roi is None:
        return jsonify({'error': 'No face detected'}), 400

    if models_loaded:
        # Predict smile (assume binary classification: 0 no smile, 1 smile)
        smile_pred = smile_model.predict(face_roi)[0][0]
        smile = 'Smiling' if smile_pred > 0.5 else 'Not Smiling'

        # Predict age (assume regression output)
        age_pred = age_model.predict(face_roi)[0][0]
        age = int(age_pred)
    else:
        # Dummy predictions
        import random
        smile = random.choice(['Smiling', 'Not Smiling'])
        age = random.randint(20, 60)

    return jsonify({'smile': smile, 'age': int(age), 'face_coords': [int(x) for x in face_coords]})

def get_db_connection():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL)')
    conn.commit()
    conn.close()

init_db()

@app.route('/signup', methods=['POST'])
def signup():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    hashed_password = generate_password_hash(password)
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
        conn.commit()
        return jsonify({'message': 'User created successfully'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Username already exists'}), 400
    finally:
        conn.close()

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    if user and check_password_hash(user['password'], password):
        session['user_id'] = user['id']
        return jsonify({'message': 'Login successful'}), 200
    return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return jsonify({'message': 'Logout successful'}), 200

@app.route('/check_auth')
def check_auth():
    if 'user_id' in session:
        return jsonify({'authenticated': True}), 200
    return jsonify({'authenticated': False}), 401

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
