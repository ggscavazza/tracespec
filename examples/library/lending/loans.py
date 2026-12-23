from datetime import timedelta

LOAN_DAYS = 21


def due_date(borrowed):
    return borrowed + timedelta(days=LOAN_DAYS)
