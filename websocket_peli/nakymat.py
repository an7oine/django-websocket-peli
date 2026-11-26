# -*- coding: utf-8 -*-
"""Synkroni-pohjainen pelinäkymä ja geneeriset toiminnot."""

from __future__ import annotations

import copy
from functools import cached_property

from asgiref.sync import sync_to_async
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.translation import gettext as _
from django.views import generic
from synkroni.synkroni import Synkroni
from synkroni.toiminnot import Toiminnot, muuttaa_tietoja, toiminto

from .poyta import poista_rekisterista, rekisteroi, synkkaa_kopiot, tyonna_paivitykset


class PeliNakyma(LoginRequiredMixin, Toiminnot, Synkroni, generic.TemplateView):
  """Omistajakohtainen pelinäkymä: siirrot, kelaus ja pöytäsynkronointi.

  Aliluokka asettaa `model` / `template_name` ja toteuttaa moottorikoukku
  `Peli.kelaa_moottori` (tai ylikirjoittaa `_kelaa_loki`).
  """

  kaksisuuntainen = False
  # Poikkeukset, jotka palautetaan asiakkaalle `{virhe: …}`-vastauksena.
  moottorivirheet = (KeyError, TypeError, ValueError)

  async def _websocket(self, request, *args, **kwargs):
    try:
      self.object = await sync_to_async(self.get_object)()
      rekisteroi(self)
      return await super()._websocket(request, *args, **kwargs)
    finally:
      poista_rekisterista(self)

  async def _lataa_loki(self):
    await sync_to_async(lambda: self.object.loki)()

  async def _valita_loki(self, edellinen_loki):
    paivitykset = await sync_to_async(synkkaa_kopiot)(self.object, edellinen_loki)
    await tyonna_paivitykset(paivitykset)

  def get_queryset(self):
    return self.model.objects.filter(omistaja=self.request.user)

  def get_object(self, queryset=None):
    obj = super().get_object(queryset)
    self.object = obj
    self.__dict__.pop("moottori", None)
    tuore = self.pelidata()
    if obj.data != tuore:
      obj.data.clear()
      obj.data.update(tuore)
    return obj

  def pelidata(self):
    data = self.moottori.data()
    data["otsikko"] = self.object.nayttonimi()
    if getattr(self, "_kelaus_virhe_positio", None):
      data["historia"] = list(self.object.loki or [])
    return data

  def get(self, request, *args, **kwargs):
    self.object = self.get_object()
    return super().get(request, *args, **kwargs)

  def get_context_data(self, **kwargs):
    konteksti = super().get_context_data(**kwargs)
    konteksti["object"] = self.object
    loki = list(self.object.loki or [])
    nahdy = min(int(self.object.nahty_siirtoja or 0), len(loki))
    virhe_positio = getattr(self, "_kelaus_virhe_positio", None)
    virhe_viesti = getattr(self, "_kelaus_virhe_viesti", "") or ""
    if len(loki) > nahdy:
      pikakelaus = {
        "ensimmainen": nahdy + 1,
        "yhteensa": len(loki),
      }
      if virhe_positio and virhe_positio == nahdy + 1:
        pikakelaus["varoitus"] = virhe_viesti
        pikakelaus["tunniste"] = "virhe"
      konteksti["pikakelaus"] = pikakelaus
    else:
      konteksti["pikakelaus"] = None
    return konteksti

  def _kelaa_loki(self, loki, *, ohitetut=None, ohita_virheet=False):
    nahdy = min(int(self.object.nahty_siirtoja or 0), len(loki or []))
    tulos = self.object.kelaa_moottori(
      loki,
      ohitetut=ohitetut,
      ohita_virheet=ohita_virheet,
      ohita_virheet_ennen=nahdy,
    )
    if isinstance(tulos, tuple):
      return tulos
    return tulos, None, "", set(ohitetut or ())

  @staticmethod
  def _ohitetut_indeksit(ohitetut):
    """1-pohjaiset kelauspositiot → 0-pohjaiset loki-indeksit."""
    if not ohitetut:
      return set()
    if isinstance(ohitetut, (str, bytes)):
      return set()
    tulos = set()
    for arvo in ohitetut:
      try:
        n = int(arvo)
      except (TypeError, ValueError):
        continue
      if n >= 1:
        tulos.add(n - 1)
    return tulos

  @cached_property
  def moottori(self):
    peli, virhe_positio, virhe_viesti, _ohitetut = self._kelaa_loki(
      self.object.loki,
    )
    self._kelaus_virhe_positio = virhe_positio
    self._kelaus_virhe_viesti = virhe_viesti
    return peli

  async def kasittele_saapuva_sanoma(self, request, sanoma):
    if "toiminto_id" not in sanoma:
      raise ValueError("Pelitilaa ei voi paikata selaimesta.")
    return await super().kasittele_saapuva_sanoma(request, sanoma)

  async def kasittele_toiminto(self, request, *, toiminto_id, **kwargs):
    try:
      vastaus = await self.suorita_toiminto(**kwargs)
    except self.moottorivirheet as virhe:
      await request.send({
        "toiminto_id": toiminto_id,
        "virhe": str(virhe),
      })
    else:
      await request.send({
        "toiminto_id": toiminto_id,
        **(vastaus or {}),
      })

  @toiminto
  async def siirto(self, **parametrit):
    if parametrit.get("tyyppi") == "viesti":
      kayttaja = getattr(getattr(self, "request", None), "user", None)
      if getattr(kayttaja, "is_authenticated", False):
        parametrit["kayttaja"] = kayttaja.get_username()
    else:
      parametrit.pop("kayttaja", None)
    await self._lataa_loki()
    edellinen = copy.deepcopy(list(self.object.loki or []))
    async with muuttaa_tietoja(self):
      self.moottori.suorita(parametrit)
      self.object.loki = self.moottori.loki
      self.object.data.clear()
      self.object.data.update(self.pelidata())
      self.object.nahty_siirtoja = len(self.object.loki or [])
    await self._valita_loki(edellinen)
    return {"siirtoja": len(self.object.loki)}

  @toiminto
  async def paata(self):
    """Merkitse peli päättyneeksi. Tallennus heti, jotta aula näkee sen."""
    async with muuttaa_tietoja(self):
      self.object.paattynyt = True
      await sync_to_async(self.object.save)()
    return {"paattynyt": True}

  @toiminto
  async def nimea(self, otsikko):
    nimi = str(otsikko or "").strip()
    if not nimi:
      raise ValueError("Pelin nimi ei voi olla tyhjä.")
    if len(nimi) > 200:
      raise ValueError("Pelin nimi on liian pitkä.")
    async with muuttaa_tietoja(self):
      self.object.otsikko = nimi
      self.object.data["otsikko"] = nimi
    return {"otsikko": nimi}

  @toiminto
  async def kelaus(self, positio, ohitetut=None, ohita_virheet=False):
    """Pelitila lokin `positio` ensimmäisen siirron jälkeen. Ei tallenna mitään."""
    try:
      n = int(positio)
    except (TypeError, ValueError) as virhe:
      raise ValueError(_("Virheellinen kelauskohta.")) from virhe
    await self._lataa_loki()
    loki = list(self.object.loki)
    n = max(0, min(n, len(loki)))
    peli, virhe_positio, virhe_viesti, ohitetut_final = self._kelaa_loki(
      loki[:n],
      ohitetut=self._ohitetut_indeksit(ohitetut),
      ohita_virheet=bool(ohita_virheet),
    )
    data = peli.data()
    data["otsikko"] = self.object.nayttonimi()
    data["historia"] = loki[: max(n, len(peli.loki))]
    vastaus = {
      "positio": len(peli.loki) if virhe_positio is None else virhe_positio - 1,
      "data": data,
      "ohitetut": sorted(i + 1 for i in ohitetut_final),
    }
    if virhe_positio is not None:
      vastaus["varoitus"] = virhe_viesti
      vastaus["virhe_positio"] = virhe_positio
    return vastaus

  @toiminto
  async def naky(self, ohitetut=None):
    """Merkitse loki katsotuksi; rakenna pelitila ohitetuilla virhesiirroilla."""
    await self._lataa_loki()
    loki = list(self.object.loki or [])
    peli, _virhe, _viesti, _ohitetut = self._kelaa_loki(
      loki,
      ohitetut=self._ohitetut_indeksit(ohitetut),
      ohita_virheet=True,
    )
    self.__dict__["moottori"] = peli
    self._kelaus_virhe_positio = None
    self._kelaus_virhe_viesti = ""
    data = peli.data()
    data["otsikko"] = self.object.nayttonimi()
    self.object.data.clear()
    self.object.data.update(data)
    self.object.nahty_siirtoja = len(loki)
    await sync_to_async(self.object.save)(
      update_fields=["data", "nahty_siirtoja"],
    )
    return {"nahty": len(loki), "data": data}

  @toiminto
  async def peru(self):
    return await self.siirto(tyyppi="peru")
