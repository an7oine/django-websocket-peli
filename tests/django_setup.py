# -*- coding: utf-8 -*-
"""Django-testien yhteinen alustus."""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.asetukset")
django.setup()
