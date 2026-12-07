"""Registration business logic: reference generation and saving a registration."""

import secrets
from dataclasses import dataclass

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


@dataclass(frozen=True)
class SaveResult:
    reference: str
    created: bool  # False: this form had already been saved; reference is the original


def generate_reference() -> str:
    """Return a random reference such as WIT-7KQ3M9XA (31^8 ≈ 8.5 × 10^11 possibilities)."""
    body = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LENGTH))
    return REFERENCE_PREFIX + body


def create_registration(
    session_factory: sessionmaker,
    values: dict[str, str],
    submission_key: str,
    reference_factory=generate_reference,
) -> SaveResult:
    """Store a validated registration once per submission key.

    Each attempt runs in its own transaction: `session_factory.begin()` commits
    when the block ends and rolls back if anything inside raises. Both the
    reference and the submission key have UNIQUE constraints, so the database
    rejects a second row with either (IntegrityError) and nothing is stored.

    After a rejection, a committed row with the same submission key means this
    form was already saved, possibly by a copy of the request that arrived at the
    same moment: its reference is returned with created=False. Otherwise the
    random reference collided (or another constraint failed): a new reference is
    tried, and after MAX_REFERENCE_ATTEMPTS the save fails. Any other database
    error is raised to the caller unchanged; it is never reported as a success.
    """
    data = {name: values[name] for name in REGISTRATION_FIELDS}
    for _ in range(MAX_REFERENCE_ATTEMPTS):
        reference = reference_factory()
        try:
            with session_factory.begin() as session:
                session.add(
                    Registration(reference=reference, submission_key=submission_key, **data)
                )
        except IntegrityError:
            original = find_reference_by_submission_key(session_factory, submission_key)
            if original is not None:
                return SaveResult(original, created=False)
            continue  # rolled back: try a new reference
        return SaveResult(reference, created=True)
    raise RegistrationSaveError("Could not store the registration.")


def find_reference_by_submission_key(session_factory: sessionmaker, key: str) -> str | None:
    with session_factory() as session:
        return session.scalar(
            select(Registration.reference).where(Registration.submission_key == key)
        )


def find_registration(session_factory: sessionmaker, reference: str) -> Registration | None:
    with session_factory() as session:
        return session.scalars(
            select(Registration).where(Registration.reference == reference)
        ).one_or_none()
