"""Configuración para pytest y mypy, que arrancan Django sin pasar por manage.py."""

import os

os.environ.setdefault("DJANGO_DEBUG", "1")

from config.settings import *  # noqa: E402, F403

# El cifrado real tarda casi un segundo por usuario; en tests no aporta nada.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
