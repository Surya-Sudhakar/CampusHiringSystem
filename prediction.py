from profile_scoring import calculate_readiness


def placement_readiness(student, companies=None):
    return calculate_readiness(student, companies or [])
