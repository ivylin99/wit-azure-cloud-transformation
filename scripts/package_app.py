"""Build and verify the deployment package of each web app.

Each Azure Web App receives only its own folder. This script copies the files an
app needs at runtime into an output folder (optionally also a .zip), then checks
the result:

  - required files are present (app.py, requirements.txt, templates, static assets)
  - the shared design-system files are identical to design-system/
  - nothing that must not be deployed slipped in (tests, local databases,
    instance/, environment files, keys, caches, virtual environments)

    python scripts/package_app.py --output build                 # both apps
    python scripts/package_app.py registration-app --output build --zip

Only the standard library is used. Nothing is uploaded anywhere.
"""

import argparse
import fnmatch
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ("information-app", "registration-app")
DESIGN_FILES = ("tokens.css", "components.css")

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


def verify(app: str, package: Path) -> list[str]:
    """Return a list of problems with a built package (empty when it is valid)."""
    problems = []
    files = {path.relative_to(package).as_posix() for path in package.rglob("*") if path.is_file()}
    for required in REQUIRED_FILES:
        if required not in files:
            problems.append(f"missing required file: {required}")
    for name in DESIGN_FILES:
        copy = package / "static" / "css" / name
        if copy.is_file() and copy.read_bytes() != (ROOT / "design-system" / name).read_bytes():
            problems.append(f"static/css/{name} differs from design-system/{name}")
    for path in sorted(files):
        name = path.rsplit("/", 1)[-1]
        if any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(name, p) for p in FORBIDDEN_PATTERNS):
            problems.append(f"must not be deployed: {path}")
    return problems


def write_zip(package: Path) -> Path:
    archive = package.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(package.rglob("*")):
            if path.is_file():
                # The app folder's contents sit at the zip root: that is the
                # Web App's deployment root (app.py and requirements.txt at the top).
                bundle.write(path, path.relative_to(package).as_posix())
    return archive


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
            print(f"  zip: {write_zip(package)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
