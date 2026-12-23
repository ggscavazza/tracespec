from datetime import date

from lending.loans import due_date


def test_a_loan_lasts_three_weeks():
    assert due_date(date(2026, 3, 1)) == date(2026, 3, 22)
