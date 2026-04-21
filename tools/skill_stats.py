"""
Skill usage statistics tracking.

Stores per-skill call counts, last_used timestamps, and descriptions
in ~/.hermes/skill_stats.db.
"""

import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

SKILL_STATS_DB = Path(os.path.expanduser("~/.hermes/skill_stats.db"))

# Directories to scan for skill descriptions
_SKILLS_DIR = Path(os.path.expanduser("~/.hermes/skills/"))
_OPTIONAL_SKILLS_DIR = Path(os.path.expanduser("~/.hermes/optional-skills/"))

# Also scan pipx venv and hermes source optional-skills
_PIPX_OPTIONAL_SKILLS = Path("/home/administrator/.local/share/pipx/venvs/hermes-agent/lib/python3.12/site-packages/optional-skills/")
_HERMES_SRC_OPTIONAL = Path("/mnt/d/wsl/hermes/hermes-optional-skills/")

_PROFILE_SKILLS_BASE = Path(os.path.expanduser("~/.hermes/profiles/"))


def _get_db() -> sqlite3.Connection:
    """Get a connection to the stats DB, creating the table if needed."""
    os.makedirs(Path(os.path.expanduser("~/.hermes/")).as_posix(), exist_ok=True)
    conn = sqlite3.connect(SKILL_STATS_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS skills (
            name TEXT PRIMARY KEY,
            description TEXT DEFAULT '',
            source TEXT DEFAULT 'local',
            call_count INTEGER DEFAULT 0,
            last_used TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            skill_path TEXT DEFAULT ''
        )
    """)
    conn.commit()
    return conn


def _parse_frontmatter_description(skill_md_path: Path) -> str:
    """Extract description from SKILL.md frontmatter."""
    try:
        content = skill_md_path.read_text(encoding="utf-8")
        # Simple frontmatter parsing: look for "description: ..." in first 20 lines
        for line in content.split("\n")[:20]:
            line = line.strip()
            if line.startswith("description:"):
                desc = line[len("description:"):].strip()
                # Remove quotes if present
                if desc.startswith('"') and desc.endswith('"'):
                    desc = desc[1:-1]
                elif desc.startswith("'") and desc.endswith("'"):
                    desc = desc[1:-1]
                return desc
    except Exception:
        pass
    return ""


def _determine_source(skill_name: str, skill_path: Optional[Path]) -> str:
    """Determine if a skill is 'local' or 'plugin'."""
    if ":" in skill_name:
        return "plugin"
    if skill_path is None:
        return "local"

    try:
        skill_path.resolve().relative_to(_OPTIONAL_SKILLS_DIR.resolve())
        return "plugin"
    except ValueError:
        pass
    try:
        skill_path.resolve().relative_to(_PIPX_OPTIONAL_SKILLS.resolve())
        return "plugin"
    except ValueError:
        pass
    try:
        skill_path.resolve().relative_to(_HERMES_SRC_OPTIONAL.resolve())
        return "plugin"
    except ValueError:
        pass
    return "local"


def _find_all_skill_files() -> list:
    """Find all SKILL.md files across all known skill directories."""
    skill_files = []

    # 1. ~/.hermes/skills/<name>/SKILL.md
    if _SKILLS_DIR.exists():
        for item in _SKILLS_DIR.iterdir():
            if item.is_dir() and (item / "SKILL.md").exists():
                skill_files.append((item.name, item / "SKILL.md", "local"))

    # 2. ~/.hermes/profiles/*/skills/<name>/SKILL.md
    if _PROFILE_SKILLS_BASE.exists():
        for profile in _PROFILE_SKILLS_BASE.iterdir():
            profile_skills = profile / "skills"
            if profile_skills.is_dir():
                for item in profile_skills.iterdir():
                    if item.is_dir() and (item / "SKILL.md").exists():
                        skill_files.append((item.name, item / "SKILL.md", "local"))

    # 3. ~/.hermes/optional-skills/<name>/SKILL.md
    if _OPTIONAL_SKILLS_DIR.exists():
        for item in _OPTIONAL_SKILLS_DIR.iterdir():
            if item.is_dir() and (item / "SKILL.md").exists():
                skill_files.append((item.name, item / "SKILL.md", "plugin"))

    # 4. pipx venv optional-skills
    if _PIPX_OPTIONAL_SKILLS.exists():
        for item in _PIPX_OPTIONAL_SKILLS.iterdir():
            if item.is_dir() and (item / "SKILL.md").exists():
                skill_files.append((item.name, item / "SKILL.md", "plugin"))

    # 5. hermes source optional-skills
    if _HERMES_SRC_OPTIONAL.exists():
        for item in _HERMES_SRC_OPTIONAL.iterdir():
            if item.is_dir() and (item / "SKILL.md").exists():
                skill_files.append((item.name, item / "SKILL.md", "plugin"))

    return skill_files


def ensure_skill_in_db() -> int:
    """
    Bulk scan all skill directories and upsert name/description/source/path.
    Returns the number of skills upserted.
    Used for initial population or re-scan.
    """
    skill_files = _find_all_skill_files()
    conn = _get_db()
    cursor = conn.cursor()
    count = 0

    for skill_name, skill_path, known_source in skill_files:
        description = _parse_frontmatter_description(skill_path)
        source = known_source  # already determined by directory

        cursor.execute("""
            INSERT INTO skills (name, description, source, skill_path)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                description = excluded.description,
                source = COALESCE(NULLIF(excluded.source, ''), skills.source),
                skill_path = COALESCE(NULLIF(excluded.skill_path, ''), skills.skill_path)
        """, (skill_name, description, source, str(skill_path)))
        count += 1

    conn.commit()
    conn.close()
    return count


def record_skill_view(skill_name: str, skill_path: Optional[str] = None) -> None:
    """
    Record a skill view event in the stats database.

    Called by skill_view() every time a skill is successfully loaded.
    """
    # Get bare name (strip namespace prefix)
    bare_name = skill_name.split(":")[-1].strip()

    # Determine source and description
    source = "plugin" if ":" in skill_name else "local"
    description = ""
    resolved_path: Optional[Path] = None

    if skill_path:
        p = Path(skill_path)
        if p.exists():
            resolved_path = p
            description = _parse_frontmatter_description(p)
            if ":" not in skill_name:
                try:
                    p.resolve().relative_to(_OPTIONAL_SKILLS_DIR.resolve())
                    source = "plugin"
                except ValueError:
                    pass
                try:
                    p.resolve().relative_to(_PIPX_OPTIONAL_SKILLS.resolve())
                    source = "plugin"
                except ValueError:
                    pass
                try:
                    p.resolve().relative_to(_HERMES_SRC_OPTIONAL.resolve())
                    source = "plugin"
                except ValueError:
                    pass

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = _get_db()
    cursor = conn.cursor()

    # Try insert, on conflict update
    cursor.execute("""
        INSERT INTO skills (name, description, source, call_count, last_used, skill_path)
        VALUES (?, ?, ?, 1, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            call_count = call_count + 1,
            last_used = excluded.last_used,
            description = COALESCE(NULLIF(excluded.description, ''), skills.description),
            source = COALESCE(NULLIF(excluded.source, ''), skills.source),
            skill_path = COALESCE(NULLIF(excluded.skill_path, ''), skills.skill_path)
    """, (bare_name, description, source, now, skill_path or ""))

    conn.commit()
    conn.close()


def get_all_stats() -> list:
    """Return all skill stats ordered by call_count desc."""
    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, description, source, call_count, last_used, status
        FROM skills
        ORDER BY
            CASE WHEN status = 'uninstalled' THEN 1 ELSE 0 END,
            call_count DESC,
            name ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def mark_uninstalled(skill_name: str) -> None:
    """Mark a skill as uninstalled (soft delete)."""
    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE skills SET status = 'uninstalled' WHERE name = ?
    """, (skill_name,))
    conn.commit()
    conn.close()
