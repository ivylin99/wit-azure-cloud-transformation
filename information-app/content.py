"""Site content for the WIT informational website.

Content lives here, separate from routing (app.py) and presentation
(templates/). WIT is a fictional institution: everything below is limited
to facts given in the project scenario (campus locations, school names,
the cloud transformation goals). Example program areas are explicitly
marked as demonstration content in the templates.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Campus:
    slug: str
    name: str
    role: str
    description: str


@dataclass(frozen=True)
class School:
    slug: str
    name: str
    icon: str
    description: str
    example_areas: tuple[str, ...]


@dataclass(frozen=True)
class NavItem:
    label: str
    anchor: str


INSTITUTION_NAME = "Western Institute of Technology"
INSTITUTION_SHORT = "WIT"

NAV_ITEMS = (
    NavItem("Home", "home"),
    NavItem("About", "about"),
    NavItem("Campuses", "campuses"),
    NavItem("Schools", "schools"),
    NavItem("Registration", "register"),
)

CAMPUSES = (
    Campus(
        slug="calgary",
        name="Calgary",
        role="Main campus",
        description="WIT's main campus and the centre of the college's operations.",
    ),
    Campus(
        slug="edmonton",
        name="Edmonton",
        role="Branch campus",
        description="A branch campus serving students in the Edmonton area.",
    ),
    Campus(
        slug="lethbridge",
        name="Lethbridge",
        role="Branch campus",
        description="A branch campus serving students in southern Alberta.",
    ),
)

SCHOOLS = (
    School(
        slug="it",
        name="School of IT",
        icon="monitor",
        description="Technical education in computing, networks and digital systems.",
        example_areas=("Cloud computing", "Networking", "Software development"),
    ),
    School(
        slug="business",
        name="School of Business",
        icon="briefcase",
        description="Practical preparation for careers in organizations and enterprise.",
        example_areas=("Accounting", "Marketing", "Management"),
    ),
    School(
        slug="health",
        name="School of Health",
        icon="health",
        description="Applied learning for careers that support community health and care.",
        example_areas=("Health administration", "Patient care", "Lab sciences"),
    ),
    School(
        slug="hospitality",
        name="School of Hospitality",
        icon="hospitality",
        description="Hands-on training for the hospitality, food and tourism sectors.",
        example_areas=("Culinary arts", "Hotel operations", "Tourism"),
    ),
)
