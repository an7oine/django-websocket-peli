# -*- coding: utf-8 -*-
"""Moottorisopimus ja lokivertailu."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


_VERTAILUSTA_POIS = frozenset({"aika", "tekija", "ios", "creation"})


@runtime_checkable
class Pelimoottori(Protocol):
  """Kelauksen ja siirtojen moottori. Konkreettinen peli toteuttaa tämän."""

  loki: list

  def suorita(self, siirto: dict) -> None: ...

  def data(self) -> dict: ...


def siirron_avain(siirto: dict, *, pois=_VERTAILUSTA_POIS) -> str:
  """Vertailuavain ilman metakenttiä (aika, tekijä, …)."""
  if not isinstance(siirto, dict):
    return json.dumps(siirto, sort_keys=True, ensure_ascii=False, default=str)
  return json.dumps(
    {k: v for k, v in siirto.items() if k not in pois},
    sort_keys=True,
    ensure_ascii=False,
    default=str,
  )


@dataclass
class LokienVertailu:
  yhteinen: int
  uudet: list[dict[str, Any]]
  puuttuvat: list[dict[str, Any]]

  @property
  def ristiriita(self) -> bool:
    return bool(self.puuttuvat)

  @property
  def ensimmainen(self) -> int | None:
    """Ensimmäisen uuden siirron järjestysnumero (1 alkaen)."""
    return self.yhteinen + 1 if self.uudet else None


def vertaa_lokit(
  nykyinen: list[dict],
  tuotu: list[dict],
  *,
  avain=siirron_avain,
) -> LokienVertailu:
  """Nykyinen loki ja tuotu loki: yhteinen alkuosa, uudet ja puuttuvat siirrot."""
  yhteinen = 0
  for vanha, uusi in zip(nykyinen, tuotu):
    if avain(vanha) != avain(uusi):
      break
    yhteinen += 1
  return LokienVertailu(
    yhteinen=yhteinen,
    uudet=list(tuotu[yhteinen:]),
    puuttuvat=list(nykyinen[yhteinen:]),
  )
