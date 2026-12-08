"""Celery app. Audio jobs (ffmpeg) are added in milestone 3."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("nexse")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
