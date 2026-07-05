from eligibility import check_eligibility


DISCLAIMER = (
    "This is a rule-based educational estimate, not a final recruitment decision "
    "or a trained machine-learning prediction."
)


def normalize_skills(skills):
    if not skills:
        return set()
    return {item.strip().lower() for item in str(skills).split(",") if item.strip()}


def academic_points(cgpa):
    cgpa = float(cgpa or 0)
    if cgpa >= 8.0:
        return 35
    if cgpa >= 7.0:
        return 28
    if cgpa >= 6.0:
        return 18
    return 5


def arrears_points(arrears):
    arrears = int(arrears or 0)
    if arrears == 0:
        return 20
    if arrears == 1:
        return 15
    if arrears == 2:
        return 10
    if arrears <= 4:
        return 5
    return 0


def prediction_category(score):
    if score >= 75:
        return "Likely Eligible"
    if score >= 50:
        return "Needs Improvement"
    return "Not Eligible Currently"


def student_feedback_label(score):
    if score >= 75:
        return "Strong Profile"
    if score >= 50:
        return "Needs Improvement"
    return "Not Ready Yet"


def requested_company_skills(companies):
    required = set()
    for company in companies or []:
        required.update(normalize_skills(company.get("required_skills", "")))
    return required


def calculate_readiness(student, companies=None):
    companies = companies or []
    cgpa = float(student.get("cgpa") or 0)
    arrears = int(student.get("arrears") or 0)
    student_skills = normalize_skills(student.get("skills", ""))
    reference_skills = requested_company_skills(companies)

    academic = academic_points(cgpa)
    arrears_score = arrears_points(arrears)

    matched_relevant_skills = sorted(student_skills & reference_skills)
    missing_relevant_skills = sorted(reference_skills - student_skills)
    if reference_skills:
        relevant_skill_coverage = len(matched_relevant_skills) / len(reference_skills)
        skill_explanation = "Relevant skill coverage is based on all distinct required skills from active companies."
    else:
        relevant_skill_coverage = 0
        skill_explanation = "No company skill baseline is available."
    skill_points = round(relevant_skill_coverage * 25, 2)

    eligible_companies = []
    ineligible_companies = []
    for company in companies:
        result = check_eligibility(student, company)
        item = {"company": company, "result": result}
        if result["eligible"]:
            eligible_companies.append(item)
        else:
            ineligible_companies.append(item)

    if companies:
        eligibility_coverage = len(eligible_companies) / len(companies)
        company_explanation = "Company coverage is based on academic eligibility for active companies."
    else:
        eligibility_coverage = 0
        company_explanation = "No active-company baseline is available."
    company_points = round(eligibility_coverage * 20, 2)

    score = round(max(0, min(100, academic + arrears_score + skill_points + company_points)), 2)

    academic_strengths = []
    academic_concerns = []
    if cgpa >= 8:
        academic_strengths.append("CGPA is strong for campus hiring.")
    elif cgpa >= 7:
        academic_strengths.append("CGPA meets many company requirements.")
    else:
        academic_concerns.append("CGPA may be below several company requirements.")

    if arrears == 0:
        academic_strengths.append("No active arrears.")
    elif arrears <= 2:
        academic_concerns.append("Some companies may restrict students with arrears.")
    else:
        academic_concerns.append("High arrears reduce company eligibility.")

    suggestions = []
    if missing_relevant_skills:
        suggestions.append("Improve frequently requested skills: " + ", ".join(missing_relevant_skills[:5]) + ".")
    if not student.get("resume"):
        suggestions.append("Upload a resume. The system only checks whether a resume is present; it does not parse resume content.")
    if not companies:
        suggestions.append("Add companies to create a useful campus baseline.")
    if not suggestions:
        suggestions.append("Maintain current academic performance and keep skills updated.")

    deviation_reasons = []
    if academic < 28:
        deviation_reasons.append("Academic performance is below the preferred campus baseline.")
    if arrears_score < 20:
        deviation_reasons.append("Arrears reduce readiness.")
    if skill_points < 15 and reference_skills:
        deviation_reasons.append("Relevant skill coverage is limited.")
    if company_points < 10 and companies:
        deviation_reasons.append("Eligible-company coverage is limited.")
    if not deviation_reasons:
        deviation_reasons.append("No major deviation from the campus baseline.")

    return {
        "score": score,
        "category": prediction_category(score),
        "student_label": student_feedback_label(score),
        "disclaimer": DISCLAIMER,
        "academic_points": academic,
        "arrears_points": arrears_score,
        "skill_points": skill_points,
        "company_points": company_points,
        "components": {
            "academic": academic,
            "arrears": arrears_score,
            "skills": skill_points,
            "company_coverage": company_points,
        },
        "matched_relevant_skills": matched_relevant_skills,
        "missing_relevant_skills": missing_relevant_skills,
        "relevant_skill_coverage_percentage": round(relevant_skill_coverage * 100, 2),
        "skill_explanation": skill_explanation,
        "eligible_companies": eligible_companies,
        "ineligible_companies": ineligible_companies,
        "eligible_company_count": len(eligible_companies),
        "company_count": len(companies),
        "eligible_company_percentage": round(eligibility_coverage * 100, 2),
        "company_explanation": company_explanation,
        "academic_strengths": academic_strengths,
        "academic_concerns": academic_concerns,
        "relevant_skill_strengths": matched_relevant_skills,
        "resume_status": "Resume uploaded" if student.get("resume") else "Resume not uploaded",
        "improvement_suggestions": suggestions,
        "deviation_reasons": deviation_reasons,
        "explanation": (
            f"Academic {academic}/35, arrears {arrears_score}/20, "
            f"skills {skill_points}/25, company coverage {company_points}/20. {DISCLAIMER}"
        ),
    }
