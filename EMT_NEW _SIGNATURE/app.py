from flask import Flask, render_template, request, redirect, url_for, session
import base64
import time
import json
import os
from Crypto.Signature import pkcs1_15
from Crypto.PublicKey import RSA
from Crypto.Hash import SHA256
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from werkzeug.utils import secure_filename

app = Flask(__name__)

# Use environment variable for secret key (fallback for local development)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "supersecretkey-change-in-production")

app.config['UPLOAD_FOLDER'] = "uploaded_keys"
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# AES-256 key from environment variable (MUST be exactly 32 bytes)
# For production, set ENCRYPTION_KEY environment variable
# For local development, uses default (CHANGE THIS IN PRODUCTION!)
ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY", "1234567890ABCDEF1234567890ABCDEF").encode('utf-8')[:32].ljust(32, b'0')

# ---------------------------------------------------------
# 🔐 Encrypt PEM content
# ---------------------------------------------------------
def encrypt_pem(pem_text: bytes) -> bytes:
    cipher = AES.new(ENCRYPTION_KEY, AES.MODE_CBC)
    iv = cipher.iv
    encrypted = cipher.encrypt(pad(pem_text, AES.block_size))
    return iv + encrypted  # store iv + encrypted data

# ---------------------------------------------------------
# 🔓 Decrypt PEM content
# ---------------------------------------------------------
def decrypt_pem(encrypted_blob: bytes) -> bytes:
    iv = encrypted_blob[:16]
    encrypted_data = encrypted_blob[16:]
    cipher = AES.new(ENCRYPTION_KEY, AES.MODE_CBC, iv)
    return unpad(cipher.decrypt(encrypted_data), AES.block_size)

# ---------------------------------------------------------
# 🗝 Load and decrypt private key from disk
# ---------------------------------------------------------
def get_private_key():
    pem_filename = session.get("pem_file")
    if not pem_filename:
        raise ValueError("No private key uploaded yet.")
    key_path = os.path.join(app.config['UPLOAD_FOLDER'], pem_filename)
    with open(key_path, "rb") as f:
        encrypted_blob = f.read()
    pem_data = decrypt_pem(encrypted_blob)
    return RSA.import_key(pem_data)

# ---------------------------------------------------------
# Allowed file types
# ---------------------------------------------------------
ALLOWED_EXT = {"pem"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

# ---------------------------------------------------------
# STEP 1: Upload Key
# ---------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def upload_key():
    if request.method == "POST":
        uploaded_file = request.files.get("private_key")

        if not uploaded_file or uploaded_file.filename == "":
            return render_template("upload_key.html", error="Please select a valid .pem file.")

        filename = secure_filename(uploaded_file.filename)

        # EXTENSION VALIDATION
        if not allowed_file(filename):
            return render_template("upload_key.html",
                                   error="Only .pem files are allowed.")

        # MIME VALIDATION
        if uploaded_file.mimetype not in ["application/x-pem-file", "application/octet-stream", "text/plain"]:
            return render_template("upload_key.html",
                                   error="Invalid file type. Must be a .pem private key.")

        # Read content first (DO NOT SAVE YET)
        pem_bytes = uploaded_file.read()

        # Validate actual RSA key
        try:
            RSA.import_key(pem_bytes)
        except Exception:
            return render_template("upload_key.html",
                                   error="Invalid RSA private key. Please upload a valid .pem file.")

        # Encrypt key
        encrypted_blob = encrypt_pem(pem_bytes)

        # Save encrypted key
        saved_name = f"key_{int(time.time())}.bin"
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], saved_name)

        with open(save_path, "wb") as f:
            f.write(encrypted_blob)

        session["pem_file"] = saved_name

        return redirect(url_for("choose_mode"))

    return render_template("upload_key.html")

# ---------------------------------------------------------
# STEP 2: Choose Mode
# ---------------------------------------------------------
@app.route("/mode")
def choose_mode():
    if "pem_file" not in session:
        return redirect(url_for("upload_key"))
    return render_template("choose_mode.html")

# ---------------------------------------------------------
# Delete key after signing (optional)
# ---------------------------------------------------------
def delete_uploaded_key():
    pem_filename = session.get("pem_file")
    if pem_filename:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], pem_filename))
        except:
            pass
    session.clear()

# ---------------------------------------------------------
# STEP 3A: Sign without payload (same page multiple signatures)
# ---------------------------------------------------------
@app.route("/sign-without", methods=["GET", "POST"])
def sign_without():
    if "pem_file" not in session:
        return redirect(url_for("upload_key"))

    timestamp = None
    signing_string = None
    signature = None
    error = None

    if request.method == "POST":
        try:
            private_key = get_private_key()
            timestamp = str(int(time.time()))
            signing_string = timestamp.encode("utf-8")
            hash_obj = SHA256.new(signing_string)
            sig_bytes = pkcs1_15.new(private_key).sign(hash_obj)
            signature = base64.b64encode(sig_bytes).decode("utf-8")
        except Exception as e:
            error = str(e)

    return render_template(
        "sign_without.html",
        timestamp=timestamp,
        signing_string=signing_string.decode("utf-8") if signing_string else None,
        signature=signature,
        error=error,
        generated=True
    )

# ---------------------------------------------------------
# STEP 3B: Sign with payload (same page, multiple signatures)
# ---------------------------------------------------------
@app.route("/sign-with", methods=["GET", "POST"])
def sign_with():
    if "pem_file" not in session:
        return redirect(url_for("upload_key"))

    # Initialize variables for template
    timestamp = None
    signing_string = None
    signature = None
    payload_str = None
    error = None

    if request.method == "POST":
        payload_str = request.form.get("payload", "").strip()
        timestamp_input = request.form.get("timestamp", "").strip()

        # Generate new timestamp if not provided
        timestamp = timestamp_input if timestamp_input else str(int(time.time()))

        # Validate JSON
        try:
            payload = json.loads(payload_str)
        except Exception:
            error = "Invalid JSON payload"
            return render_template(
                "sign_with.html",
                error=error,
                payload=payload_str,
                timestamp=timestamp
            )

        # Load private key
        try:
            private_key = get_private_key()
        except Exception as e:
            error = str(e)
            return render_template(
                "sign_with.html",
                error=error,
                payload=payload_str,
                timestamp=""
            )

        # Sign payload + timestamp
        canonical = json.dumps(payload, separators=(",", ":"))
        combined = (canonical + timestamp).encode("utf-8")
        hash_obj = SHA256.new(combined)
        sig_bytes = pkcs1_15.new(private_key).sign(hash_obj)
        signature = base64.b64encode(sig_bytes).decode("utf-8")
        signing_string = canonical + timestamp

    # Always return empty timestamp field to allow new timestamp generation
    return render_template(
        "sign_with.html",
        timestamp_input="",           # Keep input field empty for new entry
        timestamp_output=timestamp,   # Display generated timestamp in output
        signing_string=signing_string,
        signature=signature,
        payload=payload_str,
        error=error,
        generated=True
    )

# ---------------------------------------------------------
# Health Check Endpoint (for Render.com)
# ---------------------------------------------------------
@app.route("/health")
def health_check():
    return {"status": "healthy", "service": "digital-signature-app"}, 200

# ---------------------------------------------------------
# RUN SERVER
# ---------------------------------------------------------
if __name__ == "__main__":
    # Get port from environment variable (Render.com sets this)
    port = int(os.environ.get("PORT", 5000))
    # Disable debug mode in production
    debug_mode = os.environ.get("FLASK_ENV") != "production"
    
    print(f"🚀 Flask server running on port {port}")
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
