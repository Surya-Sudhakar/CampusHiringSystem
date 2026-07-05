from io import BytesIO

from werkzeug.datastructures import FileStorage

from anomaly import allowed_resume, anomaly_status, calculate_profile_anomaly, summarize_anomaly_results
from prediction import placement_readiness
from validation import validate_student_data


def test_validation_rules_find_invalid_data():
    data = {
        "regno": "",
        "name": "",
        "department": "",
        "email": "bad-email",
        "phone": "abc",
        "cgpa": "11",
        "arrears": "-1",
    }

    result = validate_student_data(data)

    assert result["valid"] is False
    assert "Missing registration number." in result["errors"]
    assert "Invalid CGPA outside 0-10." in result["errors"]
    assert "Negative arrears are not allowed." in result["errors"]
    assert "Invalid email format." in result["errors"]
    assert "Invalid phone format." in result["errors"]


def test_duplicate_and_invalid_resume_detection():
    resume = FileStorage(stream=BytesIO(b"fake"), filename="resume.exe", content_type="application/octet-stream")
    data = {
        "regno": "R1",
        "name": "Asha",
        "department": "CSE",
        "email": "asha@example.com",
        "phone": "9876543210",
        "cgpa": "8",
        "arrears": "0",
    }

    result = validate_student_data(data, {"R1"}, {"asha@example.com"}, resume_file=resume)

    assert "Duplicate registration number." in result["errors"]
    assert "Duplicate email." in result["errors"]
    assert "Unsupported resume extension." in result["errors"]
    assert allowed_resume("resume.pdf") is True
    assert allowed_resume("resume.exe") is False


def test_validation_blocks_phone_length_and_duplicate_phone():
    short_phone = {"regno": "R3", "name": "Asha", "department": "CSE", "email": "asha3@example.com", "phone": "12345", "cgpa": "8", "arrears": "0"}
    long_phone = {"regno": "R4", "name": "Bala", "department": "IT", "email": "bala@example.com", "phone": "9876543210000", "cgpa": "8", "arrears": "0"}
    duplicate_phone = {"regno": "R5", "name": "Chitra", "department": "ECE", "email": "chitra@example.com", "phone": "9876543210", "cgpa": "8", "arrears": "0"}

    assert "Phone number too short." in validate_student_data(short_phone)["errors"]
    assert "Phone number too long." in validate_student_data(long_phone)["errors"]
    assert "Duplicate phone number." in validate_student_data(duplicate_phone, existing_phones={"98765 43210"})["errors"]


def test_arrears_cannot_exceed_ten():
    data = {"regno": "R2", "name": "Asha", "department": "CSE", "email": "asha2@example.com", "phone": "9876543210", "cgpa": "8", "arrears": "100"}

    result = validate_student_data(data)

    assert result["valid"] is False
    assert "Invalid arrears outside 0-10." in result["errors"]


def test_validation_does_not_affect_readiness_score():
    student = {"cgpa": 10, "arrears": 0, "skills": "Python, SQL"}
    companies = [{"min_cgpa": 7, "max_arrears": 0, "required_skills": "Python, SQL"}]

    baseline = placement_readiness(student, companies)
    invalid_metadata = dict(student, phone="abc", email="bad-email")

    assert placement_readiness(invalid_metadata, companies)["score"] == baseline["score"]


def test_anomaly_percentage_equals_100_minus_readiness():
    student = {"cgpa": 10, "arrears": 0, "skills": "Python, SQL"}
    companies = [{"min_cgpa": 7, "max_arrears": 0, "required_skills": "Python, SQL"}]

    result = calculate_profile_anomaly(student, companies)

    assert result["profile_match_percentage"] == 100
    assert result["anomaly_percentage"] == 0
    assert result["status"] == "Perfect Profile"


def test_anomaly_status_boundaries():
    assert anomaly_status(90) == "Perfect Profile"
    assert anomaly_status(60) == "Profile Deviated"
    assert anomaly_status(59.99) == "Not Suitable"


def test_zero_student_statistics_include_all_categories():
    stats = summarize_anomaly_results([])

    assert stats["total"] == 0
    assert stats["counts"] == {"Perfect Profile": 0, "Profile Deviated": 0, "Not Suitable": 0}
    assert stats["percentages"] == {"Perfect Profile": 0, "Profile Deviated": 0, "Not Suitable": 0}


def test_one_company_eligible_can_still_be_not_suitable_overall():
    student = {"cgpa": 6, "arrears": 5, "skills": "HTML, CSS, Testing"}
    companies = [
        {"company_name": "TCS", "min_cgpa": 7, "max_arrears": 2, "required_skills": "Python, SQL"},
        {"company_name": "Infosys", "min_cgpa": 6.5, "max_arrears": 3, "required_skills": "Java, SQL"},
        {"company_name": "Wipro", "min_cgpa": 6, "max_arrears": 5, "required_skills": "HTML, CSS, Testing"},
        {"company_name": "Accenture", "min_cgpa": 7.5, "max_arrears": 0, "required_skills": "Cloud"},
    ]

    result = calculate_profile_anomaly(student, companies)

    assert result["eligible_company_count"] == 1
    assert result["company_count"] == 4
    assert result["eligible_company_percentage"] == 25
    assert result["category"] == "Not Eligible Currently"
    assert result["status"] == "Not Suitable"
