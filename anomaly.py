from validation import MAX_RESUME_SIZE, allowed_resume, validate_student_data


ANOMALY_STATUSES = ("Perfect Profile", "Profile Deviated", "Not Suitable")


def split_skills(skills):
    if not skills:
        return []
    return [item.strip() for item in str(skills).split(",") if item.strip()]


def anomaly_status(readiness_score):
    if readiness_score >= 90:
        return "Perfect Profile"
    if readiness_score >= 60:
        return "Profile Deviated"
    return "Not Suitable"


def calculate_profile_anomaly(student, companies=None):
    from profile_scoring import calculate_readiness

    readiness = calculate_readiness(student, companies or [])
    anomaly_percentage = round(100 - readiness["score"], 2)
    return {
        **readiness,
        "readiness_score": readiness["score"],
        "profile_match_percentage": readiness["score"],
        "anomaly_percentage": anomaly_percentage,
        "status": anomaly_status(readiness["score"]),
        "reasons": readiness["deviation_reasons"],
        "score_breakdown": readiness["components"],
    }


def summarize_anomaly_results(results):
    total = len(results)
    counts = {status: 0 for status in ANOMALY_STATUSES}
    for result in results:
        counts[result["status"]] += 1

    percentages = {
        status: (round((count / total) * 100, 2) if total else 0)
        for status, count in counts.items()
    }
    return {"total": total, "counts": counts, "percentages": percentages}


def check_student_anomalies(
    data,
    existing_regnos=None,
    existing_emails=None,
    existing_phones=None,
    resume_file=None,
    max_size=MAX_RESUME_SIZE,
    include_profile_checks=True,
):
    result = validate_student_data(
        data,
        existing_regnos=existing_regnos,
        existing_emails=existing_emails,
        existing_phones=existing_phones if include_profile_checks else None,
        resume_file=resume_file,
        max_size=max_size,
    )
    return {
        "has_anomalies": bool(result["errors"]),
        "anomalies": result["errors"],
        "label": "Compatibility validation wrapper",
    }
