def test_primary_navigation_items_in_order(page):
    assert page.nav_links == ["#home", "#about", "#campuses", "#schools", "#register"]


def test_navigation_labels(home):
    for label in ("Home", "About", "Campuses", "Schools", "Registration"):
        assert f">{label}</a>" in home


def test_every_in_page_link_has_a_target(page):
    anchors = {link["href"][1:] for link in page.links if link.get("href", "").startswith("#")}
    missing = anchors - page.ids
    assert not missing, f"Links point to missing ids: {missing}"


def test_mobile_toggle_is_accessible(home):
    assert 'aria-controls="primary-navigation"' in home
    assert 'aria-expanded="false"' in home
    assert 'id="primary-navigation"' in home


def test_skip_link_targets_main(home):
    assert 'class="skip-link" href="#main"' in home
    assert '<main id="main"' in home
