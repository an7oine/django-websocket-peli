# -*- coding: utf-8 -*-

import tests.django_setup  # noqa: F401

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from tests.sovellus.models import Peli


class PeliNakymaTesti(TestCase):
  def setUp(self):
    User = get_user_model()
    self.kayttaja = User.objects.create_user("ada", password="salasana")
    self.toinen = User.objects.create_user("linus", password="salasana")
    self.client = Client()
    self.client.force_login(self.kayttaja)
    self.peli = Peli.objects.create(
      omistaja=self.kayttaja,
      otsikko="Vuoropeli",
      data={"otsikko": "Vuoropeli", "tilanne": {"vuorossa": "Ada"}},
    )
    self.peli.loki = [{"tyyppi": "vuoro"}]
    self.peli.save(update_fields=["loki", "data"])

  def test_omistaja_nakee_pelin(self):
    vastaus = self.client.get(reverse("peli", args=[self.peli.pk]))
    self.assertEqual(vastaus.status_code, 200)
    self.assertContains(vastaus, "Vuoropeli")

  def test_toisen_peli_ei_nay(self):
    self.client.force_login(self.toinen)
    vastaus = self.client.get(reverse("peli", args=[self.peli.pk]))
    self.assertEqual(vastaus.status_code, 404)
