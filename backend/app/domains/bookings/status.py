"""Booking lifecycle rules, kept free of DB/HTTP concerns so they're trivial to test.

    PENDING ──► CONFIRMED ──► IN_PROGRESS ──► COMPLETED
       │            │
       └────────────┴──────► CANCELLED

COMPLETED and CANCELLED are terminal: reopening needs an explicit admin process
that does not exist in this system.
"""

import enum


class BookingStatus(enum.StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


S = BookingStatus

ALLOWED_TRANSITIONS: dict[S, frozenset[S]] = {
    S.PENDING: frozenset({S.CONFIRMED, S.CANCELLED}),
    S.CONFIRMED: frozenset({S.IN_PROGRESS, S.CANCELLED}),
    S.IN_PROGRESS: frozenset({S.COMPLETED}),
    S.COMPLETED: frozenset(),
    S.CANCELLED: frozenset(),
}

# Statuses that occupy a slot's capacity.
ACTIVE_STATUSES = frozenset({S.PENDING, S.CONFIRMED, S.IN_PROGRESS})

# Statuses a customer may cancel from.
CUSTOMER_CANCELLABLE = frozenset({S.PENDING, S.CONFIRMED})


def can_transition(current: S, target: S) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


def next_statuses(current: S) -> list[S]:
    order = list(S)
    return sorted(ALLOWED_TRANSITIONS[current], key=order.index)
