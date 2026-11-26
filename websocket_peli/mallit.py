# -*- coding: utf-8 -*-
"""Abstraktit pelimallit: pöytä, peli, siirto ja kaveruus.

Konkreettinen sovellus periytää nämä ja lisää pelityyppikohtaiset kentät
sekä FK-viittaukset (poyta, siirrot.peli), joita Django ei salli abstraktien
mallien välillä.
"""

from __future__ import annotations

import json
from copy import deepcopy

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.db.models import F, Q
from synkroni.mallit import SynkronoituvaMalli


def siirron_tyyppi(siirto) -> str:
  tyyppi = siirto.get("tyyppi") if isinstance(siirto, dict) else None
  return str(tyyppi or "")[:64]


def tiivista_data(data, avaimet) -> dict:
  """Poimi pelidatasta kantaan tallennettava aulayhteenveto."""
  if not isinstance(data, dict):
    return {}
  if not avaimet:
    return {}
  tulos = {}
  for avain, alavaimet in avaimet.items():
    if avain not in data:
      continue
    arvo = data[avain]
    if alavaimet is None:
      tulos[avain] = arvo
    elif isinstance(arvo, dict):
      tulos[avain] = {a: arvo[a] for a in alavaimet if a in arvo}
  return tulos


class Pelipoyta(models.Model):
  """Yhteinen tunniste: sama peli jokaisen osallistujan omana kopiona."""

  luotu = models.DateTimeField(auto_now_add=True)

  class Meta:
    abstract = True

  def __str__(self):
    return f"Pöytä #{self.pk}"


class Peli(SynkronoituvaMalli):
  """Omistajakohtainen pelikopio. Aliluokka lisää `poyta`-FK:n ja Siirto-mallin."""

  # Ylätason avain -> alavaimet (None = koko arvo). Tyhjä = ei tiivistystä.
  aulan_avaimet: dict = {}

  omistaja = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.CASCADE,
    related_name="pelit",
  )
  otsikko = models.CharField(max_length=200, blank=True)
  data = models.JSONField(
    default=dict,
    encoder=json.JSONEncoder,
    decoder=json.JSONDecoder,
  )
  luotu = models.DateTimeField(auto_now_add=True)
  muutettu = models.DateTimeField(auto_now=True)
  paattynyt = models.BooleanField(default=False)
  # Montako lokin siirtoa tämä omistaja on jo katsonut pikakelauksessa.
  nahty_siirtoja = models.PositiveIntegerField(default=0)

  class Meta:
    abstract = True
    ordering = ("-muutettu",)

  def poyta_malli(self):
    return self.__class__._meta.get_field("poyta").related_model

  def siirto_malli(self):
    return self.__class__._meta.get_field("siirrot").related_model

  def nayttonimi(self) -> str:
    """Otsikko tai muu tunniste aulan ja synkronoidun datan käyttöön."""
    return (self.otsikko or "").strip() or str(self.pk)

  def kelaa_moottori(
    self,
    loki,
    *,
    ohitetut=None,
    ohita_virheet=False,
    ohita_virheet_ennen=0,
  ):
    """Palauta moottori (suorita/data/loki) kelatusta lokista.

    Aliluokan on toteutettava. Palautusarvo: moottori TAI
    (moottori, virhe_positio, virhe_viesti, ohitetut) varovaiseen kelaukseen.
    """
    raise NotImplementedError

  # Siirrot ovat Siirto-riveinä. `loki` on niiden lista muistissa;
  # save() kirjoittaa vain muuttuneen hännän.
  @property
  def loki(self):
    lista = self.__dict__.get("_siirrot")
    if lista is None:
      if self.pk is None:
        lista = []
      else:
        lista = list(
          self.siirto_malli().objects.filter(peli_id=self.pk)
          .order_by("jarjestys")
          .values_list("sisalto", flat=True)
        )
      self.__dict__["_siirrot"] = lista
      self.__dict__["_siirrot_tallennettu"] = deepcopy(lista)
    return lista

  @loki.setter
  def loki(self, arvo):
    self.__dict__["_siirrot"] = list(arvo or [])

  def _unohda_siirrot(self):
    self.__dict__.pop("_siirrot", None)
    self.__dict__.pop("_siirrot_tallennettu", None)

  def _tallenna_siirrot(self):
    lista = self.__dict__.get("_siirrot")
    if lista is None:
      return
    tallennettu = self.__dict__.get("_siirrot_tallennettu")
    if tallennettu is not None and lista == tallennettu:
      return
    alku = 0
    if tallennettu is not None:
      while (
        alku < len(lista)
        and alku < len(tallennettu)
        and lista[alku] == tallennettu[alku]
      ):
        alku += 1
    Siirto = self.siirto_malli()
    Siirto.objects.filter(peli_id=self.pk, jarjestys__gte=alku).delete()
    Siirto.objects.bulk_create([
      Siirto(
        peli_id=self.pk,
        jarjestys=jarjestys,
        tyyppi=siirron_tyyppi(siirto),
        sisalto=siirto,
      )
      for jarjestys, siirto in enumerate(lista[alku:], alku)
    ])
    self.__dict__["_siirrot_tallennettu"] = deepcopy(lista)

  def tiivista_data(self, data) -> dict:
    return tiivista_data(data, self.aulan_avaimet)

  def save(self, *args, **kwargs):
    kentat = kwargs.get("update_fields")
    siirrot = True
    if kentat is not None:
      kentat = set(kentat)
      siirrot = "loki" in kentat
      kentat.discard("loki")
      kwargs["update_fields"] = kentat
    if not getattr(self, "poyta_id", None):
      self.poyta = self.poyta_malli().objects.create()
      if kentat is not None:
        kwargs["update_fields"] = {*kentat, "poyta"}
    data = self.data
    if kentat is None or "data" in kentat:
      self.data = self.tiivista_data(data)
    try:
      with transaction.atomic():
        super().save(*args, **kwargs)
        if siirrot:
          self._tallenna_siirrot()
    finally:
      self.data = data

  def refresh_from_db(self, using=None, fields=None, from_queryset=None):
    if fields is None or "loki" in fields:
      self._unohda_siirrot()
    if fields is not None:
      fields = [kentta for kentta in fields if kentta != "loki"]
      if not fields:
        return
    super().refresh_from_db(using=using, fields=fields, from_queryset=from_queryset)

  def __str__(self):
    return self.nayttonimi()


class Siirto(models.Model):
  """Yksi pelin lokin siirto. `jarjestys` on 0-pohjainen indeksi lokissa.

  Aliluokka lisää `peli`-FK:n (`related_name="siirrot"`).
  """

  jarjestys = models.PositiveIntegerField()
  tyyppi = models.CharField(max_length=64, blank=True, default="")
  sisalto = models.JSONField()
  luotu = models.DateTimeField(auto_now_add=True)

  class Meta:
    abstract = True
    ordering = ("jarjestys",)

  def __str__(self):
    return f"{getattr(self, 'peli_id', '?')}#{self.jarjestys} {self.tyyppi}"


class Kaveri(models.Model):
  """Symmetrinen kaveruus: yksi rivi, pienempi käyttäjätunniste kentässä a."""

  a = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.CASCADE,
    related_name="kaveruudet_a",
  )
  b = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.CASCADE,
    related_name="kaveruudet_b",
  )
  luotu = models.DateTimeField(auto_now_add=True)

  class Meta:
    abstract = True
    constraints = [
      models.CheckConstraint(
        condition=Q(a_id__lt=F("b_id")),
        name="kaveri_jarjestys",
      ),
      models.UniqueConstraint(fields=["a", "b"], name="kaveri_pari"),
    ]

  def __str__(self):
    return f"{self.a_id}–{self.b_id}"


def kaverit(kayttaja, *, kaveri_malli):
  """Käyttäjän kaverit. Tyhjä kysely, jos käyttäjä ei ole kirjautunut."""
  User = get_user_model()
  if not getattr(kayttaja, "is_authenticated", False):
    return User.objects.none()
  idt = set(kaveri_malli.objects.filter(a=kayttaja).values_list("b_id", flat=True))
  idt.update(kaveri_malli.objects.filter(b=kayttaja).values_list("a_id", flat=True))
  return User.objects.filter(pk__in=idt)


def kaverien_nimet(kayttaja, *, kaveri_malli) -> list[str]:
  """Käyttäjän kaverien tunnukset aakkosjärjestyksessä."""
  nimet = [kaveri.get_username() for kaveri in kaverit(kayttaja, kaveri_malli=kaveri_malli)]
  nimet.sort(key=str.casefold)
  return nimet


def liita_kaverit(eka, toka, *, kaveri_malli):
  """Luo kaveripari, jos käyttäjät ovat eri. Sama pari ei synny kahdesti."""
  if eka is None or toka is None or eka.pk == toka.pk:
    return None
  a, b = (eka, toka) if eka.pk < toka.pk else (toka, eka)
  rivi, _luotu = kaveri_malli.objects.get_or_create(a=a, b=b)
  return rivi
