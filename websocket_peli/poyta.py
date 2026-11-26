# -*- coding: utf-8 -*-
"""Saman pöydän pelikopioiden lokin välitys ja avoimen näkymän pikakelaus."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from asgiref.sync import sync_to_async
from django.db import transaction
from synkroni.toiminnot import muuttaa_tietoja

from .moottori import siirron_avain, vertaa_lokit

# peli.pk → avoimet PeliNakyma-yhteydet tässä prosessissa.
_AVOIMET: dict[int, set] = {}


@dataclass(frozen=True)
class KopioPaivitys:
  pk: int
  ensimmainen: int | None
  yhteensa: int


def rekisteroi(nakyma) -> None:
  peli = getattr(nakyma, "object", None)
  pk = getattr(peli, "pk", None)
  if pk is None:
    return
  _AVOIMET.setdefault(pk, set()).add(nakyma)


def poista_rekisterista(nakyma) -> None:
  peli = getattr(nakyma, "object", None)
  pk = getattr(peli, "pk", None)
  if pk is None:
    return
  joukko = _AVOIMET.get(pk)
  if not joukko:
    return
  joukko.discard(nakyma)
  if not joukko:
    _AVOIMET.pop(pk, None)


def _sama_loki(vasen: list, oikea: list, *, avain=siirron_avain) -> bool:
  if len(vasen) != len(oikea):
    return False
  return all(avain(a) == avain(b) for a, b in zip(vasen, oikea))


def _pura_kela(tulos):
  """kelaa_moottori voi palauttaa moottorin tai (moottori, …)-tuplen."""
  if isinstance(tulos, tuple):
    return tulos[0]
  return tulos


def _tallenna_kela(kopio, moottori, *, nahdy: int | None = None) -> None:
  data = moottori.data()
  data["otsikko"] = kopio.nayttonimi()
  kopio.loki = moottori.loki
  kopio.data = data
  kentat = ["loki", "data", "muutettu"]
  if nahdy is not None:
    kopio.nahty_siirtoja = nahdy
    kentat.append("nahty_siirtoja")
  kopio.save(update_fields=kentat)


def synkkaa_kopiot(lahde, edellinen_loki: list, *, avain=siirron_avain) -> list[KopioPaivitys]:
  """Kirjoita lähteen loki saman pöydän muihin kopioihin.

  Etuliite täydentyy uusilla siirroilla. Peruutus lyhentää kopion, jonka
  loki oli vielä lähteen edellinen loki. Erkaantunutta lokia ei ylikirjoiteta.
  Lähteen `nahty_siirtoja` siirtyy lokin loppuun.
  """
  Peli = type(lahde)
  edellinen = list(edellinen_loki or [])
  with transaction.atomic():
    if lahde.poyta_id:
      list(
        Peli.objects.select_for_update()
        .filter(poyta_id=lahde.poyta_id)
        .values_list("pk", flat=True)
      )
    lahde_loki = list(lahde.loki or [])
    lahde.nahty_siirtoja = len(lahde_loki)
    lahde.save(update_fields=["loki", "data", "nahty_siirtoja", "muutettu"])
    if not lahde.poyta_id:
      return []

    tulokset: list[KopioPaivitys] = []
    muut = (
      Peli.objects.select_for_update()
      .filter(poyta_id=lahde.poyta_id)
      .exclude(pk=lahde.pk)
    )
    for kopio in muut:
      kopio_loki = list(kopio.loki or [])
      vertailu = vertaa_lokit(kopio_loki, lahde_loki, avain=avain)
      if not vertailu.puuttuvat and vertailu.uudet:
        try:
          moottori = _pura_kela(kopio.kelaa_moottori(lahde_loki))
        except Exception:
          continue
        _tallenna_kela(kopio, moottori)
        yhteensa = len(kopio.loki or [])
        ensimmainen = vertailu.ensimmainen or 1
        if yhteensa < 1:
          continue
        ensimmainen = max(1, min(ensimmainen, yhteensa))
        tulokset.append(KopioPaivitys(kopio.pk, ensimmainen, yhteensa))
        continue
      if (
        vertailu.uudet
        or not _sama_loki(kopio_loki, edellinen, avain=avain)
        or len(lahde_loki) >= len(edellinen)
      ):
        continue
      try:
        moottori = _pura_kela(kopio.kelaa_moottori(lahde_loki))
      except Exception:
        continue
      nahdy = min(int(kopio.nahty_siirtoja or 0), len(moottori.loki))
      _tallenna_kela(kopio, moottori, nahdy=nahdy)
      tulokset.append(KopioPaivitys(kopio.pk, None, len(kopio.loki or [])))
    return tulokset


def _uusi_data(nakyma, ensimmainen: int | None, yhteensa: int) -> dict:
  nakyma.object.refresh_from_db()
  nakyma.__dict__.pop("moottori", None)
  uusi = nakyma.pelidata()
  if ensimmainen is not None:
    uusi["pikakelaus"] = {
      "ensimmainen": ensimmainen,
      "yhteensa": yhteensa,
      "tunniste": uuid.uuid4().hex,
    }
  return uusi


async def tyonna_paivitykset(paivitykset: list[KopioPaivitys]) -> None:
  """Lähetä avoimeen peliin tilapaikkaus. Uudet siirrot käynnistävät pikakelauksen."""
  for paivitys in paivitykset:
    for nakyma in list(_AVOIMET.get(paivitys.pk, ())):
      async with muuttaa_tietoja(nakyma):
        uusi = await sync_to_async(_uusi_data)(
          nakyma, paivitys.ensimmainen, paivitys.yhteensa,
        )
        nykyinen = nakyma.data
        nykyinen.clear()
        nykyinen.update(uusi)
        nakyma.object.data = nykyinen
      nakyma.object.data.pop("pikakelaus", None)
