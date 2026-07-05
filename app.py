import os
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from anomaly import calculate_profile_anomaly, summarize_anomaly_results
from database import DatabaseConfigError, db_cursor
from eligibility import check_eligibility
from prediction import placement_readiness
from validation import MAX_RESUME_SIZE, allowed_resume, validate_student_data


load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "dev-only-change-me"),
        UPLOAD_FOLDER=os.getenv("UPLOAD_FOLDER", "uploads"),
        MAX_CONTENT_LENGTH=MAX_RESUME_SIZE,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    @app.errorhandler(DatabaseConfigError)
    def database_error(error):
        return render_template("error.html", message=str(error)), 503

    @app.errorhandler(413)
    def file_too_large(error):
        return render_template("error.html", message="Uploaded resume is too large."), 413

    def login_required(role=None):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                if "user_id" not in session:
                    flash("Please log in first.", "error")
                    return redirect(url_for("login"))
                if role and session.get("role") != role:
                    flash("You do not have permission to view that page.", "error")
                    return redirect(url_for("index"))
                return view(*args, **kwargs)

            return wrapped

        return decorator

    def fetch_student(student_id):
        with db_cursor() as (_, cursor):
            cursor.execute("SELECT * FROM students WHERE id=%s", (student_id,))
            return cursor.fetchone()

    def fetch_companies():
        with db_cursor() as (_, cursor):
            cursor.execute("SELECT * FROM companies ORDER BY company_name")
            return cursor.fetchall()

    def fetch_company(company_id):
        with db_cursor() as (_, cursor):
            cursor.execute("SELECT * FROM companies WHERE id=%s", (company_id,))
            return cursor.fetchone()

    def fetch_students():
        with db_cursor() as (_, cursor):
            cursor.execute("SELECT * FROM students ORDER BY name")
            return cursor.fetchall()

    def save_resume_file(resume, regno):
        if not resume or not resume.filename:
            return None
        filename = secure_filename(resume.filename)
        generated = f"{regno.strip()}_{filename}"
        resume.save(os.path.join(app.config["UPLOAD_FOLDER"], generated))
        return generated

    def build_student_analysis(students, companies):
        rows = []
        for student in students:
            analysis = calculate_profile_anomaly(student, companies)
            rows.append({"student": student, "analysis": analysis})
        return rows

    def summarize_student_analysis(rows):
        anomaly_rows = [{"status": row["analysis"]["status"]} for row in rows]
        anomaly_summary = summarize_anomaly_results(anomaly_rows)
        prediction_labels = ("Likely Eligible", "Needs Improvement", "Not Eligible Currently")
        prediction_counts = {label: 0 for label in prediction_labels}
        for row in rows:
            prediction_counts[row["analysis"]["category"]] += 1
        total = len(rows)
        prediction_percentages = {
            label: (round((count / total) * 100, 2) if total else 0)
            for label, count in prediction_counts.items()
        }
        return {
            "total": total,
            "anomaly": anomaly_summary,
            "prediction_counts": prediction_counts,
            "prediction_percentages": prediction_percentages,
        }

    def student_analysis_context():
        students = fetch_students()
        companies = fetch_companies()
        rows = build_student_analysis(students, companies)
        summary = summarize_student_analysis(rows)
        chart_data = {
            "anomaly": {
                "labels": ["Perfect Profile", "Profile Deviated", "Not Suitable"],
                "counts": [
                    summary["anomaly"]["counts"]["Perfect Profile"],
                    summary["anomaly"]["counts"]["Profile Deviated"],
                    summary["anomaly"]["counts"]["Not Suitable"],
                ],
            },
            "prediction": {
                "labels": ["Likely Eligible", "Needs Improvement", "Not Eligible Currently"],
                "counts": [
                    summary["prediction_counts"]["Likely Eligible"],
                    summary["prediction_counts"]["Needs Improvement"],
                    summary["prediction_counts"]["Not Eligible Currently"],
                ],
            },
        }
        return students, companies, rows, summary, chart_data

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            form = request.form
            resume = request.files.get("resume")

            with db_cursor() as (_, cursor):
                cursor.execute("SELECT regno, email, phone FROM students")
                rows = cursor.fetchall()

            existing_regnos = {row["regno"] for row in rows}
            existing_emails = {row["email"].lower() for row in rows}
            existing_phones = {row["phone"] for row in rows if row.get("phone")}
            validation = validate_student_data(
                form,
                existing_regnos=existing_regnos,
                existing_emails=existing_emails,
                existing_phones=existing_phones,
                resume_file=resume,
                require_password=True,
            )
            if not validation["valid"]:
                for item in validation["errors"]:
                    flash(item, "error")
                return render_template("register.html"), 400

            resume_filename = save_resume_file(resume, form["regno"]) if resume and resume.filename else None

            password_hash = generate_password_hash(form["password"])
            with db_cursor() as (_, cursor):
                cursor.execute(
                    """
                    INSERT INTO students
                    (regno, name, email, phone, department, cgpa, arrears, skills, resume, password_hash)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        form["regno"].strip(),
                        form["name"].strip(),
                        form["email"].strip().lower(),
                        form.get("phone", "").strip(),
                        form["department"].strip(),
                        float(form["cgpa"]),
                        int(form["arrears"]),
                        form.get("skills", "").strip(),
                        resume_filename,
                        password_hash,
                    ),
                )
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            with db_cursor() as (_, cursor):
                cursor.execute("SELECT * FROM students WHERE email=%s", (email,))
                student = cursor.fetchone()
            if student and check_password_hash(student["password_hash"], password):
                session.clear()
                session["user_id"] = student["id"]
                session["role"] = "student"
                session["name"] = student["name"]
                return redirect(url_for("dashboard"))
            flash("Invalid student login.", "error")
            return render_template("login.html", mode="student"), 401
        return render_template("login.html", mode="student")

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            with db_cursor() as (_, cursor):
                cursor.execute("SELECT * FROM admins WHERE username=%s", (username,))
                admin = cursor.fetchone()
            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session["user_id"] = admin["id"]
                session["role"] = "admin"
                session["name"] = admin["username"]
                return redirect(url_for("admin_dashboard"))
            flash("Invalid admin login.", "error")
            return render_template("login.html", mode="admin"), 401
        return render_template("login.html", mode="admin")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("Logged out successfully.", "success")
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required("student")
    def dashboard():
        student = fetch_student(session["user_id"])
        companies = fetch_companies()
        prediction = placement_readiness(student, companies)
        return render_template("dashboard.html", student=student, companies=companies, prediction=prediction)

    @app.route("/profile")
    @login_required("student")
    def profile():
        student = fetch_student(session["user_id"])
        return render_template("profile.html", student=student)

    @app.route("/profile/edit", methods=["GET", "POST"])
    @login_required("student")
    def edit_profile():
        student = fetch_student(session["user_id"])
        if request.method == "POST":
            form = request.form.copy()
            form["regno"] = student["regno"]
            resume = request.files.get("resume")

            with db_cursor() as (_, cursor):
                cursor.execute("SELECT email, phone FROM students WHERE id<>%s", (session["user_id"],))
                rows = cursor.fetchall()

            validation = validate_student_data(
                form,
                existing_emails={row["email"].lower() for row in rows},
                existing_phones={row["phone"] for row in rows if row.get("phone")},
                resume_file=resume,
            )
            if not validation["valid"]:
                for item in validation["errors"]:
                    flash(item, "error")
                return render_template("edit_profile.html", student={**student, **form}), 400

            resume_filename = student.get("resume")
            if resume and resume.filename:
                resume_filename = save_resume_file(resume, student["regno"])

            with db_cursor() as (_, cursor):
                cursor.execute(
                    """
                    UPDATE students
                    SET name=%s, email=%s, phone=%s, department=%s, cgpa=%s, arrears=%s, skills=%s, resume=%s
                    WHERE id=%s
                    """,
                    (
                        form["name"].strip(),
                        form["email"].strip().lower(),
                        form.get("phone", "").strip(),
                        form["department"].strip(),
                        float(form["cgpa"]),
                        int(form["arrears"]),
                        form.get("skills", "").strip(),
                        resume_filename,
                        session["user_id"],
                    ),
                )
            flash("Profile updated successfully.", "success")
            return redirect(url_for("profile"))
        return render_template("edit_profile.html", student=student)

    @app.route("/companies")
    @login_required("student")
    def companies():
        return render_template("company.html", companies=fetch_companies())

    @app.route("/companies/<int:company_id>")
    @login_required("student")
    def company_detail(company_id):
        student = fetch_student(session["user_id"])
        company = fetch_company(company_id)
        if not company:
            return render_template("error.html", message="Company not found."), 404
        result = check_eligibility(student, company)
        return render_template("company_detail.html", company=company, student=student, result=result)

    @app.route("/eligibility", methods=["GET", "POST"])
    @login_required("student")
    def eligibility():
        student = fetch_student(session["user_id"])
        companies = fetch_companies()
        result = None
        selected_company = None
        if request.method == "POST":
            company_id = request.form.get("company_id")
            selected_company = next((item for item in companies if str(item["id"]) == str(company_id)), None)
            if selected_company:
                result = check_eligibility(student, selected_company)
        return render_template(
            "eligibility.html",
            student=student,
            companies=companies,
            result=result,
            selected_company=selected_company,
        )

    @app.route("/anomaly")
    @login_required("student")
    def anomaly():
        return redirect(url_for("profile_feedback"))

    @app.route("/profile-feedback")
    @login_required("student")
    def profile_feedback():
        student = fetch_student(session["user_id"])
        result = placement_readiness(student, fetch_companies())
        return render_template("profile_feedback.html", student=student, result=result)

    @app.route("/prediction")
    @login_required("student")
    def prediction():
        student = fetch_student(session["user_id"])
        result = placement_readiness(student, fetch_companies())
        return render_template("prediction.html", student=student, result=result)

    @app.route("/admin")
    @login_required("admin")
    def admin_dashboard():
        students, companies, rows, summary, _ = student_analysis_context()
        recent_students = students[:5]
        return render_template(
            "dashboard.html",
            students=students,
            companies=companies,
            rows=rows,
            summary=summary,
            recent_students=recent_students,
            admin=True,
        )

    @app.route("/admin/students")
    @login_required("admin")
    def admin_students():
        students, companies, rows, _, _ = student_analysis_context()
        return render_template("admin_students.html", students=students, companies=companies, rows=rows)

    @app.route("/admin/companies")
    @login_required("admin")
    def admin_companies():
        return render_template("admin_companies.html", companies=fetch_companies())

    @app.route("/admin/student-analysis")
    @login_required("admin")
    def admin_student_analysis():
        _, companies, rows, summary, chart_data = student_analysis_context()
        return render_template(
            "admin_student_analysis.html",
            companies=companies,
            rows=rows,
            summary=summary,
            chart_data=chart_data,
        )

    @app.route("/admin/anomalies")
    @login_required("admin")
    def admin_anomalies():
        return redirect(url_for("admin_student_analysis"))

    @app.route("/admin/anomalies/<int:student_id>")
    @login_required("admin")
    def admin_anomaly_detail(student_id):
        return redirect(url_for("admin_student_analysis_detail", student_id=student_id))

    @app.route("/admin/students/<int:student_id>")
    @login_required("admin")
    def admin_student_detail(student_id):
        return redirect(url_for("admin_student_analysis_detail", student_id=student_id))

    @app.route("/admin/student-analysis/<int:student_id>")
    @login_required("admin")
    def admin_student_analysis_detail(student_id):
        student = fetch_student(student_id)
        if not student:
            return render_template("error.html", message="Student not found."), 404
        companies = fetch_companies()
        result = calculate_profile_anomaly(student, companies)
        return render_template("student_detail.html", student=student, result=result)

    @app.route("/admin/predictions")
    @login_required("admin")
    def admin_predictions():
        return redirect(url_for("admin_student_analysis"))

    @app.route("/admin/company/add", methods=["POST"])
    @login_required("admin")
    def add_company():
        form = request.form
        with db_cursor() as (_, cursor):
            cursor.execute(
                """
                INSERT INTO companies (company_name, min_cgpa, max_arrears, required_skills, description)
                VALUES (%s,%s,%s,%s,%s)
                """,
                (
                    form["company_name"].strip(),
                    float(form["min_cgpa"]),
                    int(form["max_arrears"]),
                    form.get("required_skills", "").strip(),
                    form.get("description", "").strip(),
                ),
            )
        flash("Company added.", "success")
        return redirect(url_for("admin_companies"))

    @app.route("/admin/company/<int:company_id>/edit", methods=["POST"])
    @login_required("admin")
    def edit_company(company_id):
        form = request.form
        with db_cursor() as (_, cursor):
            cursor.execute(
                """
                UPDATE companies
                SET company_name=%s, min_cgpa=%s, max_arrears=%s, required_skills=%s, description=%s
                WHERE id=%s
                """,
                (
                    form["company_name"].strip(),
                    float(form["min_cgpa"]),
                    int(form["max_arrears"]),
                    form.get("required_skills", "").strip(),
                    form.get("description", "").strip(),
                    company_id,
                ),
            )
        flash("Company updated.", "success")
        return redirect(url_for("admin_companies"))

    @app.route("/admin/company/<int:company_id>/delete", methods=["POST"])
    @login_required("admin")
    def delete_company(company_id):
        with db_cursor() as (_, cursor):
            cursor.execute("DELETE FROM companies WHERE id=%s", (company_id,))
        flash("Company deleted.", "success")
        return redirect(url_for("admin_companies"))

    @app.route("/admin/eligibility")
    @login_required("admin")
    def admin_eligibility():
        return redirect(url_for("admin_student_analysis"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=False)
