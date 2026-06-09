import os
import sys
from pathlib import Path

from celery import Celery

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")

app = Celery("admin_site")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
