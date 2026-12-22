"""
Informations de version calculées (jamais saisies).

- version logicielle : numéro de ``VERSION.json`` et identifiant de
  construction (variable ``EASY_PROJET_BUILD`` ou, à défaut, numéro de
  commit Git lorsque le dépôt est présent) ;
- base de données : dernières migrations appliquées.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
from functools import lru_cache

import django
from django.conf import settings
from django.db.migrations.recorder import MigrationRecorder

DATABASE_UPDATES_LIMIT = 10


def _git(*arguments: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=settings.BASE_DIR,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    value = result.stdout.strip()

    return value if result.returncode == 0 and value else None


@lru_cache(maxsize=1)
def get_software_info() -> dict:
    version = None
    status = None

    try:
        with open(
            settings.BASE_DIR / "VERSION.json",
            encoding="utf-8",
        ) as handle:
            application = json.load(handle).get("application", {})
        version = application.get("version")
        status = application.get("status")
    except (OSError, ValueError):
        pass

    build = os.environ.get("EASY_PROJET_BUILD") or _git(
        "rev-parse", "--short", "HEAD"
    )

    return {
        "version": version,
        "status": status,
        "build": build,
        "build_date": _git("log", "-1", "--format=%cd", "--date=short"),
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "python": platform.python_version(),
        "django": django.get_version(),
    }


def get_database_updates(limit: int = DATABASE_UPDATES_LIMIT):
    return list(
        MigrationRecorder.Migration.objects.order_by(
            "-applied", "-id"
        )[:limit]
    )
