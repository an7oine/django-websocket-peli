# -*- coding: utf-8 -*-
"""Aulan pelilistan ryhmittely ja geneerinen listanäkymä."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import generic

_ALMOST_TWO_YEARS = 60 * 60 * 24 * 700
_ALMOST_YEAR = 60 * 60 * 24 * 335
_ALMOST_MONTH = 60 * 60 * 24 * 27
_ALMOST_THREE_WEEKS = 60 * 60 * 24 * 20
_ALMOST_TWO_WEEKS = 60 * 60 * 24 * 13
_ALMOST_ONE_WEEK = 60 * 60 * 24 * 6

_VIIKONPAIVAT = (
  "maanantai",
  "tiistai",
  "keskiviikko",
  "torstai",
  "perjantai",
  "lauantai",
  "sunnuntai",
)
_KUUKAUDET = (
  "tammikuu",
  "helmikuu",
  "maaliskuu",
  "huhtikuu",
  "toukokuu",
  "kesäkuu",
  "heinäkuu",
  "elokuu",
  "syyskuu",
  "lokakuu",
  "marraskuu",
  "joulukuu",
)


def suhteellinen_paivays(hetki, *, nyt=None) -> str:
  """Suhteellinen päiväys ryhmäotsikoksi."""
  if hetki is None:
    return ""
  nyt = nyt or timezone.now()
  if timezone.is_naive(hetki):
    hetki = timezone.make_aware(hetki, timezone.get_current_timezone())
  if timezone.is_naive(nyt):
    nyt = timezone.make_aware(nyt, timezone.get_current_timezone())

  delta = (hetki - nyt).total_seconds()
  if delta < -_ALMOST_TWO_YEARS:
    return str(timezone.localtime(hetki).year)
  if delta < -_ALMOST_YEAR:
    paikallinen = timezone.localtime(hetki)
    return f"{_(_KUUKAUDET[paikallinen.month - 1])} {paikallinen.year}"
  if delta < -_ALMOST_MONTH:
    return _(_KUUKAUDET[timezone.localtime(hetki).month - 1])
  if delta < -_ALMOST_THREE_WEEKS:
    return _("kolme viikkoa sitten")
  if delta < -_ALMOST_TWO_WEEKS:
    return _("kaksi viikkoa sitten")
  if delta < -_ALMOST_ONE_WEEK:
    return _("viikko sitten")

  paikallinen = timezone.localtime(hetki).date()
  tanaan = timezone.localtime(nyt).date()
  paivia = (tanaan - paikallinen).days
  if paivia <= 0:
    return _("tänään")
  if paivia == 1:
    return _("eilen")
  return _(_VIIKONPAIVAT[paikallinen.weekday()])


def ryhmittele_pelit(pelit: list[dict[str, Any]], *, nyt=None) -> list[dict[str, Any]]:
  """Ryhmittele jo järjestetyt pelit suhteellisen päiväyksen mukaan."""
  nyt = nyt or timezone.now()
  ryhmat: OrderedDict[str, list] = OrderedDict()
  for peli in pelit:
    otsikko = peli.get("ryhma") or suhteellinen_paivays(
      peli.get("muutettu"), nyt=nyt
    )
    ryhmat.setdefault(otsikko, []).append(peli)
  return [{"otsikko": otsikko, "pelit": lista} for otsikko, lista in ryhmat.items()]


def aulakortti(peli, *, nyt=None, **lisa) -> dict[str, Any]:
  """Geneerinen aulan kortti. Aliluokka täydentää `lisa`-kentillä."""
  nyt = nyt or timezone.now()
  return {
    "pk": peli.pk,
    "otsikko": peli.nayttonimi(),
    "paattynyt": bool(peli.paattynyt),
    "siirtoja": (
      peli.siirtoja_lkm
      if getattr(peli, "siirtoja_lkm", None) is not None
      else len(peli.loki or [])
    ),
    "muutettu": peli.muutettu,
    "ryhma": suhteellinen_paivays(peli.muutettu, nyt=nyt),
    **lisa,
  }


class Pelilista(LoginRequiredMixin, generic.ListView):
  """Omistajan pelit ryhmittäin. Aliluokka asettaa `model` ja `kortti()`."""

  context_object_name = "pelit"
  template_name = "websocket_peli/pelilista.html"

  def get_queryset(self):
    return (
      self.model.objects.filter(omistaja=self.request.user)
      .annotate(siirtoja_lkm=Count("siirrot"))
    )

  def kortti(self, peli, *, nyt=None) -> dict[str, Any]:
    """Muodosta aulan korttidict. Ylikirjoita pelityyppikohtaiset kentät."""
    return aulakortti(peli, nyt=nyt)

  def get_context_data(self, **kwargs):
    konteksti = super().get_context_data(**kwargs)
    nyt = timezone.now()
    pelit = [self.kortti(peli, nyt=nyt) for peli in konteksti["pelit"]]
    konteksti["pelit"] = pelit
    konteksti["ryhmat"] = ryhmittele_pelit(pelit, nyt=nyt)
    return konteksti
