from prediction import placement_readiness


def test_prediction_score_boundaries_and_category():
    student = {"cgpa": 9.5, "arrears": 0, "skills": "Python, SQL, Cloud, Java, Testing"}
    companies = [{"min_cgpa": 7.0, "max_arrears": 1, "required_skills": "Python, SQL, Cloud"}]

    result = placement_readiness(student, companies)

    assert 0 <= result["score"] <= 100
    assert result["category"] in {"Not Eligible Currently", "Needs Improvement", "Likely Eligible"}
    assert "not a final recruitment decision" in result["explanation"]


def test_low_prediction_for_weak_profile():
    result = placement_readiness({"cgpa": 2, "arrears": 8, "skills": ""}, [])

    assert result["score"] >= 0
    assert result["category"] == "Not Eligible Currently"


def test_prediction_categories_are_correct():
    companies = [
        {"min_cgpa": 7.0, "max_arrears": 2, "required_skills": "A, B, C"},
        {"min_cgpa": 8.0, "max_arrears": 1, "required_skills": "D, E"},
    ]
    likely = placement_readiness({"cgpa": 10, "arrears": 0, "skills": "A, B, C, D, E"}, companies)
    needs = placement_readiness({"cgpa": 7.2, "arrears": 2, "skills": "A, B"}, companies)
    not_eligible = placement_readiness({"cgpa": 4, "arrears": 8, "skills": ""}, [])

    assert likely["category"] == "Likely Eligible"
    assert needs["category"] == "Needs Improvement"
    assert not_eligible["category"] == "Not Eligible Currently"


def test_natural_maximum_score_is_100():
    student = {"cgpa": 10, "arrears": 0, "skills": "Python, SQL"}
    companies = [{"min_cgpa": 7, "max_arrears": 0, "required_skills": "Python, SQL"}]

    result = placement_readiness(student, companies)

    assert result["score"] == 100
