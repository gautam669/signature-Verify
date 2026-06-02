import os
import sqlite3
import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import base64
import joblib
from sklearn.ensemble import RandomForestClassifier

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_signature_app'
DATABASE = 'database.db'
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        db.commit()

def init_model():
    """Checks if model.pkl exists; if not, creates a dummy RandomForest model for testing."""
    model_path = 'model.pkl'
    if not os.path.exists(model_path) and not os.path.exists('model/model.pkl'):
        print("Model not found. Creating a temporary dummy model for testing...")
        # Create dummy data (10 samples, 10000 features for 100x100 images)
        X_dummy = np.random.rand(10, 10000)
        y_dummy = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0] # 1=Genuine, 0=Forged
        
        model = RandomForestClassifier(n_estimators=10)
        model.fit(X_dummy, y_dummy)
        
        # Ensure 'model/' directory exists if we wanted to save there, but root is requested
        joblib.dump(model, model_path)
        print(f"Dummy model saved to {model_path}")

def get_model_path():
    """Returns the available model path, checking root and model/ folder."""
    paths = ['model.pkl', 'model/model.pkl']
    for p in paths:
        if os.path.exists(p):
            return p
    return None

# --- Utility Functions ---

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def ensure_user_dirs(username):
    ref_path = os.path.join(app.config['UPLOAD_FOLDER'], username, 'reference')
    test_path = os.path.join(app.config['UPLOAD_FOLDER'], username, 'test')
    os.makedirs(ref_path, exist_ok=True)
    os.makedirs(test_path, exist_ok=True)
    return ref_path, test_path

# --- Image Processing Functions ---

def preprocess_image(image_path):
    """Loads image in grayscale, resizes, applies blur and binary threshold."""
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None
    # Resize to 300x150
    img = cv2.resize(img, (300, 150))
    # Apply Gaussian Blur
    img = cv2.GaussianBlur(img, (5, 5), 0)
    # Apply Adaptive Thresholding
    img = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2)
    return img

def calculate_ssim(img1, img2):
    """Calculates Structural Similarity Index."""
    score, _ = ssim(img1, img2, full=True)
    return score

def calculate_orb(img1, img2):
    """Calculates ORB matching score (0 to 1)."""
    orb = cv2.ORB_create()
    
    kp1, des1 = orb.detectAndCompute(img1, None)
    kp2, des2 = orb.detectAndCompute(img2, None)
    
    if des1 is None or des2 is None:
         return 0.0
         
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    
    if len(matches) == 0:
        return 0.0
    
    # Normalize score
    score = len(matches) / max(len(kp1), len(kp2), 1)
    return score

# --- Routes ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        if not username or not password:
            flash('Username and password are required!', 'danger')
            return redirect(url_for('register'))
            
        hashed_password = generate_password_hash(password)
        db = get_db()
        
        try:
            db.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
            db.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash('Logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    username = session['username']
    ref_path, _ = ensure_user_dirs(username)
    
    if request.method == 'POST':
        if 'reference_images' not in request.files:
            flash('No file part', 'danger')
            return redirect(url_for('dashboard'))
            
        files = request.files.getlist('reference_images')
        
        saved_count = 0
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(ref_path, filename))
                saved_count += 1
                
        if saved_count > 0:
            flash(f'Successfully uploaded {saved_count} reference signature(s).', 'success')
        else:
            flash('No valid images were uploaded.', 'warning')
            
        return redirect(url_for('dashboard'))
        
    # Get current reference images
    ref_images = os.listdir(ref_path)
    return render_template('dashboard.html', ref_images=ref_images, ref_count=len(ref_images), username=username)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    username = session['username']
    ref_path, test_path = ensure_user_dirs(username)
    
    ref_images = os.listdir(ref_path)
    
    if request.method == 'POST':
        # Validations
        if len(ref_images) < 5:
            flash('A minimum of 5 reference signatures are required for verification.', 'danger')
            return redirect(url_for('verify'))
            
        if 'test_image' not in request.files:
            flash('No test image uploaded.', 'danger')
            return redirect(url_for('verify'))
            
        file = request.files['test_image']
        if file.filename == '':
            flash('No selected file', 'danger')
            return redirect(url_for('verify'))
            
        if file and allowed_file(file.filename):
            # Clear old test images first
            for f in os.listdir(test_path):
                os.remove(os.path.join(test_path, f))
                
            filename = secure_filename(file.filename)
            test_img_path = os.path.join(test_path, filename)
            file.save(test_img_path)
            
            # --- Verification Logic ---
            test_img = preprocess_image(test_img_path)
            if test_img is None:
                flash('Error processing test image.', 'danger')
                return redirect(url_for('verify'))
            
            combined_scores = []
            orb_scores = []
            ssim_scores = []
            
            for ref_name in ref_images:
                ref_img_path = os.path.join(ref_path, ref_name)
                ref_img = preprocess_image(ref_img_path)
                
                if ref_img is not None:
                    o_score = calculate_orb(ref_img, test_img)
                    s_score = calculate_ssim(ref_img, test_img)
                    
                    # Prevent negative SSIM scores
                    s_score = max(s_score, 0.0)
                    
                    combined = (o_score * 0.4) + (s_score * 0.6)
                    
                    print("ORB:", o_score)
                    print("SSIM:", s_score)
                    print("FINAL:", combined)
                    
                    combined_scores.append(combined)
                    orb_scores.append(o_score)
                    ssim_scores.append(s_score)
                    
            if not combined_scores:
                flash('Could not process reference images.', 'danger')
                return redirect(url_for('verify'))
                
            average_score = sum(combined_scores) / len(combined_scores)
            avg_orb = sum(orb_scores) / len(orb_scores)
            avg_ssim = sum(ssim_scores) / len(ssim_scores)
            
            is_genuine = average_score >= 0.5
            confidence = average_score * 100
            
            result_data = {
                'genuine': is_genuine,
                'confidence': round(confidence, 2)
            }
            
            return render_template('verify.html', ref_count=len(ref_images), result=result_data, username=username)
            
    return render_template('verify.html', ref_count=len(ref_images), username=username)

@app.route('/clear_test', methods=['POST'])
def clear_test():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    username = session['username']
    _, test_path = ensure_user_dirs(username)
    for f in os.listdir(test_path):
        os.remove(os.path.join(test_path, f))
    flash('Test images cleared.', 'success')
    return redirect(url_for('verify'))

@app.route('/predict_drawn', methods=['GET', 'POST'])
def predict_drawn():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    result = None
    image_data_url = None
    username = session['username']

    if request.method == 'POST':
        image_data = request.form.get('signature_image')
        if image_data:
            try:
                # Extract base64 part
                header, encoded = image_data.split(",", 1)
                decoded_image = base64.b64decode(encoded)
                
                # Save it temporarily
                import time
                filename = f'drawn_signature_{username}_{int(time.time())}.png'
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                with open(filepath, 'wb') as f:
                    f.write(decoded_image)
                
                # Preprocess the image using OpenCV (grayscale, resize to 100x100, threshold)
                img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    img = cv2.resize(img, (100, 100))
                    # Thresholding
                    _, img_thresh = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
                    
                    # Assume model expects a 1D array of size 10000
                    img_flat = img_thresh.flatten().reshape(1, -1)
                    
                    m_path = get_model_path()
                    if not m_path:
                        flash("Model not found. Please upload or train the model.", "danger")
                    else:
                        model = joblib.load(m_path)
                        prediction = model.predict(img_flat)
                        
                        pred_class = int(prediction[0])
                        # Generally 1=Genuine, 0=Forged
                        status = "Genuine" if pred_class == 1 else "Forged"
                        
                        result = {
                            'genuine': True if pred_class == 1 else False,
                            'status': status
                        }
                        image_data_url = image_data
            except Exception as e:
                flash(f"Error processing image or model: {str(e)}", "danger")
    return render_template('predict_drawn.html', result=result, image_data=image_data_url)

@app.route('/predict_camera', methods=['GET', 'POST'])
def predict_camera():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    result = None
    image_data_url = None
    username = session['username']

    if request.method == 'POST':
        image_data = request.form.get('camera_image')
        if image_data:
            try:
                # Extract base64 part
                header, encoded = image_data.split(",", 1)
                decoded_image = base64.b64decode(encoded)
                
                # Save it to static folder as requested
                filename = 'camera_capture.png'
                filepath = os.path.join('static', filename)
                with open(filepath, 'wb') as f:
                    f.write(decoded_image)
                
                # Preprocess the image using OpenCV (grayscale, resize to 100x100, threshold)
                img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    img = cv2.resize(img, (100, 100))
                    # Thresholding (using same logic as predict_drawn for consistency)
                    _, img_thresh = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
                    
                    # Assume model expects a 1D array of size 10000
                    img_flat = img_thresh.flatten().reshape(1, -1)
                    
                    m_path = get_model_path()
                    if not m_path:
                        flash("Model not found. Please upload or train the model.", "danger")
                    else:
                        model = joblib.load(m_path)
                        prediction = model.predict(img_flat)
                        
                        pred_class = int(prediction[0])
                        # Generally 1=Genuine, 0=Forged
                        status = "Genuine" if pred_class == 1 else "Forged"
                        
                        result = {
                            'genuine': True if pred_class == 1 else False,
                            'status': status
                        }
                        image_data_url = image_data
            except Exception as e:
                flash(f"Error processing image or model: {str(e)}", "danger")

    return render_template('predict_camera.html', result=result, image_data=image_data_url)

if __name__ == '__main__':
    init_db()
    init_model()
    app.run(debug=True)
