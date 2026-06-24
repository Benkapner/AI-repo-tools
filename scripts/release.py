#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Generic release script: bump version, write changelog entries, commit, tag, and create GitHub Release.

Usage:
    python release.py --entries entries.json
    python release.py --entries entries.json --dry-run
    python release.py --entries entries.json --create-github-release

The entries JSON file should contain:
{
    "bump_type": "minor",
    "entries": [
        {"section": "Added", "description": "New feature X"},
        {"section": "Fixed", "description": "Bug in Y"}
    ]
}

If no version file (pyproject.toml / package.json) is found, the script
creates a tag-only release starting from v0.1.0.

If CHANGELOG.md does not exist, it is left alone (not created).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

SUPPORTED_VERSION_FILES = ["pyproject.toml", "package.json"]


def detect_version_file(root: Path) -> Path | None:
    for name in SUPPORTED_VERSION_FILES:
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def read_version(version_file: Path) -> str:
    text = version_file.read_text()
    if version_file.name == "pyproject.toml":
        match = re.search(r'^version\s*=\s*"(.+?)"', text, re.MULTILINE)
    elif version_file.name == "package.json":
        match = re.search(r'"version"\s*:\s*"(.+?)"', text)
    else:
        match = None
    if not match:
        sys.exit(f"Could not find version in {version_file.name}")
    return match.group(1)


def write_version(version_file: Path, new_version: str, dry_run: bool) -> None:
    text = version_file.read_text()
    if version_file.name == "pyproject.toml":
        updated = re.sub(
            r'^(version\s*=\s*)"(.+?)"',
            rf'\g<1>"{new_version}"',
            text,
            count=1,
            flags=re.MULTILINE,
        )
    elif version_file.name == "package.json":
        updated = re.sub(
            r'("version"\s*:\s*)"(.+?)"',
            rf'\g<1>"{new_version}"',
            text,
            count=1,
        )
    else:
        sys.exit(f"Unsupported version file: {version_file.name}")

    if dry_run:
        print(f"  [dry-run] Would update {version_file.name} version to {new_version}")
        return
    version_file.write_text(updated)


def bump_version(current: str, bump_type: str) -> str:
    parts = [int(p) for p in current.split(".")]
    if len(parts) != 3:
        sys.exit(f"Version {current!r} is not semver (X.Y.Z)")

    if bump_type == "patch":
        parts[2] += 1
    elif bump_type == "minor":
        parts[1] += 1
        parts[2] = 0
    elif bump_type == "major":
        parts[0] += 1
        parts[1] = 0
        parts[2] = 0
    else:
        sys.exit(f"Unknown bump type: {bump_type!r}")
    return ".".join(str(p) for p in parts)


def get_latest_tag(root: Path) -> str | None:
    result = subprocess.run(
        ["git", "describe", "--tags", "--abbrev=0"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def update_changelog(
    changelog: Path,
    new_version: str,
    entries: list[dict[str, str]],
    dry_run: bool,
) -> bool:
    if not changelog.is_file():
        print("  No CHANGELOG.md found, skipping changelog update.")
        return False

    text = changelog.read_text()

    unreleased_match = re.search(r"^## \[Unreleased\]\s*$", text, re.MULTILINE)
    if not unreleased_match:
        print("  No [Unreleased] section found, creating one.")
        text = text.rstrip() + "\n\n## [Unreleased]\n"
        unreleased_match = re.search(r"^## \[Unreleased\]\s*$", text, re.MULTILINE)

    next_section = re.search(r"^## \[", text[unreleased_match.end() :], re.MULTILINE)

    if next_section:
        existing_content = text[unreleased_match.end() : unreleased_match.end() + next_section.start()].strip()
    else:
        existing_content = text[unreleased_match.end() :].strip()

    sections: dict[str, list[str]] = {}
    if existing_content:
        current_section = None
        for line in existing_content.split("\n"):
            section_match = re.match(r"^### (\w+)", line)
            if section_match:
                current_section = section_match.group(1)
                if current_section not in sections:
                    sections[current_section] = []
            elif current_section and line.strip().startswith("- "):
                sections[current_section].append(line.strip())

    for entry in entries:
        section = entry["section"]
        desc = entry["description"]
        line = f"- {desc}"
        if section not in sections:
            sections[section] = []
        if line not in sections[section]:
            sections[section].append(line)

    if not sections:
        print("  No changelog entries to write.")
        return False

    section_order = ["Added", "Changed", "Fixed", "Removed"]
    ordered_sections = [s for s in section_order if s in sections]
    ordered_sections += [s for s in sections if s not in section_order]

    entries_text = ""
    for section in ordered_sections:
        entries_text += f"\n### {section}\n"
        for line in sections[section]:
            entries_text += f"{line}\n"

    today = date.today().isoformat()
    new_header = f"## [{new_version}] - {today}"
    replacement = f"## [Unreleased]\n\n{new_header}\n{entries_text}"

    if next_section:
        updated = text[: unreleased_match.start()] + replacement + "\n" + text[unreleased_match.end() + next_section.start() :]
    else:
        updated = text[: unreleased_match.start()] + replacement + "\n"

    if dry_run:
        print(f"  [dry-run] Would write changelog entries under [{new_version}] - {today}")
        for section in ordered_sections:
            print(f"    ### {section}")
            for line in sections[section]:
                print(f"      {line}")
        return True

    changelog.write_text(updated)
    return True


def format_release_notes(entries: list[dict[str, str]]) -> str:
    sections: dict[str, list[str]] = {}
    for entry in entries:
        section = entry["section"]
        sections.setdefault(section, []).append(entry["description"])

    section_order = ["Added", "Changed", "Fixed", "Removed"]
    ordered = [s for s in section_order if s in sections]
    ordered += [s for s in sections if s not in section_order]

    lines = []
    for section in ordered:
        lines.append(f"### {section}")
        for desc in sections[section]:
            lines.append(f"- {desc}")
        lines.append("")
    return "\n".join(lines)


def git_commit_and_tag(
    root: Path,
    version_file: Path | None,
    changelog: Path,
    new_version: str,
    changelog_updated: bool,
    dry_run: bool,
) -> None:
    tag = f"v{new_version}"
    msg = f"release: {tag}"

    if dry_run:
        print(f"  [dry-run] Would commit with message: {msg!r}")
        print(f"  [dry-run] Would create tag: {tag}")
        return

    files_to_add = []
    if version_file and version_file.is_file():
        files_to_add.append(str(version_file))
    if changelog_updated and changelog.is_file():
        files_to_add.append(str(changelog))

    if files_to_add:
        subprocess.run(
            ["git", "add"] + files_to_add,
            cwd=root,
            check=True,
        )
        subprocess.run(
            ["git", "commit", "-m", msg],
            cwd=root,
            check=True,
        )

    subprocess.run(
        ["git", "tag", "-a", tag, "-m", msg],
        cwd=root,
        check=True,
    )
    print(f"\n  Tagged {tag}.")


def create_github_release(
    root: Path,
    tag: str,
    release_notes: str,
    dry_run: bool,
) -> None:
    if dry_run:
        print(f"  [dry-run] Would create GitHub Release for {tag}")
        return

    subprocess.run(
        ["gh", "release", "create", tag, "--title", tag, "--notes", release_notes],
        cwd=root,
        check=True,
    )
    print(f"  Created GitHub Release: {tag}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic release: bump version, write changelog, commit, tag.")
    parser.add_argument("--bump", choices=["patch", "minor", "major"], help="Bump type. Overrides entries JSON.")
    parser.add_argument("--entries", required=True, help="Path to JSON file with changelog entries.")
    parser.add_argument("--root", default=".", help="Repository root directory.")
    parser.add_argument("--dry-run", action="store_true", help="Preview without changing files.")
    parser.add_argument("--no-commit", action="store_true", help="Update files but skip git.")
    parser.add_argument("--create-github-release", action="store_true", help="Create a GitHub Release after tagging.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    entries_data = json.loads(Path(args.entries).read_text())

    bump_type = args.bump or entries_data.get("bump_type")
    if not bump_type:
        sys.exit("No bump type provided. Use --bump or include bump_type in entries JSON.")

    entries = entries_data.get("entries", [])

    version_file = detect_version_file(root)

    if version_file:
        current = read_version(version_file)
        new_version = bump_version(current, bump_type)
        print(f"Release: {current} -> {new_version} ({version_file.name})")
    else:
        latest_tag = get_latest_tag(root)
        if latest_tag:
            current = latest_tag.lstrip("v")
            new_version = bump_version(current, bump_type)
        else:
            current = "0.0.0"
            new_version = bump_version(current, bump_type)
        print(f"Release: {current} -> {new_version} (tag-only, no version file)")

    print()

    if version_file:
        print("1. Updating version...")
        write_version(version_file, new_version, args.dry_run)
    else:
        print("1. No version file found, skipping version bump.")

    print("2. Updating changelog...")
    changelog = root / "CHANGELOG.md"
    changelog_updated = update_changelog(changelog, new_version, entries, args.dry_run)

    if not args.no_commit:
        print("3. Committing and tagging...")
        git_commit_and_tag(root, version_file, changelog, new_version, changelog_updated, args.dry_run)
    else:
        print("3. Skipping git commit/tag (--no-commit).")

    if args.create_github_release:
        print("4. Creating GitHub Release...")
        tag = f"v{new_version}"
        release_notes = format_release_notes(entries)
        create_github_release(root, tag, release_notes, args.dry_run)

    print("\nDone.")


if __name__ == "__main__":
    main()
