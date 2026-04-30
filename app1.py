import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import hashlib
import os
import smtplib
from email.mime.text import MIMEText

# ---------------- CONFIG ---------------- #
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- DATABASE ---------------- #
conn = sqlite3.connect("tickets.db", check_same_thread=False)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    title TEXT,
    description TEXT,
    priority TEXT,
    file_path TEXT,
    status TEXT DEFAULT 'Open',
    created_at TEXT,
    resolved_at TEXT
)
""")

conn.commit()

# ---------------- SESSION ---------------- #
if "user" not in st.session_state:
    st.session_state.user = None

# ---------------- HELPERS ---------------- #
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def login(username, password):
    cur.execute("SELECT * FROM users WHERE username=? AND password=?", 
                (username, hash_password(password)))
    return cur.fetchone()

def register(username, password, role):
    try:
        cur.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                    (username, hash_password(password), role))
        conn.commit()
        return True
    except:
        return False

def send_email(subject, body):
    try:
        sender = "your_email@gmail.com"
        password = "your_app_password"
        receiver = "receiver_email@gmail.com"

        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = receiver

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, receiver, msg.as_string())
        server.quit()
    except:
        pass  # avoid crash if email not set

# ---------------- USER PANEL ---------------- #
def user_panel(user):
    st.subheader(f"👤 Welcome {user[1]}")

    st.markdown("### 📝 Raise Complaint")

    title = st.text_input("Title")
    desc = st.text_area("Description")
    priority = st.selectbox("Priority", ["Low", "Medium", "High"])
    uploaded_file = st.file_uploader("Upload Screenshot (optional)")

    file_path = None
    if uploaded_file is not None:
        file_path = os.path.join(UPLOAD_FOLDER, uploaded_file.name)
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

    if st.button("Submit Ticket"):
        if title.strip() == "" or desc.strip() == "":
            st.warning("⚠️ Title and Description cannot be empty!")
        else:
            cur.execute("""
                INSERT INTO tickets (user_id, title, description, priority, file_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user[0], title.strip(), desc.strip(), priority, file_path, datetime.now()))
            conn.commit()

            send_email(
                "New Complaint Submitted",
                f"Title: {title}\nPriority: {priority}\nDescription: {desc}"
            )

            st.success("✅ Ticket Submitted Successfully!")
            st.rerun()

    st.markdown("### 📋 Your Tickets")

    df = pd.read_sql("""
        SELECT ticket_id, title, description, priority, status, created_at, file_path 
        FROM tickets WHERE user_id=?
    """, conn, params=(user[0],))

    if df.empty:
        st.info("No tickets found.")
    else:
        st.dataframe(df)

# ---------------- ADMIN PANEL ---------------- #
def admin_panel():
    st.subheader("🧑‍💼 Admin Dashboard")

    df = pd.read_sql("SELECT * FROM tickets", conn)

    if df.empty:
        st.info("No tickets available.")
    else:
        st.dataframe(df)

    st.markdown("### 🔧 Resolve Ticket")

    ticket_id = st.number_input("Enter Ticket ID", min_value=1, step=1)

    if st.button("Mark as Resolved"):
        cur.execute("""
            UPDATE tickets 
            SET status='Closed', resolved_at=? 
            WHERE ticket_id=?
        """, (datetime.now(), ticket_id))
        conn.commit()
        st.success("✅ Ticket marked as resolved!")
        st.rerun()

    st.markdown("### 📊 Analytics")
    if not df.empty:
        st.bar_chart(df['status'].value_counts())

# ---------------- MAIN APP ---------------- #
st.title("🎫 Complaint Management System")

if st.session_state.user:
    user = st.session_state.user

    st.sidebar.success(f"Logged in as {user[1]}")

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()

    if user[3] == "admin":
        admin_panel()
    else:
        user_panel(user)

else:
    menu = st.sidebar.selectbox("Menu", ["Login", "Register"])

    if menu == "Register":
        st.subheader("📝 Register")

        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        role = st.selectbox("Role", ["user", "admin"])

        if st.button("Register"):
            if username.strip() == "" or password.strip() == "":
                st.warning("⚠️ Username and Password required!")
            else:
                success = register(username.strip(), password.strip(), role)
                if success:
                    st.success("✅ Registered Successfully!")
                else:
                    st.error("❌ Username already exists!")

    elif menu == "Login":
        st.subheader("🔐 Login")

        username = st.text_input("Username")
        password = st.text_input("Password", type="password")

        if st.button("Login"):
            user = login(username.strip(), password.strip())

            if user:
                st.session_state.user = user
                st.success("✅ Login Successful!")
                st.rerun()
            else:
                st.error("❌ Invalid Username or Password")