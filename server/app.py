from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from db import db, cursor

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "server/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Home
@app.route("/")
def home():
    return render_template("index.html")

# Register user (Admin use)
@app.route("/register", methods=["POST"])
def register():
    data = request.json
    username = data["username"]
    password = data["password"]
    role = data["role"]

    cursor.execute("INSERT INTO users (username, password, role) VALUES (%s, %s, %s)",
                   (username, password, role))
    db.commit()

    return jsonify({"message": "User created"})

# Login
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data["username"]
    password = data["password"]

    cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s",
                   (username, password))
    user = cursor.fetchone()

    if user:
        return jsonify({"message": "Login success", "user": username})
    else:
        return jsonify({"message": "Invalid credentials"}), 401

# Upload file
@app.route("/upload", methods=["POST"])
def upload():
    file = request.files["file"]
    username = request.form["username"]

    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    cursor.execute("INSERT INTO files (filename, filetype, uploaded_by) VALUES (%s, %s, %s)",
                   (filename, file.content_type, username))
    db.commit()

    return jsonify({"message": "Uploaded"})

# Get all files
@app.route("/files")
def get_files():
    cursor.execute("SELECT * FROM files")
    files = cursor.fetchall()

    result = []
    for f in files:
        result.append({
            "id": f[0],
            "filename": f[1],
            "filetype": f[2],
            "uploaded_by": f[3]
        })

    return jsonify(result)

# Serve uploaded files
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

app.run(port=5000, debug=True)