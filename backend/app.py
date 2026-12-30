import os
import boto3
import psycopg2
import psycopg2.extras
from datetime import date
from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "medora-hospital-secret-key-change-me"

DB_HOST = os.environ["DB_HOST"]
FROM_EMAIL = "shubhamjagdish04@gmail.com"
SLOTS = ["10:00", "10:30", "11:00", "11:30", "12:00", "14:00", "14:30", "15:00", "15:30", "16:00"]

DOCTORS = [
    ("Dr. Aarav Mehta", "Cardiologist", 800, 4.9, "12 years experience in heart care and preventive cardiology."),
    ("Dr. Sara Khan", "Dermatologist", 600, 4.8, "Specialist in skin, hair and laser treatments."),
    ("Dr. Rohan Patil", "Orthopedic Surgeon", 700, 4.9, "Expert in joint replacement and sports injuries."),
    ("Dr. Meera Nair", "Pediatrician", 500, 5.0, "Gentle child care, vaccination and newborn support."),
    ("Dr. Vikram Shah", "Neurologist", 900, 4.8, "Brain, spine and migraine specialist."),
    ("Dr. Ananya Rao", "Gynecologist", 650, 4.9, "Women health, pregnancy and fertility care."),
]

def get_db():
    secret = boto3.client("secretsmanager", region_name="us-east-1").get_secret_value(
        SecretId="cloud-store-db-password")["SecretString"]
    return psycopg2.connect(host=DB_HOST, dbname="cloudstore", user="storeadmin",
                            password=secret, cursor_factory=psycopg2.extras.RealDictCursor)

def init_db():
    conn = get_db(); cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        id SERIAL PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS doctors(
        id SERIAL PRIMARY KEY, name TEXT, speciality TEXT, fee INT, rating FLOAT, about TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS appointments(
        id SERIAL PRIMARY KEY, user_id INT, doctor_id INT, appt_date DATE,
        appt_time TEXT, status TEXT DEFAULT 'Confirmed',
        UNIQUE(doctor_id, appt_date, appt_time))""")
    cur.execute("SELECT COUNT(*) AS c FROM doctors")
    if cur.fetchone()["c"] == 0:
        cur.executemany("INSERT INTO doctors(name,speciality,fee,rating,about) VALUES(%s,%s,%s,%s,%s)", DOCTORS)
    conn.commit(); cur.close(); conn.close()

init_db()

@app.post("/api/register")
def register():
    d = request.json
    conn = get_db(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users(name,email,password) VALUES(%s,%s,%s) RETURNING id,name,email",
                    (d["name"], d["email"], generate_password_hash(d["password"])))
        user = cur.fetchone(); conn.commit()
    except psycopg2.errors.UniqueViolation:
        return jsonify(error="Email already registered. Please login."), 400
    session["user"] = dict(user)
    return jsonify(user)

@app.post("/api/login")
def login():
    d = request.json
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email=%s", (d["email"],))
    user = cur.fetchone(); conn.close()
    if not user or not check_password_hash(user["password"], d["password"]):
        return jsonify(error="Invalid email or password."), 401
    session["user"] = {"id": user["id"], "name": user["name"], "email": user["email"]}
    return jsonify(session["user"])

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

@app.get("/api/me")
def me():
    return jsonify(session.get("user"))

@app.get("/api/doctors")
def doctors():
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT * FROM doctors ORDER BY id")
    rows = cur.fetchall(); conn.close()
    return jsonify(rows)

@app.get("/api/slots")
def slots():
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT appt_time FROM appointments WHERE doctor_id=%s AND appt_date=%s",
                (request.args["doctor_id"], request.args["date"]))
    booked = {r["appt_time"] for r in cur.fetchall()}; conn.close()
    return jsonify([{"time": s, "available": s not in booked} for s in SLOTS])

@app.post("/api/book")
def book():
    if "user" not in session:
        return jsonify(error="Please login first."), 401
    d = request.json; user = session["user"]
    conn = get_db(); cur = conn.cursor()
    try:
        cur.execute("""INSERT INTO appointments(user_id,doctor_id,appt_date,appt_time)
                       VALUES(%s,%s,%s,%s) RETURNING id""",
                    (user["id"], d["doctor_id"], d["date"], d["time"]))
        appt_id = cur.fetchone()["id"]; conn.commit()
    except psycopg2.errors.UniqueViolation:
        return jsonify(error="This slot was just booked. Please choose another."), 409
    cur.execute("SELECT name FROM doctors WHERE id=%s", (d["doctor_id"],))
    doctor = cur.fetchone()["name"]; conn.close()

    email_sent = True
    try:
        boto3.client("ses", region_name="us-east-1").send_email(
            Source=FROM_EMAIL,
            Destination={"ToAddresses": [user["email"]]},
            Message={
                "Subject": {"Data": "Medora Hospital - Appointment Confirmed"},
                "Body": {"Text": {"Data":
                    f"Hello {user['name']},\n\nYour appointment is confirmed.\n\n"
                    f"Doctor: {doctor}\nDate: {d['date']}\nTime: {d['time']}\n"
                    f"Appointment ID: {appt_id}\n\nPlease arrive 15 minutes early.\n\nMedora Hospital"}}})
    except Exception as e:
        print("Email failed:", e); email_sent = False
    return jsonify(id=appt_id, doctor=doctor, email_sent=email_sent)

@app.get("/api/my-appointments")
def my_appointments():
    if "user" not in session:
        return jsonify(error="Please login first."), 401
    conn = get_db(); cur = conn.cursor()
    cur.execute("""SELECT a.id, d.name AS doctor, d.speciality, a.appt_date::text AS date,
                   a.appt_time AS time, a.status
                   FROM appointments a JOIN doctors d ON d.id=a.doctor_id
                   WHERE a.user_id=%s ORDER BY a.appt_date, a.appt_time""", (session["user"]["id"],))
    rows = cur.fetchall(); conn.close()
    return jsonify(rows)

@app.get("/api/admin/today")
def admin_today():
    conn = get_db(); cur = conn.cursor()
    cur.execute("""SELECT a.id, u.name AS patient, d.name AS doctor,
                   a.appt_date::text AS date, a.appt_time AS time, a.status
                   FROM appointments a JOIN users u ON u.id=a.user_id
                   JOIN doctors d ON d.id=a.doctor_id
                   WHERE a.appt_date >= CURRENT_DATE ORDER BY a.appt_date, a.appt_time""")
    rows = cur.fetchall(); conn.close()
    return jsonify(rows)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)