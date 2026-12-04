"""Registration options: the server-side allowlists for campus, school and program.

The form, the validator and the templates all read from these tuples, so an
option that is not listed here can never be accepted. Codes (not labels) are
stored in the database so labels can change without touching stored records.

Campuses and schools come from the project scenario. Programs reuse the example
program areas shown on the informational website and are DEMONSTRATION CONTENT:
WIT is fictional, and no campus-specific availability is implied.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    code: str
    label: str


@dataclass(frozen=True)
class School:
    code: str
    label: str
    programs: tuple[Option, ...]


INSTITUTION_NAME = "Western Institute of Technology"
INSTITUTION_SHORT = "WIT"

CAMPUSES = (
    Option("calgary", "Calgary (main campus)"),
    Option("edmonton", "Edmonton (branch campus)"),
    Option("lethbridge", "Lethbridge (branch campus)"),
)

SCHOOLS = (
    School(
        "it",
        "School of IT",
        (
            Option("cloud-computing", "Cloud computing"),
            Option("networking", "Networking"),
            Option("software-development", "Software development"),
        ),
    ),
    School(
        "business",
        "School of Business",
        (
            Option("accounting", "Accounting"),
            Option("marketing", "Marketing"),
            Option("management", "Management"),
        ),
    ),
    School(
        "health",
        "School of Health",
        (
            Option("health-administration", "Health administration"),
            Option("patient-care", "Patient care"),
            Option("lab-sciences", "Lab sciences"),
        ),
    ),
    School(
        "hospitality",
        "School of Hospitality",
        (
            Option("culinary-arts", "Culinary arts"),
            Option("hotel-operations", "Hotel operations"),
            Option("tourism", "Tourism"),
        ),
    ),
)

CAMPUS_BY_CODE = {campus.code: campus for campus in CAMPUSES}
SCHOOL_BY_CODE = {school.code: school for school in SCHOOLS}
# Program codes are unique across schools, so each maps to exactly one school.
PROGRAM_SCHOOL = {program.code: school.code for school in SCHOOLS for program in school.programs}
PROGRAM_BY_CODE = {program.code: program for school in SCHOOLS for program in school.programs}


def campus_label(code: str) -> str:
    return CAMPUS_BY_CODE[code].label if code in CAMPUS_BY_CODE else code


def school_label(code: str) -> str:
    return SCHOOL_BY_CODE[code].label if code in SCHOOL_BY_CODE else code


def program_label(code: str) -> str:
    return PROGRAM_BY_CODE[code].label if code in PROGRAM_BY_CODE else code
