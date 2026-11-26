# -*- coding: utf-8 -*-

import tests.django_setup  # noqa: F401

from datetime import timedelta
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from websocket_peli.aula import aulakortti, ryhmittele_pelit, suhteellinen_paivays

from tests.sovellus.models import Peli


class PaivaysTesti(TestCase):
  def test_tanaan_ja_ryhmittely(self):
    nyt = timezone.now()
    self.assertEqual(suhteellinen_paivays(nyt, nyt=nyt), "tänään")
    eilen = nyt - timedelta(days=1)
    pelit = [
      {"otsikko": "A", "muutettu": nyt, "ryhma": suhteellinen_paivays(nyt, nyt=nyt)},
      {"otsikko": "B", "muutettu": eilen, "ryhma": suhteellinen_paivays(eilen, nyt=nyt)},
    ]
    ryhmat = ryhmittele_pelit(pelit, nyt=nyt)
    self.assertEqual([r["otsikko"] for r in ryhmat], ["tänään", "eilen"])
    self.assertEqual(len(ryhmat[0]["pelit"]), 1)


class AulakorttiTesti(TestCase):
  def test_kortti_nayttonimesta(self):
    peli = SimpleNamespace(
      pk=7,
      nayttonimi=lambda: "Otsikko",
      paattynyt=False,
      siirtoja_lkm=3,
      muutettu=timezone.now(),
      loki=[],
    )
    kortti = aulakortti(peli, vari="#fff")
    self.assertEqual(kortti["pk"], 7)
    self.assertEqual(kortti["otsikko"], "Otsikko")
    self.assertEqual(kortti["siirtoja"], 3)
    self.assertEqual(kortti["vari"], "#fff")


class PelilistaNakymaTesti(TestCase):
  def setUp(self):
    User = get_user_model()
    self.kayttaja = User.objects.create_user("ada", password="salasana")
    self.client = Client()
    self.client.force_login(self.kayttaja)
    Peli.objects.create(omistaja=self.kayttaja, otsikko="Listapeli", data={})

  def test_lista_nayttaa_pelin(self):
    vastaus = self.client.get(reverse("pelit"))
    self.assertEqual(vastaus.status_code, 200)
    self.assertContains(vastaus, "Listapeli")
    self.assertIn("ryhmat", vastaus.context)
