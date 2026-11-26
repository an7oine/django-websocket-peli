# django-websocket-peli

Pelityypistä riippumaton Django-sovellus: omistajakohtaiset pelikopiot,
siirtohistoria, kaveruus, aula sekä Synkroni-pohjainen pelinäkymä
kelauksineen.

Rakentuu [django-synkroni](https://github.com/an7oine/django-synkroni)- ja
[django-pistoke](https://github.com/an7oine/django-pistoke)-pakettien päälle.
Konkreettinen peli periyttää mallit ja näkymät sekä toteuttaa koukun `Peli.kelaa_moottori`.

## Asennus

```bash
pip install django-websocket-peli
```

Protoni löytää sovelluksen entry pointista `django.sovellus`.

## Mallit

Abstraktit kantaluokat `websocket_peli.mallit`:

| Malli | Sisältö |
|---|---|
| `Pelipoyta` | yhteinen pöytätunniste |
| `Peli` | omistaja, otsikko, data, `nahty_siirtoja`, virtuaalinen `loki` |
| `Siirto` | `jarjestys`, `tyyppi`, `sisalto` |
| `Kaveri` | symmetrinen ystävyyssuhde |

Aliluokan on lisättävä FK:t, joita Django ei salli abstraktien mallien välillä:

- `Peli.poyta` → `Pelipoyta` (`related_name="kopiot"`)
- `Siirto.peli` → `Peli` (`related_name="siirrot"`)
- `Peli`-Meta: `UniqueConstraint(poyta, omistaja)`
- `Siirto`-Meta: `UniqueConstraint(peli, jarjestys)`

Aulayhteenveto parametrisoidaan `Peli.aulan_avaimet`-sanakirjalla.

## Moottori

```python
def kelaa_moottori(self, loki, *, ohitetut=None, ohita_virheet=False,
                   ohita_virheet_ennen=0):
    # palauta moottori TAI (moottori, virhe_positio, virhe_viesti, ohitetut)
    ...
```

Moottorilla on `suorita(siirto)`, `data()` ja `loki`.
Lokivertailu: `websocket_peli.moottori.vertaa_lokit` / `siirron_avain`.

## Toiminnot (asiakas ↔ palvelin)

Synkroni-RPC `document.toiminto.<nimi>(…)`:

| Toiminto | Tehtävä |
|---|---|
| `siirto` | suorita siirto, synkkaa pöytäkopiot |
| `peru` | alias → `siirto(tyyppi="peru")` |
| `kelaus` | tila lokin etuliitteestä (ei tallenna) |
| `naky` | merkitse loki katsotuksi |
| `nimea` | vaihda otsikko |
| `paata` | merkitse päättyneeksi |

Selain ei saa paikata `document.data`-puuta (`kaksisuuntainen = False`).
Uudet siirrot toiselle kopiolle tulevat `data.pikakelaus`-kentällä
(`ensimmainen`, `yhteensa`, `tunniste`).

## Selain (static)

| Tiedosto | Tehtävä |
|---|---|
| `js/synkroni_piirto.js` | estää Synkronin DOM-paikkauksen (sivu piirtää itse) |
| `js/kelaus.js` | kelausydin + palkki; korostus koukuilla |
| `js/pikakelaus.js` | `pikakelaus` / `data-pikakelaus-*` → `kelaus` → `naky` |
| `css/kelaus.css` | palkki ja korostusluokat |

Pelityyppikohtaiset korostukset: aseta ennen kelausta

```js
WebsocketPeli.kelausLaajennokset = {
  oletusNakyma: "lauta",
  lukitut: "#lauta .heksa, …",
  korosta(siirto, edellinen, {vaihdaNakyma}) { … },
  siirronTeksti(siirto) { … },
};
```

## Aula

`websocket_peli.aula.Pelilista` listaa omistajan pelit ja ryhmittelee ne
suhteellisen päiväyksen mukaan. Ylikirjoita `kortti()` pelityyppikohtaisille
kentille (kansikuva, väri, …).
