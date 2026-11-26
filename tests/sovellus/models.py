# -*- coding: utf-8 -*-
"""Konkreettiset testimallit abstraktien websocket_peli-mallien päälle."""

from django.db import models
from django.db.models import F, Q
from websocket_peli import mallit as wp


class Pelipoyta(wp.Pelipoyta):
  class Meta(wp.Pelipoyta.Meta):
    abstract = False


class Peli(wp.Peli):
  aulan_avaimet = {
    "otsikko": None,
    "tilanne": ("vuorossa",),
  }

  poyta = models.ForeignKey(
    Pelipoyta,
    on_delete=models.CASCADE,
    related_name="kopiot",
  )

  class Meta(wp.Peli.Meta):
    abstract = False
    constraints = [
      models.UniqueConstraint(
        fields=["poyta", "omistaja"],
        name="testi_peli_poyta_omistaja",
      ),
    ]

  def kelaa_moottori(self, loki, *, ohitetut=None, ohita_virheet=False, ohita_virheet_ennen=0):
    return _Testimoottori(list(loki or []))


class Siirto(wp.Siirto):
  peli = models.ForeignKey(
    Peli,
    on_delete=models.CASCADE,
    related_name="siirrot",
  )

  class Meta(wp.Siirto.Meta):
    abstract = False
    ordering = ("peli", "jarjestys")
    constraints = [
      models.UniqueConstraint(
        fields=["peli", "jarjestys"],
        name="testi_siirto_peli_jarjestys",
      ),
    ]


class Kaveri(wp.Kaveri):
  class Meta(wp.Kaveri.Meta):
    abstract = False
    constraints = [
      models.CheckConstraint(
        condition=Q(a_id__lt=F("b_id")),
        name="testi_kaveri_jarjestys",
      ),
      models.UniqueConstraint(fields=["a", "b"], name="testi_kaveri_pari"),
    ]


class _Testimoottori:
  def __init__(self, loki):
    self.loki = list(loki)

  def suorita(self, siirto):
    self.loki.append(dict(siirto))

  def data(self):
    return {
      "otsikko": "testi",
      "tilanne": {"vuorossa": "Ada"},
      "historia": list(self.loki),
      "ylimääräinen": 1,
    }
