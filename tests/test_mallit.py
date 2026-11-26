# -*- coding: utf-8 -*-

import tests.django_setup  # noqa: F401

from django.contrib.auth import get_user_model
from django.test import TestCase

from websocket_peli.mallit import tiivista_data
from websocket_peli.mallit import kaverien_nimet, kaverit, liita_kaverit

from tests.sovellus.models import Kaveri, Peli, Pelipoyta, Siirto


class TiivistaDataTesti(TestCase):
  def test_poimii_alavaimet(self):
    data = {
      "otsikko": "Peli",
      "tilanne": {"vuorossa": "Ada", "salainen": 1},
      "muu": True,
    }
    self.assertEqual(
      tiivista_data(data, {"otsikko": None, "tilanne": ("vuorossa",)}),
      {"otsikko": "Peli", "tilanne": {"vuorossa": "Ada"}},
    )


class LokiTallennusTesti(TestCase):
  def setUp(self):
    User = get_user_model()
    self.omistaja = User.objects.create_user("ada", password="x")

  def test_save_luo_poydan_ja_kirjoittaa_siirrot(self):
    peli = Peli(omistaja=self.omistaja, otsikko="Illan erä", data={
      "otsikko": "Illan erä",
      "tilanne": {"vuorossa": "Ada", "x": 1},
      "historia": [{"tyyppi": "a"}],
    })
    peli.loki = [{"tyyppi": "vuoro"}, {"tyyppi": "laatta", "osoite": "A1"}]
    peli.save()

    peli.refresh_from_db()
    self.assertTrue(peli.poyta_id)
    self.assertEqual(Pelipoyta.objects.count(), 1)
    self.assertEqual(
      list(Siirto.objects.filter(peli=peli).order_by("jarjestys").values_list("tyyppi", flat=True)),
      ["vuoro", "laatta"],
    )
    self.assertEqual(peli.loki[1]["osoite"], "A1")
    # Kantaan vain aulayhteenveto; muistissa täysi data säilyy save()-polussa.
    self.assertEqual(peli.data.get("otsikko"), "Illan erä")

  def test_loki_hanta_paivittyy_ilman_koko_uudelleenkirjoitusta(self):
    peli = Peli.objects.create(omistaja=self.omistaja, otsikko="X", data={})
    peli.loki = [{"tyyppi": "a"}, {"tyyppi": "b"}]
    peli.save(update_fields=["loki", "data"])
    self.assertEqual(Siirto.objects.filter(peli=peli).count(), 2)

    peli.loki = [{"tyyppi": "a"}, {"tyyppi": "b"}, {"tyyppi": "c"}]
    peli.save(update_fields=["loki"])
    self.assertEqual(
      list(Siirto.objects.filter(peli=peli).order_by("jarjestys").values_list("sisalto", flat=True)),
      [{"tyyppi": "a"}, {"tyyppi": "b"}, {"tyyppi": "c"}],
    )

  def test_nayttonimi_ja_kelaa_moottori(self):
    peli = Peli.objects.create(omistaja=self.omistaja, otsikko="Nimi", data={})
    self.assertEqual(peli.nayttonimi(), "Nimi")
    moottori = peli.kelaa_moottori([{"tyyppi": "vuoro"}])
    self.assertEqual(moottori.loki, [{"tyyppi": "vuoro"}])
    self.assertEqual(moottori.data()["tilanne"]["vuorossa"], "Ada")


class KaveriTesti(TestCase):
  def setUp(self):
    User = get_user_model()
    self.ada = User.objects.create_user("ada", password="x")
    self.linus = User.objects.create_user("linus", password="x")

  def test_liita_ja_listaa(self):
    self.assertIsNotNone(liita_kaverit(self.ada, self.linus, kaveri_malli=Kaveri))
    self.assertEqual(Kaveri.objects.count(), 1)
    self.assertEqual(
      set(kaverit(self.ada, kaveri_malli=Kaveri).values_list("username", flat=True)),
      {"linus"},
    )
    self.assertEqual(kaverien_nimet(self.ada, kaveri_malli=Kaveri), ["linus"])
