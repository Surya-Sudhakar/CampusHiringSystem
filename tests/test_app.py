from contextlib import contextmanager
from io import BytesIO
from unittest.mock import patch

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from database import DatabaseConfigError, get_db_config


STUDENT = {
    "id": 1,
    "regno": "CH001",
    "name": "Asha",
    "email": "asha@example.com",
    "phone": "9876543210",
    "department": "CSE",
    "cgpa": 8.2,
    "arrears": 0,
    "skills": "Python, SQL",
    "resume": None,
    "password_hash": generate_password_hash("secret123"),
}

COMPANIES = [
    {"id": 1, "company_name": "TCS", "min_cgpa": 7.0, "max_arrears": 2, "required_skills": "Python", "description": "Test"}
]


class FakeCursor:
    def __init__(self):
        self.result = None

    def execute(self, query, params=None):
        query_lower = " ".join(query.lower().split())
        if "select regno, email from students" in query_lower:
            self.result = []
        elif "select * from students where email" in query_lower:
            self.result = STUDENT if params and params[0] == STUDENT["email"] else None
        elif "select * from students where id" in query_lower:
            self.result = STUDENT
        elif "select * from companies" in query_lower:
            self.result = COMPANIES
        elif "select * from students order by" in query_lower:
            self.result = [STUDENT]
        else:
            self.result = None

    def fetchone(self):
        return self.result

    def fetchall(self):
        return self.result or []


class FakeConnection:
    def commit(self):
        pass

    def rollback(self):
        pass


@contextmanager
def fake_db_cursor(dictionary=True):
    yield FakeConnection(), FakeCursor()


class EmptyStudentCursor(FakeCursor):
    def execute(self, query, params=None):
        query_lower = " ".join(query.lower().split())
        if "select * from students order by" in query_lower:
            self.result = []
        elif "select * from companies" in query_lower:
            self.result = COMPANIES
        else:
            super().execute(query, params)


@contextmanager
def empty_students_db_cursor(dictionary=True):
    yield FakeConnection(), EmptyStudentCursor()


@pytest.fixture()
def client():
    app = create_app({"TESTING": True, "UPLOAD_FOLDER": "test_uploads", "SECRET_KEY": "test"})
    return app.test_client()


def login_admin(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 99
        sess["role"] = "admin"
        sess["name"] = "admin"


def test_home_page_response(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Campus Hiring Management System" in response.data


def test_registration_validation_rejects_invalid_file(client):
    data = {
        "regno": "CH002",
        "name": "Bala",
        "email": "bala@example.com",
        "phone": "9876543210",
        "department": "IT",
        "cgpa": "8",
        "arrears": "0",
        "skills": "Python",
        "password": "secret123",
        "resume": (BytesIO(b"bad"), "resume.exe"),
    }
    with patch("app.db_cursor", fake_db_cursor):
        response = client.post("/register", data=data, content_type="multipart/form-data")
    assert response.status_code == 400
    assert b"Unsupported resume extension" in response.data


def test_login_validation_rejects_bad_password(client):
    with patch("app.db_cursor", fake_db_cursor):
        response = client.post("/login", data={"email": STUDENT["email"], "password": "wrong"})
    assert response.status_code == 401
    assert b"Invalid student login" in response.data


def test_login_validation_accepts_valid_password(client):
    with patch("app.db_cursor", fake_db_cursor):
        response = client.post("/login", data={"email": STUDENT["email"], "password": "secret123"})
    assert response.status_code == 302
    assert "/dashboard" in response.location


def test_protected_route_redirects(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


def test_admin_anomaly_route_requires_authentication(client):
    response = client.get("/admin/student-analysis")

    assert response.status_code == 302
    assert "/login" in response.location


def test_admin_dashboard_is_summary_only(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        response = client.get("/admin")

    assert response.status_code == 200
    assert b"Total Students" in response.data
    assert b"Total Companies" in response.data
    assert b"Perfect Profiles" in response.data
    assert b"Profile Deviated" in response.data
    assert b"Not Suitable" in response.data
    assert b"View Students" in response.data
    assert b"Manage Companies" in response.data
    assert b"View Student Analysis" in response.data
    assert b"Add Company" not in response.data
    assert b"Eligible Companies" not in response.data
    assert b"Registration Number" not in response.data


def test_admin_students_route_displays_compact_rows(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        response = client.get("/admin/students")

    assert response.status_code == 200
    assert b"Registration Number" in response.data
    assert b"View Analysis" in response.data
    assert b"CH001" in response.data
    assert b"Profile Match" not in response.data
    assert b"Anomaly Percentage" not in response.data
    assert b"Prediction" not in response.data


def test_admin_companies_route_contains_crud_forms(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        response = client.get("/admin/companies")

    assert response.status_code == 200
    assert b"Add Company" in response.data
    assert b"Existing Companies" in response.data
    assert b"TCS" in response.data


def test_admin_company_crud_redirects_to_companies(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        add_response = client.post(
            "/admin/company/add",
            data={
                "company_name": "NewCo",
                "description": "Hiring",
                "min_cgpa": "7.0",
                "max_arrears": "1",
                "required_skills": "Python",
            },
        )
        edit_response = client.post(
            "/admin/company/1/edit",
            data={
                "company_name": "TCS",
                "description": "Updated",
                "min_cgpa": "7.5",
                "max_arrears": "1",
                "required_skills": "Python, SQL",
            },
        )
        delete_response = client.post("/admin/company/1/delete")

    assert add_response.status_code == 302
    assert "/admin/companies" in add_response.location
    assert edit_response.status_code == 302
    assert "/admin/companies" in edit_response.location
    assert delete_response.status_code == 302
    assert "/admin/companies" in delete_response.location


def test_admin_student_analysis_route_displays_all_students_and_chart_data(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        response = client.get("/admin/student-analysis")

    assert response.status_code == 200
    assert b"CH001" in response.data
    assert b"Asha" in response.data
    assert b"Profile Deviated" in response.data
    assert b"Not Suitable" in response.data
    assert b"Likely Eligible" in response.data
    assert b"Profile Match" in response.data
    assert b"Anomaly Percentage" in response.data
    assert b"profileDoughnut" in response.data
    assert b"profileBar" in response.data


def test_admin_student_analysis_zero_student_statistics_work(client):
    login_admin(client)

    with patch("app.db_cursor", empty_students_db_cursor):
        response = client.get("/admin/student-analysis")

    assert response.status_code == 200
    assert b"Total Students" in response.data
    assert b"No registered students found." in response.data
    assert b'"counts": [0, 0, 0]' in response.data


def test_individual_admin_student_analysis_route_works(client):
    login_admin(client)

    with patch("app.db_cursor", fake_db_cursor):
        response = client.get("/admin/student-analysis/1")

    assert response.status_code == 200
    assert b"Student Profile Analysis" in response.data
    assert b"Score Breakdown" in response.data
    assert b"Eligibility Summary" in response.data
    assert b"Eligible company names" in response.data
    assert b"Ineligible company names" in response.data
    assert b"Anomaly Percentage = 100 - Profile Match" in response.data
    assert b"Reasons for Deviation" in response.data
    assert b"Suggestions for Improvement" in response.data
    assert b"Asha" in response.data


def test_old_duplicated_admin_routes_redirect_to_student_analysis(client):
    login_admin(client)

    response = client.get("/admin/anomalies")
    prediction_response = client.get("/admin/predictions")
    eligibility_response = client.get("/admin/eligibility")
    detail_response = client.get("/admin/anomalies/1")
    old_student_detail_response = client.get("/admin/students/1")

    assert response.status_code == 302
    assert "/admin/student-analysis" in response.location
    assert prediction_response.status_code == 302
    assert "/admin/student-analysis" in prediction_response.location
    assert eligibility_response.status_code == 302
    assert "/admin/student-analysis" in eligibility_response.location
    assert detail_response.status_code == 302
    assert "/admin/student-analysis/1" in detail_response.location
    assert old_student_detail_response.status_code == 302
    assert "/admin/student-analysis/1" in old_student_detail_response.location


def test_database_configuration_handling(monkeypatch):
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    monkeypatch.delenv("MYSQL_USER", raising=False)
    monkeypatch.delenv("MYSQL_DATABASE", raising=False)
    with pytest.raises(DatabaseConfigError):
        get_db_config()
