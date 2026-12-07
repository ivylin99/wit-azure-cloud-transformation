"""Server-side validation for the registration form.

This is the authoritative check. Browser-side validation (static/js/main.js)
only improves the experience and can be bypassed, so every rule is enforced here.
"""

import re
import unicodedata
from dataclasses import dataclass, field

import content

NAME_MAX = 100
EMAIL_MAX = 254
EMAIL_LOCAL_MAX = 64
NAME_PUNCTUATION = set(" -'’.")

# Pragmatic email check: one @, an allowed local part, and a dotted domain whose
# labels are letters, digits or inner hyphens. International (IDN) domains are
# not accepted in this demo.
_LOCAL_RE = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$")
_DOMAIN_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_DOMAIN_RE = re.compile(rf"^{_DOMAIN_LABEL}(?:\.{_DOMAIN_LABEL})*\.[A-Za-z]{{2,63}}$")

FIELD_ORDER = ("first_name", "last_name", "email", "campus", "school", "program", "confirm")


@dataclass
class FormResult:
    values: dict[str, str] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def ordered_errors(self) -> list[tuple[str, str]]:
        return [(name, self.errors[name]) for name in FIELD_ORDER if name in self.errors]


def _clean_text(raw: str | None) -> str:
    """Normalize Unicode (NFC) and collapse runs of whitespace."""
    text = unicodedata.normalize("NFC", raw or "")
    return " ".join(text.split())


def _validate_name(value: str, label: str) -> str | None:
    if not value:
        return f"Enter your {label}."
    if len(value) > NAME_MAX:
        return f"{label.capitalize()} must be {NAME_MAX} characters or fewer."
    for char in value:
        category = unicodedata.category(char)
        if not (category.startswith("L") or category.startswith("M") or char in NAME_PUNCTUATION):
            return (
                f"{label.capitalize()} can only contain letters, spaces, hyphens, "
                "apostrophes and periods."
            )
    if not any(unicodedata.category(char).startswith("L") for char in value):
        return f"{label.capitalize()} must contain at least one letter."
    return None


def normalize_email(value: str) -> str:
    """Lower-case the domain only: the local part is case-sensitive by standard."""
    if value.count("@") != 1:
        return value
    local, domain = value.split("@")
    return f"{local}@{domain.lower()}"


def _validate_email(value: str) -> str | None:
    if not value:
        return "Enter your email address."
    if len(value) > EMAIL_MAX:
        return f"Email address must be {EMAIL_MAX} characters or fewer."
    if value.count("@") != 1:
        return "Enter an email address in the format name@example.com."
    local, domain = value.split("@")
    if len(local) > EMAIL_LOCAL_MAX or not _LOCAL_RE.match(local) or not _DOMAIN_RE.match(domain):
        return "Enter an email address in the format name@example.com."
    return None


def validate_registration(form) -> FormResult:
    """Validate a submitted form (any mapping with .get) and return cleaned values and errors."""
    result = FormResult()
    values = result.values
    errors = result.errors

    values["first_name"] = _clean_text(form.get("first_name"))
    values["last_name"] = _clean_text(form.get("last_name"))
    values["email"] = normalize_email(_clean_text(form.get("email")))
    values["campus"] = (form.get("campus") or "").strip()
    values["school"] = (form.get("school") or "").strip()
    values["program"] = (form.get("program") or "").strip()
    values["confirm"] = "yes" if form.get("confirm") == "yes" else ""

    for name, label in (("first_name", "first name"), ("last_name", "last name")):
        if message := _validate_name(values[name], label):
            errors[name] = message

    if message := _validate_email(values["email"]):
        errors["email"] = message

    if not values["campus"]:
        errors["campus"] = "Select a campus."
    elif values["campus"] not in content.CAMPUS_BY_CODE:
        errors["campus"] = "Select a campus from the list."

    school = values["school"]
    if not school:
        errors["school"] = "Select a school."
    elif school not in content.SCHOOL_BY_CODE:
        errors["school"] = "Select a school from the list."

    program = values["program"]
    if not program:
        errors["program"] = "Select a program."
    elif program not in content.PROGRAM_SCHOOL:
        errors["program"] = "Select a program from the list."
    elif "school" not in errors and content.PROGRAM_SCHOOL[program] != school:
        errors["program"] = (
            f"Select a program offered by the {content.school_label(school)}. "
            "The program you chose belongs to a different school."
        )

    if not values["confirm"]:
        errors["confirm"] = "Confirm that your information is accurate."

    return result
