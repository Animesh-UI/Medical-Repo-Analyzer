from flask import Flask, render_template, request, jsonify, session
from analyzer import analyze_report, groq_chat
import os
from werkzeug.utils import secure_filename
import uuid
import logging

app = Flask(__name__)

# ---------------- CONFIG ---------------- #
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"txt", "pdf"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Optional (for chat memory)
app.secret_key = "dev-secret-key"

# Logging
logging.basicConfig(level=logging.INFO)

# Create upload folder
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ---------------- FILE VALIDATION ---------------- #
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------------- HOME ROUTE ---------------- #
@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    error = None

    if request.method == "POST":
        file = request.files.get("file")

        if not file or file.filename.strip() == "":
            error = "No file selected"

        elif not allowed_file(file.filename):
            error = "Only PDF and TXT files are allowed"

        else:
            filepath = None
            try:
                # File size check
                file.seek(0, os.SEEK_END)
                size = file.tell()
                file.seek(0)

                if size > MAX_FILE_SIZE:
                    error = "File too large (Max 5MB)"
                else:
                    filename = secure_filename(file.filename)
                    unique_name = f"{uuid.uuid4()}_{filename}"
                    filepath = os.path.join(UPLOAD_FOLDER, unique_name)

                    file.save(filepath)
                    logging.info(f"File uploaded: {filename}")

                    # Analyze report
                    result = analyze_report(filepath)

                    # Store report text for chat memory
                    session["report"] = result.get("raw_text", "")

            except Exception as e:
                logging.error(f"Error processing file: {str(e)}")
                error = "Error processing file"

            finally:
                if filepath and os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                    except Exception as cleanup_error:
                        logging.warning(f"Cleanup failed: {cleanup_error}")

    return render_template("index.html", result=result, error=error)


# ---------------- AI CHAT ROUTE ---------------- #
@app.route("/chat", methods=["POST"])
def chat():
    try:
        # Accept JSON OR form data
        data = request.get_json(silent=True)

        if data:
            query = data.get("query", "").strip()
            report = data.get("report", "").strip()
        else:
            query = request.form.get("query", "").strip()
            report = request.form.get("report", "").strip()

        # Fallback to session (🔥 feature)
        if not report:
            report = session.get("report", "")

        if not query:
            return jsonify({"response": "Please enter a question."})

        if not report:
            return jsonify({"response": "No report available. Please upload first."})

        # Limit size for performance
        report = report[:2000]

        response = groq_chat(report, query)

        return jsonify({"response": response})

    except Exception as e:
        logging.error(f"Chat error: {str(e)}")
        return jsonify({"response": "AI service error"})


# ---------------- API ROUTE ---------------- #
@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    file = request.files.get("file")

    if not file or file.filename.strip() == "":
        return jsonify({"error": "No file uploaded"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type"}), 400

    filepath = None

    try:
        filename = secure_filename(file.filename)
        unique_name = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(UPLOAD_FOLDER, unique_name)

        file.save(filepath)
        logging.info(f"API file uploaded: {filename}")

        result = analyze_report(filepath)

        return jsonify(result)

    except Exception as e:
        logging.error(f"API error: {str(e)}")
        return jsonify({"error": "Processing failed"}), 500

    finally:
        if filepath and os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception as cleanup_error:
                logging.warning(f"Cleanup failed: {cleanup_error}")


# ---------------- HEALTH CHECK ---------------- #
@app.route("/health")
def health():
    return jsonify({
        "status": "OK",
        "service": "Medical Analyzer",
        "version": "1.0"
    })


# ---------------- RUN APP ---------------- #
if __name__ == "__main__":
    app.run(debug=True)
