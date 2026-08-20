# Faculty Attendance App - Complete Package

## Features
- Faculty login
- Faculty dashboard
- Add subjects
- Add branches
- Add new students
- Student photo, name, Roll No., PRN and email
- Student list sorted by Roll No.
- One-student-at-a-time attendance UI
- Student photo at top
- Roll No. and PRN below photo
- Present button on left
- Absent button on right
- Clicking Present/Absent saves immediately and opens next Roll No.
- Student attendance history
- Attendance reports
- CSV export
- SQLite database
- No separate REST API

## Demo
Faculty ID: F101
Password: password

## Windows setup
```powershell
cd faculty_attendance_app
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000
