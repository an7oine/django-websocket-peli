# -*- coding: utf-8 -*-
"""Django-asetukset paketintestien ajoon."""

SECRET_KEY = "websocket-peli-testi"
DEBUG = True
USE_TZ = True
ROOT_URLCONF = "tests.osoitteet"
DATABASES = {
  "default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": ":memory:",
  },
}
INSTALLED_APPS = [
  "django.contrib.auth",
  "django.contrib.contenttypes",
  "django.contrib.sessions",
  "synkroni",
  "websocket_peli",
  "tests.sovellus.apps.SovellusConfig",
]
MIDDLEWARE = [
  "django.contrib.sessions.middleware.SessionMiddleware",
  "django.contrib.auth.middleware.AuthenticationMiddleware",
]
TEMPLATES = [
  {
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {
      "context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
      ],
    },
  },
]
STATIC_URL = "/static/"
ALLOWED_HOSTS = ["*"]
