"""Build and verify the deployment package of each web app.

Each Azure Web App receives only its own folder. This script copies the files an
app needs at runtime into an output folder and, with --zip, writes the ZIP archive
that is deployed to App Service (build/wit-information.zip, build/wit-registration.zip),
then checks the result:

  - required files are present (app.py, requirements.txt, templates, static assets)
  - the shared design-system files are identical to design-system/
  - nothing that must not be deployed slipped in (tests, local databases,
    instance/, environment files, keys, caches, virtual environments)

    python scripts/package_app.py --output build --zip           # both apps
    python scripts/package_app.py registration-app --output build --zip

The archives are reproducible: entries are sorted and carry a fixed timestamp, so the
same source files always give the same SHA-256 hash. The app's files sit at the root
of the archive (no parent folder), as App Service expects.

Only the standard library is used. Nothing is uploaded anywhere.
"""

import argparse
import fnmatch
import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ("information-app", "registration-app")
DESIGN_FILES = ("tokens.css", "components.css")
ZIP_NAMES = {"information-app": "wit-information.zip", "registration-app": "wit-registration.zip"}
# Fixed entry time and permissions make the archive reproducible.
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
ZIP_FILE_MODE = 0o644

# What a deployment package contains: top-level Python modules, the dependency
# list, templates and static assets. Everything else is left out.
INCLUDE_DIRS = ("templates", "static")
INCLUDE_TOP_LEVEL = ("*.py", "requirements.txt")

# Never deployed, even if found inside an included folder.
EXCLUDED_NAMES = {"conftest.py", ".DS_Store", "Thumbs.db", "__pycache__", ".gitkeep"}
FORBIDDEN_PATTERNS = (
    "tests/*",
    "instance/*",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.pfx",
    "*.pyc",
    "*.log",
    "*.zip",
    "*.backup-*",
    "__pycache__/*",
    ".venv/*",
    ".git/*",
    "conftest.py",
)
REQUIRED_FILES = (
    "app.py",
    "requirements.txt",
    "templates/base.html",
    "static/css/tokens.css",
    "static/css/components.css",
    "static/css/style.css",
    "static/js/main.js",
    "static/images/favicon.svg",
)


def package_files(app: str) -> list[Path]:
    """Relative paths of every file that belongs in the app's package."""
    source = ROOT / app
    files = [
        path.relative_to(source)
        for pattern in INCLUDE_TOP_LEVEL
        for path in source.glob(pattern)
        if path.is_file() and path.name not in EXCLUDED_NAMES
    ]
    for folder in INCLUDE_DIRS:
        for path in (source / folder).rglob("*"):
            relative = path.relative_to(source)
            if path.is_file() and not EXCLUDED_NAMES.intersection(relative.parts):
                files.append(relative)
    return sorted(files)


def build(app: str, output: Path) -> Path:
    destination = output / app
    if destination.exists():
        shutil.rmtree(destination)
    for relative in package_files(app):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / app / relative, target)
    return destination


def check_files(files: dict[str, bytes]) -> list[str]:
    """Problems with a set of package files, given as {relative path: content}."""
    problems = []
    for required in REQUIRED_FILES:
        if required not in files:
            problems.append(f"missing required file: {required}")
    for name in DESIGN_FILES:
        copy = files.get(f"static/css/{name}")
        if copy is not None and copy != (ROOT / "design-system" / name).read_bytes():
            problems.append(f"static/css/{name} differs from design-system/{name}")
    for path in sorted(files):
        name = path.rsplit("/", 1)[-1]
        if any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(name, p) for p in FORBIDDEN_PATTERNS):
            problems.append(f"must not be deployed: {path}")
    return problems


def package_contents(package: Path) -> dict[str, bytes]:
    return {
        path.relative_to(package).as_posix(): path.read_bytes()
        for path in package.rglob("*")
        if path.is_file()
    }


def verify(app: str, package: Path) -> list[str]:
    """Return a list of problems with a built package (empty when it is valid)."""
    return check_files(package_contents(package))


def write_zip(app: str, package: Path, output: Path) -> Path:
    """Write the deployment archive: the package's files at the archive root."""
    archive = output / ZIP_NAMES[app]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in sorted(package_contents(package).items()):
            entry = zipfile.ZipInfo(name, date_time=ZIP_TIMESTAMP)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = ZIP_FILE_MODE << 16
            bundle.writestr(entry, content)
    return archive


def verify_zip(app: str, archive: Path, package: Path) -> list[str]:
    """Check the archive itself: same files as the package, at the root, nothing extra."""
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            return [f"corrupt archive: {archive.name}"]
        files = {info.filename: bundle.read(info) for info in bundle.infolist()}
    problems = check_files(files)
    nested = sorted(name for name in files if name.startswith(f"{app}/"))
    if nested:
        problems.append(f"files inside a parent folder instead of the root: {nested[0]}")
    if files != package_contents(package):
        problems.append("archive contents differ from the package folder")
    return problems


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and verify app deployment packages.")
    parser.add_argument("apps", nargs="*", metavar="APP", help=f"one of {APPS}; default: both")
    parser.add_argument("--output", type=Path, required=True, help="folder for the packages")
    parser.add_argument("--zip", action="store_true", help="also write <app>.zip")
    args = parser.parse_args(argv)
    unknown = sorted(set(args.apps) - set(APPS))
    if unknown:
        parser.error(f"unknown app(s): {', '.join(unknown)}")

    failed = False
    for app in args.apps or APPS:
        package = build(app, args.output)
        problems = verify(app, package)
        count = sum(1 for path in package.rglob("*") if path.is_file())
        if problems:
            failed = True
            print(f"{app}: FAILED ({count} files)")
            for problem in problems:
                print(f"  - {problem}")
            continue
        size_kb = sum(p.stat().st_size for p in package.rglob("*") if p.is_file()) / 1024
        print(f"{app}: OK ({count} files, {size_kb:.0f} KB) -> {package}")
        if args.zip:
            archive = write_zip(app, package, args.output)
            zip_problems = verify_zip(app, archive, package)
            if zip_problems:
                failed = True
                print(f"  zip: FAILED {archive}")
                for problem in zip_problems:
                    print(f"    - {problem}")
                continue
            print(f"  zip: {archive} ({archive.stat().st_size / 1024:.0f} KB)")
            print(f"  sha256: {sha256(archive)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
