"""scripts/package_app.py: each app's deployment package is complete and clean."""

import zipfile

import pytest

import package_app


@pytest.mark.parametrize("app", package_app.APPS)
def test_package_contains_runtime_files_only(app, tmp_path):
    package = package_app.build(app, tmp_path)
    assert package_app.verify(app, package) == []
    files = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
    assert set(package_app.REQUIRED_FILES) <= files
    assert not any(f.startswith(("tests/", "instance/")) for f in files)
    assert not any(f.endswith((".db", ".pyc")) or "conftest" in f for f in files)


def test_registration_package_has_all_modules(tmp_path):
    package = package_app.build("registration-app", tmp_path)
    modules = {p.name for p in package.glob("*.py")}
    expected = {"app.py", "config.py", "content.py", "database.py", "forms.py", "models.py"}
    assert expected | {"security.py", "services.py"} <= modules


def test_verify_reports_forbidden_and_stale_files(tmp_path):
    package = package_app.build("information-app", tmp_path)
    (package / ".env").write_text("SECRET_KEY=not-a-real-secret\n")
    (package / "instance").mkdir()
    (package / "instance" / "registrations.db").write_bytes(b"")
    (package / "static" / "css" / "tokens.css").write_text("/* stale */")
    (package / "requirements.txt").unlink()
    problems = "\n".join(package_app.verify("information-app", package))
    assert "must not be deployed: .env" in problems
    assert "must not be deployed: instance/registrations.db" in problems
    assert "tokens.css differs from design-system/tokens.css" in problems
    assert "missing required file: requirements.txt" in problems


def test_zip_has_app_files_at_its_root(tmp_path):
    package = package_app.build("information-app", tmp_path)
    with zipfile.ZipFile(package_app.write_zip(package)) as bundle:
        names = bundle.namelist()
    assert "app.py" in names and "requirements.txt" in names
    assert not any(name.startswith("information-app/") for name in names)


def test_cli_builds_both_apps(tmp_path, capsys):
    assert package_app.main(["--output", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "information-app: OK" in output and "registration-app: OK" in output


def test_cli_rejects_unknown_app(tmp_path):
    with pytest.raises(SystemExit):
        package_app.main(["unknown-app", "--output", str(tmp_path)])
