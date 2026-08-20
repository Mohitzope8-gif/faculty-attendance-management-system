from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
import sqlite3, io, csv
from pathlib import Path
from datetime import date
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "attendance.db"
UPLOAD_DIR = BASE_DIR / "static" / "uploads" / "students"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS faculty(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      faculty_id TEXT UNIQUE NOT NULL,
      name TEXT NOT NULL,
      email TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL,
      department TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS subjects(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      code TEXT NOT NULL,
      faculty_id INTEGER NOT NULL REFERENCES faculty(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS branches(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      code TEXT NOT NULL,
      subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS students(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      roll_no INTEGER NOT NULL,
      prn TEXT NOT NULL,
      name TEXT NOT NULL,
      branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
      photo TEXT,
      email TEXT,
      UNIQUE(roll_no, branch_id),
      UNIQUE(prn)
    );
    CREATE TABLE IF NOT EXISTS attendance(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
      subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
      branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
      faculty_id INTEGER NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
      attendance_date TEXT NOT NULL,
      lecture_no INTEGER NOT NULL,
      status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
      UNIQUE(student_id, subject_id, branch_id, attendance_date, lecture_no)
    );
    """)
    # Seed only if database is empty
    if c.execute("SELECT COUNT(*) AS n FROM faculty").fetchone()["n"] == 0:
        c.execute(
            "INSERT INTO faculty(faculty_id,name,email,password_hash,department) VALUES(?,?,?,?,?)",
            ("F101","Prof. Rajesh Kumar","faculty@uniedu.com",
             generate_password_hash("password"),"Computer Science")
        )
        fid = c.execute("SELECT id FROM faculty WHERE faculty_id='F101'").fetchone()["id"]
        for name, code in [("Mathematics","MATH101"),("Data Structures","CS201"),
                           ("DBMS","CS202"),("Operating Systems","CS301"),
                           ("Artificial Intelligence","AI401")]:
            c.execute("INSERT INTO subjects(name,code,faculty_id) VALUES(?,?,?)",(name,code,fid))
        ds = c.execute("SELECT id FROM subjects WHERE code='CS201'").fetchone()["id"]
        for name, code in [("AI & DS","AI-B1"),("Computer Engineering","CS-B1"),
                           ("IT","IT-B1"),("Mechanical","MECH-A")]:
            c.execute("INSERT INTO branches(name,code,subject_id) VALUES(?,?,?)",(name,code,ds))
        bid = c.execute("SELECT id FROM branches WHERE code='AI-B1'").fetchone()["id"]
        demo = ["Aarav Shah","Ananya Patil","Rohan More","Ishita Joshi","Vedant Kulkarni",
                "Sneha Deshmukh","Aditya Jain","Neha Pawar","Kunal Patil","Meera Shah"]
        for i, name in enumerate(demo,1001):
            c.execute("""INSERT INTO students(roll_no,prn,name,branch_id,photo,email)
                         VALUES(?,?,?,?,?,?)""",
                      (i,f"PRN{i}",name,bid,None,f"student{i}@uniedu.com"))
    c.commit()
    c.close()

def auth():
    return "faculty_id" in session

@app.route("/")
def home():
    return redirect(url_for("dashboard" if auth() else "login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        ident=request.form.get("identity","").strip()
        pw=request.form.get("password","")
        c=db()
        f=c.execute("SELECT * FROM faculty WHERE faculty_id=? OR email=?",(ident,ident)).fetchone()
        c.close()
        if f and check_password_hash(f["password_hash"],pw):
            session["faculty_id"]=f["id"]
            return redirect(url_for("dashboard"))
        flash("Invalid Faculty ID/email or password.","danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
def dashboard():
    if not auth(): return redirect(url_for("login"))
    c=db()
    faculty=c.execute("SELECT * FROM faculty WHERE id=?",(session["faculty_id"],)).fetchone()
    subjects=c.execute("SELECT * FROM subjects WHERE faculty_id=? ORDER BY name",(session["faculty_id"],)).fetchall()
    c.close()
    return render_template("dashboard.html",faculty=faculty,subjects=subjects)

@app.route("/subject/add",methods=["POST"])
def add_subject():
    if not auth(): return redirect(url_for("login"))
    name=request.form.get("name","").strip(); code=request.form.get("code","").strip().upper()
    if name and code:
        c=db(); c.execute("INSERT INTO subjects(name,code,faculty_id) VALUES(?,?,?)",(name,code,session["faculty_id"])); c.commit(); c.close()
        flash("Subject added.","success")
    return redirect(url_for("dashboard"))

@app.route("/subject/<int:sid>")
def branches(sid):
    if not auth(): return redirect(url_for("login"))
    c=db()
    subject=c.execute("SELECT * FROM subjects WHERE id=? AND faculty_id=?",(sid,session["faculty_id"])).fetchone()
    bs=c.execute("SELECT * FROM branches WHERE subject_id=? ORDER BY name",(sid,)).fetchall()
    c.close()
    if not subject: return "Subject not found",404
    return render_template("branches.html",subject=subject,branches=bs)

@app.route("/subject/<int:sid>/branch/add",methods=["POST"])
def add_branch(sid):
    if not auth(): return redirect(url_for("login"))
    name=request.form.get("name","").strip(); code=request.form.get("code","").strip().upper()
    if name and code:
        c=db(); c.execute("INSERT INTO branches(name,code,subject_id) VALUES(?,?,?)",(name,code,sid)); c.commit(); c.close()
        flash("Branch added.","success")
    return redirect(url_for("branches",sid=sid))

def get_branch(bid):
    c=db()
    b=c.execute("""SELECT b.*,s.name subject_name,s.id subject_id
                   FROM branches b JOIN subjects s ON s.id=b.subject_id
                   WHERE b.id=? AND s.faculty_id=?""",(bid,session["faculty_id"])).fetchone()
    return c,b

@app.route("/branch/<int:bid>/students")
def student_list(bid):
    if not auth(): return redirect(url_for("login"))
    c,b=get_branch(bid)
    students=c.execute("SELECT * FROM students WHERE branch_id=? ORDER BY roll_no",(bid,)).fetchall()
    c.close()
    if not b: return "Branch not found",404
    return render_template("students.html",branch=b,students=students)

@app.route("/branch/<int:bid>/student/add",methods=["GET","POST"])
def add_student(bid):
    if not auth(): return redirect(url_for("login"))
    c,b=get_branch(bid)
    if not b: c.close(); return "Branch not found",404
    if request.method=="POST":
        roll=request.form.get("roll_no","").strip()
        prn=request.form.get("prn","").strip()
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        photo=request.files.get("photo")
        if not roll.isdigit() or not prn or not name:
            flash("Roll number, PRN and name are required.","danger")
        else:
            filename=None
            if photo and photo.filename:
                filename=f"{prn}_{secure_filename(photo.filename)}"
                photo.save(UPLOAD_DIR/filename)
            try:
                c.execute("""INSERT INTO students(roll_no,prn,name,branch_id,photo,email)
                             VALUES(?,?,?,?,?,?)""",(int(roll),prn,name,bid,filename,email or None))
                c.commit(); c.close()
                flash("Student added successfully.","success")
                return redirect(url_for("student_list",bid=bid))
            except sqlite3.IntegrityError:
                flash("Roll number or PRN already exists.","danger")
    c.close()
    return render_template("add_student.html",branch=b)

@app.route("/attendance/<int:sid>/<int:bid>")
def attendance(sid,bid):
    if not auth(): return redirect(url_for("login"))
    selected=request.args.get("date",date.today().isoformat())
    lecture=int(request.args.get("lecture",1))
    idx=max(0,int(request.args.get("index",0)))
    c=db()
    subject=c.execute("SELECT * FROM subjects WHERE id=? AND faculty_id=?",(sid,session["faculty_id"])).fetchone()
    branch=c.execute("SELECT * FROM branches WHERE id=? AND subject_id=?",(bid,sid)).fetchone()
    students=c.execute("SELECT * FROM students WHERE branch_id=? ORDER BY roll_no",(bid,)).fetchall()
    marks=c.execute("""SELECT student_id,status FROM attendance
                       WHERE subject_id=? AND branch_id=? AND attendance_date=? AND lecture_no=?""",
                    (sid,bid,selected,lecture)).fetchall()
    existing={x["student_id"]:x["status"] for x in marks}
    c.close()
    if not subject or not branch: return "Attendance session not found",404
    if students: idx=min(idx,len(students)-1)
    return render_template("attendance.html",subject=subject,branch=branch,students=students,
                           current_index=idx,existing=existing,selected_date=selected,lecture_no=lecture)

@app.route("/attendance/mark",methods=["POST"])
def mark():
    if not auth(): return redirect(url_for("login"))
    student=int(request.form["student_id"]); sid=int(request.form["subject_id"]); bid=int(request.form["branch_id"])
    status=request.form["status"]; day=request.form["attendance_date"]; lecture=int(request.form["lecture_no"])
    idx=int(request.form.get("current_index",0))
    c=db()
    c.execute("""INSERT INTO attendance(student_id,subject_id,branch_id,faculty_id,attendance_date,lecture_no,status)
                 VALUES(?,?,?,?,?,?,?)
                 ON CONFLICT(student_id,subject_id,branch_id,attendance_date,lecture_no)
                 DO UPDATE SET status=excluded.status""",
              (student,sid,bid,session["faculty_id"],day,lecture,status))
    c.commit()
    total=c.execute("SELECT COUNT(*) n FROM students WHERE branch_id=?",(bid,)).fetchone()["n"]
    c.close()
    if idx+1>=total:
        return redirect(url_for("complete",sid=sid,bid=bid))
    return redirect(url_for("attendance",sid=sid,bid=bid,date=day,lecture=lecture,index=idx+1))

@app.route("/attendance/complete/<int:sid>/<int:bid>")
def complete(sid,bid):
    if not auth(): return redirect(url_for("login"))
    c=db()
    subject=c.execute("SELECT * FROM subjects WHERE id=?",(sid,)).fetchone()
    branch=c.execute("SELECT * FROM branches WHERE id=?",(bid,)).fetchone()
    c.close()
    return render_template("complete.html",subject=subject,branch=branch)

@app.route("/student/<int:student_id>")
def profile(student_id):
    if not auth(): return redirect(url_for("login"))
    c=db()
    s=c.execute("""SELECT st.*,b.name branch_name FROM students st
                   JOIN branches b ON b.id=st.branch_id WHERE st.id=?""",(student_id,)).fetchone()
    rec=c.execute("""SELECT a.*,sub.name subject_name FROM attendance a
                     JOIN subjects sub ON sub.id=a.subject_id WHERE a.student_id=?
                     ORDER BY a.attendance_date DESC,a.lecture_no DESC""",(student_id,)).fetchall()
    c.close()
    if not s: return "Student not found",404
    return render_template("profile.html",student=s,records=rec)

@app.route("/reports")
def reports():
    if not auth(): return redirect(url_for("login"))
    c=db()
    rows=c.execute("""SELECT s.id,s.roll_no,s.prn,s.name,b.name branch_name,
                      sub.name subject_name,COUNT(a.id) total,
                      SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) present
                      FROM students s JOIN branches b ON b.id=s.branch_id
                      LEFT JOIN attendance a ON a.student_id=s.id
                      LEFT JOIN subjects sub ON sub.id=a.subject_id
                      GROUP BY s.id,s.roll_no,s.prn,s.name,b.name,sub.name
                      ORDER BY b.name,s.roll_no""").fetchall()
    c.close()
    return render_template("reports.html",rows=rows)

@app.route("/reports/csv")
def csv_report():
    if not auth(): return redirect(url_for("login"))
    c=db()
    rows=c.execute("""SELECT s.roll_no,s.prn,s.name,b.name branch_name,sub.name subject_name,
                      COUNT(a.id) total,SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) present
                      FROM students s JOIN branches b ON b.id=s.branch_id
                      LEFT JOIN attendance a ON a.student_id=s.id
                      LEFT JOIN subjects sub ON sub.id=a.subject_id
                      GROUP BY s.id,s.roll_no,s.prn,s.name,b.name,sub.name
                      ORDER BY b.name,s.roll_no""").fetchall()
    c.close()
    out=io.StringIO(); w=csv.writer(out)
    w.writerow(["Roll No","PRN","Student","Branch","Subject","Total","Present","Absent","Percentage"])
    for r in rows:
        total=r["total"] or 0; p=r["present"] or 0
        w.writerow([r["roll_no"],r["prn"],r["name"],r["branch_name"],r["subject_name"] or "",
                    total,p,total-p,f"{round(p*100/total,1) if total else 0}%"])
    return send_file(io.BytesIO(out.getvalue().encode()),mimetype="text/csv",
                     as_attachment=True,download_name="attendance_report.csv")

if __name__=="__main__":
    init_db()
    app.run(debug=True)
