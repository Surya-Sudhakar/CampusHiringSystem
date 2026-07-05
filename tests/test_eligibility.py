from eligibility import check_eligibility


def test_eligible_student_matches_conditions_and_skills():
    student = {"cgpa": 8.2, "arrears": 0, "skills": "Python, SQL"}
    company = {"min_cgpa": 7.0, "max_arrears": 1, "required_skills": "Python, Java"}

    result = check_eligibility(student, company)

    assert result["eligible"] is True
    assert "python" in result["matched_skills"]
    assert "java" in result["missing_skills"]


def test_ineligible_student_reports_failures():
    student = {"cgpa": 5.5, "arrears": 4, "skills": ""}
    company = {"min_cgpa": 7.0, "max_arrears": 1, "required_skills": ""}

    result = check_eligibility(student, company)

    assert result["eligible"] is False
    assert len(result["failed_conditions"]) == 2
