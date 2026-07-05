def _skill_set(value):
    if not value:
        return set()
    return {item.strip().lower() for item in value.split(",") if item.strip()}


def check_eligibility(student, company):
    student_cgpa = float(student.get("cgpa", 0))
    student_arrears = int(student.get("arrears", 0))
    min_cgpa = float(company.get("min_cgpa", 0))
    max_arrears = int(company.get("max_arrears", 0))

    matched_conditions = []
    failed_conditions = []

    if student_cgpa >= min_cgpa:
        matched_conditions.append(f"CGPA {student_cgpa:.2f} meets minimum {min_cgpa:.2f}")
    else:
        failed_conditions.append(f"CGPA {student_cgpa:.2f} is below minimum {min_cgpa:.2f}")

    if student_arrears <= max_arrears:
        matched_conditions.append(f"Arrears {student_arrears} within allowed {max_arrears}")
    else:
        failed_conditions.append(f"Arrears {student_arrears} exceed allowed {max_arrears}")

    student_skills = _skill_set(student.get("skills", ""))
    required_skills = _skill_set(company.get("required_skills", ""))
    matched_skills = sorted(student_skills & required_skills)
    missing_skills = sorted(required_skills - student_skills)
    skill_match_percentage = 0
    if required_skills:
        skill_match_percentage = round((len(matched_skills) / len(required_skills)) * 100, 2)

    eligible = not failed_conditions
    if eligible:
        explanation = "Eligible to apply: the student meets the CGPA and arrears requirements."
    else:
        explanation = "The student is not eligible because one or more academic requirements failed."

    if required_skills:
        if missing_skills:
            explanation += " Skill improvement recommended: missing " + ", ".join(missing_skills) + "."
        else:
            explanation += " All listed required skills match."

    return {
        "eligible": eligible,
        "cgpa_matched": student_cgpa >= min_cgpa,
        "arrears_matched": student_arrears <= max_arrears,
        "matched_conditions": matched_conditions,
        "failed_conditions": failed_conditions,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "skill_match_percentage": skill_match_percentage,
        "explanation": explanation,
    }
