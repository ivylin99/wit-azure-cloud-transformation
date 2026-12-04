"""Registration business logic: reference generation and saving a registration."""

import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from models import Registration

# No 0/O or 1/I/L, so references are easy to read aloud and type.
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REFERENCE_PREFIX = "WIT-"
REFERENCE_LENGTH = 8
MAX_REFERENCE_ATTEMPTS = 5

REGISTRATION_FIELDS = ("first_name", "last_name", "email", "campus", "school", "program")


class RegistrationSaveError(Exception):
    """The registration could not be stored (no record was committed)."""


def generate_reference() -> str:
    """Return a random reference such as WIT-7KQ3M9XA (31^8 ≈ 8.5 × 10^11 possibilities)."""
    body = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LENGTH))
    return REFERENCE_PREFIX + body


def create_registration(
    session_factory: sessionmaker,
    values: dict[str, str],
    reference_factory=generate_reference,
) -> str:
    """Store a validated registration and return its reference.

    Each attempt runs in its own transaction: `session_factory.begin()` commits
    when the block ends and rolls back if anything inside raises. The reference
    column has a UNIQUE constraint; if a randomly generated reference already
    exists, the database rejects it (IntegrityError), the transaction is rolled
    back and a new reference is tried. The function returns only after a
    successful commit.
    """
    data = {name: values[name] for name in REGISTRATION_FIELDS}
    for _ in range(MAX_REFERENCE_ATTEMPTS):
        reference = reference_factory()
        try:
            with session_factory.begin() as session:
                session.add(Registration(reference=reference, **data))
        except IntegrityError:
            continue  # reference collision: rolled back, try a new reference
        return reference
    raise RegistrationSaveError("Could not allocate a unique registration reference.")


def find_registration(session_factory: sessionmaker, reference: str) -> Registration | None:
    with session_factory() as session:
        return session.scalars(
            select(Registration).where(Registration.reference == reference)
        ).one_or_none()
