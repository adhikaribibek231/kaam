from app.domains.bookings.status import ALLOWED_TRANSITIONS, can_transition, next_statuses
from app.domains.bookings.status import BookingStatus as S


def test_happy_path_transitions():
    assert can_transition(S.PENDING, S.CONFIRMED)
    assert can_transition(S.CONFIRMED, S.IN_PROGRESS)
    assert can_transition(S.IN_PROGRESS, S.COMPLETED)


def test_invalid_and_terminal_transitions():
    assert not can_transition(S.PENDING, S.COMPLETED)
    assert not can_transition(S.COMPLETED, S.PENDING)
    assert not can_transition(S.IN_PROGRESS, S.CANCELLED)
    assert ALLOWED_TRANSITIONS[S.CANCELLED] == frozenset()
    assert next_statuses(S.PENDING) == [S.CONFIRMED, S.CANCELLED]
