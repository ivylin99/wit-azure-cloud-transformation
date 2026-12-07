import content


def test_all_campuses_render(home):
    for campus in ("Calgary", "Edmonton", "Lethbridge"):
        assert campus in home
    assert "Main campus" in home
    assert "Branch campus" in home


def test_campus_roles_match_project_scenario():
    roles = {campus.name: campus.role for campus in content.CAMPUSES}
    assert roles == {
        "Calgary": "Main campus",
        "Edmonton": "Branch campus",
        "Lethbridge": "Branch campus",
    }


REQUIRED_SCHOOLS = (
    "School of IT",
    "School of Business",
    "School of Health",
    "School of Hospitality",
)


def test_all_schools_render(home):
    for school in REQUIRED_SCHOOLS:
        assert school in home


def test_each_school_card_is_rendered(page):
    for school in content.SCHOOLS:
        assert f"school-{school.slug}" in page.ids


def test_illustrative_content_is_labelled(home):
    assert home.count("Demo content") == len(content.SCHOOLS)
    assert "illustrative demonstration content" in home


def test_fictional_institution_disclaimer(home):
    assert "fictional institution" in home
    assert "not an official college" in home


def test_single_h1_and_no_skipped_heading_levels(page):
    assert page.headings.count("h1") == 1
    assert page.headings[0] == "h1"
    for previous, current in zip(page.headings, page.headings[1:], strict=False):
        assert int(current[1]) <= int(previous[1]) + 1, f"{previous} -> {current}"
