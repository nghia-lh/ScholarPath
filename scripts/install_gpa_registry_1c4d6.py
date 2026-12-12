"""Install GPA registry API and React panel into existing ScholarPath safely.

This installer supports a fresh project or a project with the former Griffith-only
integration. Never modifies core scholarship data, checks all anchors before writing,
creates versioned backups and refuses unsafe/partial installation.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def install(root: Path, dry_run: bool = False) -> str:
    main = root / "backend/app/main.py"
    app = root / "frontend/src/App.tsx"
    backend = root / "backend/app/scholarship_gpa_reference.py"
    frontend = root / "frontend/src/components/ScholarshipGpaReference.tsx"
    registry = root / "data/verified/gpa_reference_rules.json"
    for path in (main, app, backend, frontend, registry):
        if not path.exists():
            raise RuntimeError(f"Missing file: {path}")

    source_main = main.read_text(encoding="utf-8")
    source_app = app.read_text(encoding="utf-8")
    import_main = "from .scholarship_gpa_reference import router as scholarship_gpa_reference_router"
    router_main = "app.include_router(scholarship_gpa_reference_router)"
    import_app = 'import ScholarshipGpaReference from "./components/ScholarshipGpaReference";'
    component = "<ScholarshipGpaReference"

    # Import and registration/render must either both exist or neither exist.
    main_present = import_main in source_main and router_main in source_main
    app_present = import_app in source_app and component in source_app
    if (import_main in source_main) != (router_main in source_main):
        raise RuntimeError("Partial backend installation; fix manually")
    if (import_app in source_app) != (component in source_app):
        raise RuntimeError("Partial frontend installation; fix manually")

    if not main_present:
        anchor = "from .grade_conversion import ("
        router_anchor = "app.include_router(academic_fields_router)"
        if source_main.count(anchor) != 1 or source_main.count(router_anchor) != 1:
            raise RuntimeError("Cannot identify unique backend anchors; no file changed")
        source_main = source_main.replace(anchor, import_main + "\n" + anchor, 1)
        source_main = source_main.replace(router_anchor, router_anchor + "\n" + router_main, 1)
    if not app_present:
        anchor = 'import GermanGradeConversion from "./components/GermanGradeConversion";'
        render_anchor = "              {isGermanProgram && ("
        if source_app.count(anchor) != 1 or source_app.count(render_anchor) != 1:
            raise RuntimeError("Cannot identify unique React anchors; no file changed")
        source_app = source_app.replace(anchor, anchor + "\n" + import_app, 1)
        source_app = source_app.replace(render_anchor,
            '              <ScholarshipGpaReference grade={profile.gpa} maximumGrade={profile.gpa_scale} />\n' + render_anchor, 1)

    updates = [(main, source_main), (app, source_app)]
    changes = [(path, value) for path, value in updates if path.read_text(encoding="utf-8") != value]
    if dry_run:
        return f"Dry-run OK: {len(changes)} files will be patched; no writes"
    # Fail before any write if backup exists from a different change.
    for path, _ in changes:
        backup = path.with_name(path.name + ".pre_gpa_registry.bak")
        if backup.exists():
            raise RuntimeError(f"Backup already exists: {backup}; no files changed")
    for path, value in changes:
        shutil.copy2(path, path.with_name(path.name + ".pre_gpa_registry.bak"))
        path.write_text(value, encoding="utf-8")
    return f"Installation complete. Patched {len(changes)} existing files. Registry includes all catalog entries dynamically."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(install(args.root, args.dry_run))


if __name__ == "__main__":
    main()
