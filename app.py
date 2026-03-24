from flask import Flask, render_template, request, redirect, session, jsonify
import psycopg2, psycopg2.extras
import os
from dotenv import load_dotenv
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

# Load environment variables
load_dotenv()

# ---------------- APP ----------------
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "default_secret_key")

# ---------------- DATABASE ----------------
conn = psycopg2.connect(
    host=os.getenv("DB_HOST", "localhost"),
    database=os.getenv("DB_NAME", "chatbot_db"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "")
)
cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

# ---------------- MODEL ----------------
MODEL_NAME = "microsoft/phi-2"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    dtype=torch.float32
)
model.eval()

# ---------------- AI FUNCTION ----------------
def get_ai_reply(user_message):
    prompt = f"""
You are an AI assistant.
Give ONLY ONE short direct answer.

Question:
{user_message}

Answer:
"""
    inputs = tokenizer(prompt, return_tensors="pt")
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=120,
            temperature=0.2,
            top_p=0.9,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id
        )
    text = tokenizer.decode(outputs[0], skip_special_tokens=True)
    return text.split("Answer:")[-1].strip().split("\n")[0]

# ---------------- REGISTER ----------------
@app.route("/", methods=["GET", "POST"])
def register():

    # ---------------- POST (Register user) ----------------
    if request.method == "POST":
        try:
            data = request.get_json(silent=True) or request.form

            role = data.get("role")
            user_id = data.get("user_id")
            email = data.get("email")

            if role not in ["admin", "user"]:
                return jsonify({
                    "status": "error",
                    "message": "Invalid role"
                }), 400

            cursor.execute(
                "SELECT 1 FROM users WHERE email=%s OR user_id=%s",
                (email, user_id)
            )
            if cursor.fetchone():
                return jsonify({
                    "status": "error",
                    "message": "Email or User ID already registered"
                }), 409

            cursor.execute("""
                INSERT INTO users (user_id, name, email, password, role)
                VALUES (%s,%s,%s,%s,%s)
            """, (
                user_id,
                data.get("name"),
                email,
                data.get("password"),
                role
            ))

            conn.commit()

            return jsonify({
                "status": "success",
                "message": "User registered successfully"
            })

        except Exception as e:
            conn.rollback()
            return jsonify({
                "status": "error",
                "message": str(e)
            }), 500

    # ---------------- GET (Postman vs Browser) ----------------
    user_agent = request.headers.get("User-Agent", "").lower()

    if "postman" in user_agent or "curl" in user_agent:
        cursor.execute("""
            SELECT id, user_id, name, email, role, created_at
            FROM users
            ORDER BY id ASC
        """)
        users = cursor.fetchall()

        return jsonify({
            "total_users": len(users),
            "users": [dict(u) for u in users]
        })

    return render_template("register.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():

    # ---------------- POST (Login user) ----------------
    if request.method == "POST":
        try:
            user_id = request.form.get("user_id")
            password = request.form.get("password")

            if not user_id or not password:
                return jsonify({
                    "status": "error",
                    "message": "User ID and Password required"
                }), 400

            cursor.execute(
                """
                SELECT id, user_id, name
                FROM users
                WHERE user_id=%s AND password=%s
                """,
                (user_id, password)
            )
            user = cursor.fetchone()

            if not user:
                return jsonify({
                    "status": "error",
                    "message": "Invalid User ID or Password"
                }), 401

            session["user_id"] = user["user_id"]
            session["name"] = user["name"]

            cursor.execute(
                """
                INSERT INTO chat_sessions (user_id, title)
                VALUES (%s, NULL)
                RETURNING id
                """,
                (user["id"],)
            )
            chat_id = cursor.fetchone()["id"]
            conn.commit()

            session["chat_session_id"] = chat_id

            return jsonify({
                "status": "success",
                "message": "Login successful"
            })

        except Exception:
            conn.rollback()
            return jsonify({
                "status": "error",
                "message": "Server error"
            }), 500

    # ---------------- GET (Postman vs Browser) ----------------
    user_agent = request.headers.get("User-Agent", "").lower()

    # ✅ POSTMAN / CURL
    if "postman" in user_agent or "curl" in user_agent:
        return jsonify({
            "endpoint": "/login",
            "method": "POST",
            "required_fields": {
                "user_id": "string",
                "password": "string"
            }
        })

    # ✅ BROWSER
    return render_template("login.html")



# ---------------- CHAT PAGE ----------------
@app.route("/chat")
def chat_page():
    if "user_id" not in session:
        return redirect("/login")
    return render_template("chat.html", name=session["name"])

# ---------------- SEND MESSAGE ----------------
@app.route("/send", methods=["POST"])
def send():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        data = request.get_json()
        message = data.get("message")

        answer = get_ai_reply(message)
        chat_id = session.get("chat_session_id")

        # First message → set title
        cursor.execute(
            "SELECT title FROM chat_sessions WHERE id=%s",
            (chat_id,)
        )
        row = cursor.fetchone()
        if row and row["title"] is None:
            cursor.execute(
                "UPDATE chat_sessions SET title=%s WHERE id=%s",
                (message[:50], chat_id)
            )

        cursor.execute(
            "INSERT INTO chat_messages (session_id, sender, message) VALUES (%s,'user',%s)",
            (chat_id, message)
        )
        cursor.execute(
            "INSERT INTO chat_messages (session_id, sender, message) VALUES (%s,'ai',%s)",
            (chat_id, answer)
        )

        conn.commit()
        return jsonify({"reply": answer})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500


# ---------------- HISTORY ----------------
@app.route("/history")
def history():
    if "user_id" not in session:
        return jsonify([])

    cursor.execute(
        """
        SELECT cm.sender, cm.message
        FROM chat_messages cm
        JOIN chat_sessions cs ON cm.session_id = cs.id
        WHERE cs.user_id = (SELECT id FROM users WHERE user_id=%s)
        ORDER BY cm.id
        """,
        (session["user_id"],)
    )
    return jsonify([dict(r) for r in cursor.fetchall()])

# ---------------- HISTORY LIST ----------------
@app.route("/history_list")
def history_list():
    if "user_id" not in session:
        return jsonify([])

    cursor.execute(
        """
        SELECT id, title, created_at
        FROM chat_sessions
        WHERE user_id = (SELECT id FROM users WHERE user_id=%s)
        ORDER BY created_at DESC
        """,
        (session["user_id"],)
    )
    return jsonify([dict(r) for r in cursor.fetchall()])

# ---------------- HISTORY DETAILS ----------------
@app.route("/history/<int:chat_id>")
def history_detail(chat_id):
    cursor.execute(
        """
        SELECT sender, message
        FROM chat_messages
        WHERE session_id=%s
        ORDER BY id
        """,
        (chat_id,)
    )
    return jsonify([dict(r) for r in cursor.fetchall()])

# ---------------full_history-------------------

@app.route("/full_history/<user_id>")
def full_history(user_id):
    # 1. Get internal user PK
    cursor.execute("SELECT id FROM users WHERE user_id=%s", (user_id,))
    user = cursor.fetchone()
    if not user:
        return jsonify({"error": "User not found"}), 404

    user_pk = user["id"]

    # 2. Get all messages grouped by session
    cursor.execute("""
        SELECT cs.id AS session_id, cs.title, cm.sender, cm.message, cm.created_at
        FROM chat_sessions cs
        JOIN chat_messages cm ON cm.session_id = cs.id
        WHERE cs.user_id = %s
        ORDER BY cs.created_at ASC, cm.id ASC
    """, (user_pk,))

    messages = cursor.fetchall()
    return jsonify([dict(r) for r in messages])

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
