from flask import Flask, render_template, request, redirect, session, jsonify, send_file, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
from functools import wraps

app = Flask(__name__)
app.secret_key = "your-secret-key-change-in-production-2024"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500MB max file size

db = SQLAlchemy(app)

# Create upload folder if it doesn't exist
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# ==================== MODELS ====================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # admin/user
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship with cascade delete
    posts = db.relationship('Post', backref='author', lazy=True, cascade='all, delete-orphan')

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    file_url = db.Column(db.String(500))
    file_type = db.Column(db.String(50), nullable=False)  # Store the actual file type
    text_content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        # Safely get username with error handling
        username = 'Unknown'
        if self.author:
            username = self.author.username
        
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': username,
            'file_url': self.file_url,
            'file_type': self.file_type,
            'text_content': self.text_content,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else ''
        }

# ==================== INIT DATABASE ====================

with app.app_context():
    # Drop all tables and recreate
    db.drop_all()
    db.create_all()
    
    # Create admin user
    admin = User(
        username='admin',
        password=generate_password_hash('Admin@123'),
        role='admin'
    )
    db.session.add(admin)
    db.session.commit()
    print("="*50)
    print("✅ Database created successfully!")
    print("👑 Admin user created: admin / Admin@123")
    print("📁 All file types are now allowed!")
    print("="*50)

# ==================== AUTH DECORATORS ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        user = User.query.get(session['user_id'])
        if not user or user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function

# ==================== HELPER FUNCTIONS ====================

def get_file_type_from_filename(filename):
    """Detect file type based on extension"""
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    
    # Image types
    if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'ico', 'tiff']:
        return 'image'
    # Video types
    elif ext in ['mp4', 'webm', 'mov', 'avi', 'mkv', 'flv', 'wmv', 'm4v', 'mpg', 'mpeg']:
        return 'video'
    # Audio types
    elif ext in ['mp3', 'wav', 'ogg', 'm4a', 'flac', 'aac', 'wma']:
        return 'audio'
    # Document types
    elif ext in ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'rtf', 'odt', 'ods', 'odp']:
        return 'document'
    # Archive types
    elif ext in ['zip', 'rar', '7z', 'tar', 'gz', 'bz2']:
        return 'archive'
    # Code files
    elif ext in ['py', 'js', 'html', 'css', 'json', 'xml', 'java', 'cpp', 'c', 'php', 'rb', 'go', 'rs']:
        return 'code'
    else:
        return 'file'  # Default category for unknown files

# ==================== ROUTES ====================

@app.route('/')
def login_page():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect(url_for('admin_panel'))
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if user and check_password_hash(user.password, password):
        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        return jsonify({
            'success': True,
            'role': user.role,
            'username': user.username
        })
    
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', username=session['username'], role=session['role'])

@app.route('/admin')
@admin_required
def admin_panel():
    return render_template('admin.html', username=session['username'])

@app.route('/api/users', methods=['GET'])
@admin_required
def get_users():
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'role': u.role,
        'created_at': u.created_at.strftime('%Y-%m-%d') if u.created_at else ''
    } for u in users])

@app.route('/api/users', methods=['POST'])
@admin_required
def create_user():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    # Check user limit (max 3 total - 1 admin + 2 users)
    if User.query.count() >= 3:
        return jsonify({'error': 'Maximum 3 users allowed in the system'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
    
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    
    new_user = User(
        username=username,
        password=generate_password_hash(password),
        role='user'
    )
    db.session.add(new_user)
    db.session.commit()
    
    return jsonify({
        'message': 'User created successfully',
        'user': {
            'id': new_user.id,
            'username': new_user.username,
            'role': new_user.role
        }
    })

@app.route('/api/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if user.role == 'admin':
        return jsonify({'error': 'Cannot delete admin user'}), 400
    
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'User deleted successfully'})

@app.route('/api/upload', methods=['POST'])
@login_required
def upload():
    user_id = session['user_id']
    
    # Check if it's a text post
    if request.form.get('type') == 'text':
        text_content = request.form.get('text')
        if not text_content:
            return jsonify({'error': 'Text content required'}), 400
        
        post = Post(
            user_id=user_id,
            file_type='text',
            text_content=text_content
        )
        db.session.add(post)
        db.session.commit()
        return jsonify({'message': 'Text posted successfully'})
    
    # Handle file upload - ACCEPT ANY FILE TYPE!
    else:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # NO FILE TYPE VALIDATION - Accept any file!
        # Create unique filename with timestamp to avoid conflicts
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        original_filename = secure_filename(file.filename)
        filename = f"{timestamp}_{original_filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Save the file
        file.save(filepath)
        
        # Detect file type for display purposes
        file_type = get_file_type_from_filename(original_filename)
        
        post = Post(
            user_id=user_id,
            file_url=f'/uploads/{filename}',
            file_type=file_type
        )
        db.session.add(post)
        db.session.commit()
        
        return jsonify({'message': f'File uploaded successfully! ({file_type})'})

@app.route('/api/posts')
@login_required
def get_posts():
    try:
        posts = Post.query.order_by(Post.id.desc()).all()
        return jsonify([p.to_dict() for p in posts])
    except Exception as e:
        print(f"Error fetching posts: {e}")
        return jsonify([]), 200  # Return empty array on error

@app.route('/api/posts/<int:post_id>', methods=['DELETE'])
@login_required
def delete_post(post_id):
    post = Post.query.get(post_id)
    if not post:
        return jsonify({'error': 'Post not found'}), 404
    
    # Admin can delete any, users can only delete their own
    if session['role'] != 'admin' and post.user_id != session['user_id']:
        return jsonify({'error': 'Permission denied'}), 403
    
    # Delete physical file if exists
    if post.file_url:
        file_path = post.file_url.lstrip('/')
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as e:
                print(f"Error deleting file: {e}")
    
    db.session.delete(post)
    db.session.commit()
    return jsonify({'message': 'Post deleted successfully'})

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename))

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 Private Gallery Server Starting...")
    print("="*50)
    print("📍 Server URL: http://localhost:5000")
    print("🔑 Admin Login: admin / Admin@123")
    print("📁 Upload folder: uploads/")
    print("🎉 ALL FILE TYPES ARE NOW ALLOWED!")
    print("   - Images, Videos, Audio, Documents")
    print("   - Archives, Code files, Executables")
    print("   - And any other file type!")
    print("="*50 + "\n")
    app.run(debug=True, host='0.0.0.0', port=5000)