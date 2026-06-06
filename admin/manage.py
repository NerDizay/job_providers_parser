#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Install it with: pip install django django-unfold"
        ) from exc
    execute_from_command_line(sys.argv)

if __name__ == "__main__":
    main()
