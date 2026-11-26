# -*- coding: utf-8 -*-

from django.contrib.auth.decorators import login_required
from django.urls import path

from tests.sovellus.nakymat import TestiPelilista, TestiPeliNakyma

urlpatterns = [
  path("", login_required(TestiPelilista.as_view()), name="pelit"),
  path("peli/<int:pk>/", TestiPeliNakyma.as_view(), name="peli"),
]
