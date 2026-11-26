import unittest

from websocket_peli.moottori import LokienVertailu, siirron_avain, vertaa_lokit


class VertailuTesti(unittest.TestCase):
  def test_siirron_avain_ohittaa_metan(self):
    a = {"tyyppi": "vuoro", "aika": "1", "tekija": "x"}
    b = {"tyyppi": "vuoro", "aika": "2"}
    self.assertEqual(siirron_avain(a), siirron_avain(b))

  def test_vertaa_lokit_uudet(self):
    vanha = [{"tyyppi": "a"}]
    uusi = [{"tyyppi": "a"}, {"tyyppi": "b"}]
    v = vertaa_lokit(vanha, uusi)
    self.assertEqual(v.yhteinen, 1)
    self.assertEqual(v.uudet, [{"tyyppi": "b"}])
    self.assertFalse(v.ristiriita)
    self.assertEqual(v.ensimmainen, 2)

  def test_vertaa_lokit_ristiriita(self):
    vanha = [{"tyyppi": "a"}, {"tyyppi": "x"}]
    uusi = [{"tyyppi": "a"}, {"tyyppi": "y"}]
    v = vertaa_lokit(vanha, uusi)
    self.assertTrue(v.ristiriita)
    self.assertIsInstance(v, LokienVertailu)


if __name__ == "__main__":
  unittest.main()
