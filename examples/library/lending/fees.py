CENTS_PER_DAY = 20
MAX_FEE = 500


def late_fee(due, returned):
    days_late = max((returned - due).days, 0)
    return min(days_late * CENTS_PER_DAY, MAX_FEE)
