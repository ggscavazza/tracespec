from datetime import date, timedelta

from lending.fees import late_fee

DUE = date(2026, 3, 1)


def test_AC1_three_days_late_costs_60_cents():
    assert late_fee(DUE, date(2026, 3, 4)) == 60


def test_AC2_the_fee_stops_at_five_euros():
    assert [late_fee(DUE, DUE + timedelta(days=n)) for n in (25, 26, 40)] == [500, 500, 500]


def test_AC3_the_due_date_itself_is_free():
    assert late_fee(DUE, DUE) == 0


def test_AC3_a_book_that_comes_back_early_is_free():
    assert late_fee(DUE, DUE - timedelta(days=5)) == 0
