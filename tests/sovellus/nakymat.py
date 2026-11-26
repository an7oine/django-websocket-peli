# -*- coding: utf-8 -*-

from websocket_peli.aula import Pelilista
from websocket_peli.nakymat import PeliNakyma

from .models import Peli


class TestiPelilista(Pelilista):
  model = Peli
  template_name = "websocket_peli/pelilista.html"


class TestiPeliNakyma(PeliNakyma):
  model = Peli
  template_name = "testi_peli.html"
