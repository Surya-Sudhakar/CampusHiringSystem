import os
import re


ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx"}
MAX_RESUME_SIZE = 2 * 1024 * 1024


def phone_digits(phone):
    return re.sub(r"\D", "", phone or "")


def allowed_resume(filename):
    if not filename or "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in ALLOWED_RESUME_EXTENSIONS


def _normalized_phone_set(phones):
    return {phone_digits(phone) for phone in (phones or set()) if phone_digits(phone)}


def validate_student_data(
    data,
    existing_regnos=None,
    existing_emails=None,
    existing_phones=None,
    current_student_id=None,
    resume_file=None,
    max_size=MAX_RESUME_SIZE,
    require_password=False,
):
    existing_regnos = existing_regnos or set()
    existing_emails = {str(email).lower() for email in (existing_emails or set())}
    existing_phones = _normalized_phone_set(existing_phones)
    errors = []

    regno = (data.get("regno") or "").strip()
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    department = (data.get("department") or "").strip()
    password = data.get("password") or ""

    if not regno:
        errors.append("Missing registration number.")
    elif regno in existing_regnos:
        errors.append("Duplicate registration number.")

    if not name:
        errors.append("Missing name.")

    if not department:
        errors.append("Missing department.")

    if require_password and not password:
        errors.append("Missing password.")

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("Invalid email format.")
    elif email in existing_emails:
        errors.append("Duplicate email.")

    digits = phone_digits(phone)
    if phone and not re.fullmatch(r"[0-9+\-\s]+", phone):
        errors.append("Invalid phone format.")
    elif phone:
        if len(digits) < 10:
            errors.append("Phone number too short.")
        elif len(digits) > 10:
            errors.append("Phone number too long.")
        elif digits in existing_phones:
            errors.append("Duplicate phone number.")

    try:
        cgpa = float(data.get("cgpa", ""))
        if cgpa < 0 or cgpa > 10:
            errors.append("Invalid CGPA outside 0-10.")
    except (TypeError, ValueError):
        errors.append("Invalid CGPA input.")

    try:
        arrears = int(data.get("arrears", ""))
        if arrears < 0:
            errors.append("Negative arrears are not allowed.")
        elif arrears > 10:
            errors.append("Invalid arrears outside 0-10.")
    except (TypeError, ValueError):
        errors.append("Invalid arrears input.")

    if resume_file and getattr(resume_file, "filename", ""):
        filename = os.path.basename(resume_file.filename)
        if not allowed_resume(filename):
            errors.append("Unsupported resume extension.")

        content_length = getattr(resume_file, "content_length", None)
        if content_length is not None and content_length > max_size:
            errors.append("Resume larger than the configured maximum size.")

    return {"valid": not errors, "errors": errors}
