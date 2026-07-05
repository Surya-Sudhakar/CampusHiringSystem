# Campus Hiring Management System

A simple student project built with Flask, Jinja templates, MySQL, and pytest.

## Features

- Student registration and login
- Admin login
- Student dashboard
- Company listing
- Eligibility checking with explanation
- Rule-based anomaly detection for student data and resume uploads
- Educational heuristic placement-readiness prediction
- Admin company management
- Admin student eligibility view

## Windows Setup

Open PowerShell in the `CampusHiringSystem` folder.

1. Create a virtual environment.

   ```powershell
   python -m venv venv
   ```

2. Activate it.

   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

3. Install dependencies.

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Configure environment variables.

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set your real MySQL username, password, database host, and secret key. Do not commit `.env`.

5. Create the MySQL database and tables.

   ```powershell
   mysql -u your_mysql_user -p < schema.sql
   ```

6. Seed company records.

   ```powershell
   mysql -u your_mysql_user -p campus_hiring < seed.sql
   ```

7. Create or update the initial admin account.

   ```powershell
   python create_admin.py
   ```

8. Start Flask.

   ```powershell
   python app.py
   ```

9. Open the application.

   http://127.0.0.1:5000

10. Run tests.

   ```powershell
   pytest
   ```

## Environment Variables

- `MYSQL_HOST`
- `MYSQL_PORT`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `MYSQL_DATABASE`
- `FLASK_SECRET_KEY`
- `UPLOAD_FOLDER`

## Resume Upload Rules

Allowed extensions:

- PDF
- DOC
- DOCX

The app stores only the generated secure filename in MySQL. It does not execute or parse uploaded documents.

## Notes

This project uses parameterized SQL queries and Werkzeug password hashing. The prediction module is an educational heuristic, not a trained machine-learning model. The anomaly module is rule-based validation, not advanced artificial intelligence.
