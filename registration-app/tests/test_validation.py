import pytest

from forms import validate_registration

VALID = {
    "first_name": "Avery",
    "last_name": "Testcase",
    "email": "avery.testcase@example.com",
    "campus": "edmonton",
    "school": "business",
    "program": "marketing",
    "confirm": "yes",
}


def validate(**overrides):
    return validate_registration({**VALID, **overrides})


def test_valid_form_has_no_errors():
    result = validate()
    assert result.is_valid
    assert result.values["program"] == "marketing"


@pytest.mark.parametrize(
    "name",
    [
        "José",
        "O'Brien",
        "D’Angelo",
        "Anne-Marie",
        "Nguyễn Thị Minh",
        "李华",
        "Mary Jane",
        "St. John",
    ],
)
def test_realistic_names_are_accepted(name):
    assert validate(first_name=name, last_name=name).is_valid


def test_whitespace_is_collapsed_and_trimmed():
    result = validate(first_name="  Mary    Jane  ")
    assert result.values["first_name"] == "Mary Jane"


def test_unicode_is_normalized_to_nfc():
    decomposed = "José"  # e + combining acute accent
    assert validate(first_name=decomposed).values["first_name"] == "José"


REQUIRED = ["first_name", "last_name", "email", "campus", "school", "program"]


@pytest.mark.parametrize("field", REQUIRED)
def test_missing_required_fields_are_rejected(field):
    result = validate(**{field: ""})
    assert field in result.errors


def test_missing_confirmation_is_rejected():
    assert "confirm" in validate(confirm="").errors
    assert "confirm" in validate(confirm="on").errors


@pytest.mark.parametrize("name", ["R2D2", "<b>", "Avery_1", "@@@", "---", "'"])
def test_invalid_names_are_rejected(name):
    assert "first_name" in validate(first_name=name).errors


def test_name_length_limit():
    assert validate(first_name="A" * 100).is_valid
    assert "first_name" in validate(first_name="A" * 101).errors


@pytest.mark.parametrize(
    "email",
    ["avery@example.com", "first.last+tag@sub.example.ca", "a_b-c@example-domain.org"],
)
def test_valid_emails(email):
    assert validate(email=email).is_valid


@pytest.mark.parametrize(
    "email",
    [
        "avery",
        "avery@",
        "@example.com",
        "avery@example",
        "avery@@example.com",
        "avery @example.com",
        "avery@exa_mple.com",
        ".avery@example.com",
        "av..ery@example.com",
        "avery@-example.com",
        "a" * 65 + "@example.com",
        "a@" + "b" * 250 + ".com",
    ],
)
def test_invalid_emails_are_rejected(email):
    assert "email" in validate(email=email).errors


def test_email_domain_is_lowercased_but_local_part_kept():
    assert validate(email="Avery.T@Example.COM").values["email"] == "Avery.T@example.com"


def test_invalid_campus_is_rejected():
    assert validate(campus="vancouver").errors["campus"] == "Select a campus from the list."


def test_invalid_school_is_rejected():
    assert validate(school="school-of-magic").errors["school"] == "Select a school from the list."


def test_invalid_program_is_rejected():
    assert validate(program="astrophysics").errors["program"] == "Select a program from the list."


def test_school_and_program_mismatch_is_rejected():
    result = validate(school="health", program="cloud-computing")
    assert "different school" in result.errors["program"]
    assert "School of Health" in result.errors["program"]


def test_errors_are_reported_in_form_order():
    result = validate_registration({})
    names = [name for name, _ in result.ordered_errors()]
    expected = ["first_name", "last_name", "email", "campus", "school", "program", "confirm"]
    assert names == expected
