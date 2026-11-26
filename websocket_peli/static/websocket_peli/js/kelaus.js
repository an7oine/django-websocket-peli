(function (root) {
  "use strict";

  /*
   * Siirtohistorian pikakelaus. Palvelin palauttaa pelitilan lokin kohdan
   * jälkeen (`kelaus`-toiminto). Korostus, lukitusvalitsimet ja oletusnäkymä
   * tulevat `kelausLaajennokset`-koukuista.
   */

  const ns = root.WebsocketPeli = root.WebsocketPeli || {};
  const SOITTOVALI = 700;
  const VIIESTIVALI = 2800;
  const ILMOITUKSEN_KESTO = 4000;

  const tila = {
    aktiivinen: false,
    positio: 0,
    ensimmainen: 0,
    yhteensa: 0,
    soitto: null,
    data: null,
    edellinen: null,
    hakee: false,
    ilmoitus: null,
    ohitetut: [],
    varoitus: null,
    virhe_positio: null,
  };
  const valimuisti = new Map();

  function el(id) {
    return document.getElementById(id);
  }

  function laajennokset() {
    return ns.kelausLaajennokset || root.SurveyParty?.kelausLaajennokset || {};
  }

  function piirra() {
    (ns.piirra || root.SurveyParty?.piirra)?.();
  }

  function ikkunat() {
    return ns.ikkunat || root.SurveyParty?.ikkunat;
  }

  function ohitetutAvain() {
    return tila.ohitetut.slice().sort((a, b) => a - b).join(",");
  }

  function hae(positio, {ohitaVirheet = false} = {}) {
    const avain = `${positio}|${ohitetutAvain()}|${ohitaVirheet ? 1 : 0}`;
    if (valimuisti.has(avain)) return valimuisti.get(avain);
    const lupaus = document.toiminto.kelaus({
      positio,
      ohitetut: tila.ohitetut,
      ohita_virheet: ohitaVirheet,
    }).then((vastaus) => {
      if (vastaus?.virhe) throw vastaus;
      return vastaus;
    });
    lupaus.catch(() => valimuisti.delete(avain));
    valimuisti.set(avain, lupaus);
    for (const avainNyt of [...valimuisti.keys()]) {
      const kohta = Number(String(avainNyt).split("|", 1)[0]);
      if (kohta < positio - 1 || kohta > positio + 2) valimuisti.delete(avainNyt);
    }
    return lupaus;
  }

  function pysaytaSoitto() {
    if (tila.soitto !== null) clearTimeout(tila.soitto);
    tila.soitto = null;
  }

  function tyhjennaKorostus() {
    for (const solmu of document.querySelectorAll(".kelaus-kohde, .kelaus-vanha")) {
      solmu.classList.remove("kelaus-kohde", "kelaus-vanha");
    }
  }

  function vaihdaNakyma(nakyma) {
    const koukut = laajennokset();
    if (koukut.vaihdaNakyma) {
      koukut.vaihdaNakyma(nakyma);
      return;
    }
    const ikk = ikkunat();
    if (ikk?.popup || ikk?.irrotettu?.(nakyma)) return;
    document.querySelector(`nav [data-nakyma="${nakyma}"]`)?.click();
  }

  function korosta(siirto, edellinen) {
    tyhjennaKorostus();
    const koukut = laajennokset();
    if (koukut.korosta) {
      koukut.korosta(siirto, edellinen, {vaihdaNakyma, tyhjennaKorostus});
      return;
    }
  }

  function nykyinenSiirto() {
    const historia = tila.data?.historia;
    if (!tila.aktiivinen || tila.positio < tila.ensimmainen) return null;
    if (!Array.isArray(historia) || tila.positio < 1) return null;
    return historia[tila.positio - 1] || null;
  }

  function paivitaViestitoast() {
    const laatikko = el("viestitoast");
    if (!laatikko) return;
    const siirto = tila.aktiivinen ? nykyinenSiirto() : null;
    if (siirto?.tyyppi !== "viesti") {
      laatikko.hidden = true;
      return;
    }
    const kayttaja = el("viestitoast-kayttaja");
    const teksti = el("viestitoast-teksti");
    if (kayttaja) kayttaja.textContent = siirto.kayttaja || siirto.tekija || "";
    if (teksti) teksti.textContent = siirto.teksti || "";
    laatikko.hidden = false;
  }

  function siirronTeksti(siirto) {
    const koukut = laajennokset();
    if (koukut.siirronTeksti) return koukut.siirronTeksti(siirto) || "";
    if (!siirto) return "";
    return siirto.tyyppi || "";
  }

  function paivitaPalkki() {
    const palkki = el("kelauspalkki");
    const teksti = el("kelausteksti");
    if (!palkki || !teksti) return;
    palkki.hidden = false;
    palkki.querySelector(".kelausnapit")?.removeAttribute("hidden");
    document.body.classList.add("kelaus-kaynnissa");
    const loppu = tila.positio >= tila.yhteensa;
    palkki.classList.toggle("kelaus-varoitus", Boolean(tila.varoitus));
    if (!tila.data) {
      teksti.textContent = gettext("Haetaan siirtoja…");
    } else if (tila.varoitus) {
      teksti.textContent = interpolate(
        gettext("Varoitus: siirtoa %s ei voitu kelata (%s). Jatka ohittaaksesi."),
        [tila.virhe_positio || tila.positio + 1, tila.varoitus],
      );
    } else if (tila.positio < tila.ensimmainen) {
      teksti.textContent = interpolate(
        gettext("Alkutilanne ennen uusia siirtoja (%s siirtoa tuotu)"),
        [tila.yhteensa - tila.ensimmainen + 1],
      );
    } else {
      const siirto = document.data?.historia?.[tila.positio - 1];
      teksti.textContent = interpolate(
        gettext("Siirto %s/%s: %s"),
        [tila.positio, tila.yhteensa, siirronTeksti(siirto)],
      );
    }
    const seuraavaNappi = el("kelaus-seuraava");
    if (seuraavaNappi) seuraavaNappi.disabled = loppu || tila.soitto !== null || tila.hakee;
    const soita = el("kelaus-soita");
    if (soita) {
      soita.disabled = loppu && tila.soitto === null;
      soita.textContent = tila.soitto !== null ? gettext("Tauko") : gettext("Pikakelaa");
    }
  }

  function paataKelausTapahtuma() {
    document.dispatchEvent(new CustomEvent("kelaus-paattyi", {
      detail: {ohitetut: tila.ohitetut.slice()},
    }));
  }

  function nayta() {
    piirra();
    const oletus = laajennokset().oletusNakyma;
    if (tila.positio >= tila.ensimmainen && !tila.varoitus) {
      korosta(document.data?.historia?.[tila.positio - 1], tila.edellinen);
    } else {
      tyhjennaKorostus();
      if (!tila.varoitus && oletus) vaihdaNakyma(oletus);
    }
    paivitaPalkki();
    paivitaViestitoast();
    ikkunat()?.lahetaKelaus?.(tilannekuva());
    if (tila.aktiivinen && tila.positio >= tila.yhteensa && !tila.varoitus) {
      paataKelausTapahtuma();
    }
  }

  function otaVastaus(vastaus, positio) {
    if (Array.isArray(vastaus.ohitetut)) {
      tila.ohitetut = vastaus.ohitetut.map(Number).filter((n) => n >= 1);
    }
    tila.edellinen = tila.data;
    if (vastaus.varoitus) {
      tila.positio = Number(vastaus.positio) || Math.max(0, positio - 1);
      tila.data = vastaus.data;
      tila.varoitus = vastaus.varoitus;
      tila.virhe_positio = Number(vastaus.virhe_positio) || positio;
      return "virhe";
    }
    tila.positio = positio;
    tila.data = vastaus.data;
    tila.varoitus = null;
    tila.virhe_positio = null;
    return true;
  }

  async function mene(positio, {ohitaVirheet = false} = {}) {
    if (tila.hakee || !tila.aktiivinen) return false;
    tila.hakee = true;
    paivitaPalkki();
    try {
      const vastaus = await hae(positio, {ohitaVirheet});
      if (!tila.aktiivinen) return false;
      const tulos = otaVastaus(vastaus, positio);
      tila.hakee = false;
      if (tulos === "virhe") pysaytaSoitto();
      nayta();
      if (tulos === true && positio < tila.yhteensa) {
        hae(positio + 1).catch(() => {});
      }
      return tulos;
    } catch (virhe) {
      pysaytaSoitto();
      const ruutu = el("virhe");
      if (ruutu) ruutu.textContent = virhe?.virhe || gettext("Kelaus epäonnistui.");
      return false;
    } finally {
      tila.hakee = false;
      if (tila.aktiivinen) paivitaPalkki();
    }
  }

  async function ohitaJaMene(positio) {
    if (!tila.ohitetut.includes(positio)) {
      tila.ohitetut = [...tila.ohitetut, positio];
    }
    valimuisti.clear();
    return mene(positio);
  }

  async function seuraava() {
    if (tila.positio >= tila.yhteensa) return false;
    const kohde = tila.positio + 1;
    const tulos = await mene(kohde);
    if (tulos === "virhe") {
      return (await ohitaJaMene(kohde)) === true;
    }
    return tulos === true;
  }

  function soittoAskel() {
    if (tila.soitto === null) return;
    seuraava().then((onnistui) => {
      if (tila.soitto === null) return;
      if (!onnistui || tila.positio >= tila.yhteensa || tila.varoitus) {
        pysaytaSoitto();
        paivitaPalkki();
        return;
      }
      const vali = nykyinenSiirto()?.tyyppi === "viesti" ? VIIESTIVALI : SOITTOVALI;
      tila.soitto = setTimeout(soittoAskel, vali);
    });
  }

  function soita() {
    if (!tila.aktiivinen) return;
    if (tila.soitto !== null) {
      pysaytaSoitto();
      paivitaPalkki();
      return;
    }
    if (tila.positio >= tila.yhteensa) return;
    tila.soitto = setTimeout(soittoAskel, 0);
    paivitaPalkki();
  }

  async function loppuun() {
    pysaytaSoitto();
    const yhteensa = tila.yhteensa;
    try {
      if (tila.aktiivinen && yhteensa > 0) {
        const vastaus = await document.toiminto.kelaus({
          positio: yhteensa,
          ohitetut: tila.ohitetut,
          ohita_virheet: true,
        });
        if (vastaus?.data) document.data = vastaus.data;
        if (Array.isArray(vastaus?.ohitetut)) {
          tila.ohitetut = vastaus.ohitetut.map(Number).filter((n) => n >= 1);
        }
      }
    } catch (_virhe) {
      /* Loppuun hypätään silti. */
    }
    const ohitetut = tila.ohitetut.slice();
    tila.aktiivinen = false;
    tila.data = null;
    tila.edellinen = null;
    tila.varoitus = null;
    tila.virhe_positio = null;
    valimuisti.clear();
    document.body.classList.remove("kelaus-kaynnissa");
    el("kelauspalkki")?.classList.remove("kelaus-varoitus");
    paivitaViestitoast();
    const palkki = el("kelauspalkki");
    if (palkki) palkki.hidden = true;
    tyhjennaKorostus();
    piirra();
    ikkunat()?.lahetaKelaus?.(tilannekuva());
    document.dispatchEvent(new CustomEvent("kelaus-paattyi", {
      detail: {ohitetut},
    }));
  }

  function tilannekuva() {
    return {
      aktiivinen: tila.aktiivinen && Boolean(tila.data),
      positio: tila.positio,
      ensimmainen: tila.ensimmainen,
      yhteensa: tila.yhteensa,
      data: tila.data,
      edellinen: tila.edellinen,
      varoitus: tila.varoitus,
      virhe_positio: tila.virhe_positio,
      ohitetut: tila.ohitetut.slice(),
    };
  }

  function peilaa(kuva) {
    const aktiivinen = Boolean(kuva?.aktiivinen && kuva.data);
    Object.assign(tila, {
      aktiivinen,
      positio: Number(kuva?.positio) || 0,
      ensimmainen: Number(kuva?.ensimmainen) || 0,
      yhteensa: Number(kuva?.yhteensa) || 0,
      data: aktiivinen ? kuva.data : null,
      edellinen: aktiivinen ? kuva.edellinen || null : null,
      varoitus: aktiivinen ? kuva.varoitus || null : null,
      virhe_positio: aktiivinen ? kuva.virhe_positio || null : null,
      ohitetut: Array.isArray(kuva?.ohitetut) ? kuva.ohitetut.slice() : [],
    });
    document.body.classList.toggle("kelaus-kaynnissa", aktiivinen);
    el("kelauspalkki")?.classList.toggle("kelaus-varoitus", Boolean(tila.varoitus));
    piirra();
    if (aktiivinen && tila.positio >= tila.ensimmainen && !tila.varoitus) {
      korosta(document.data?.historia?.[tila.positio - 1], tila.edellinen);
    } else {
      tyhjennaKorostus();
    }
    paivitaViestitoast();
  }

  function aloita({ensimmainen, yhteensa, varoitus}) {
    pysaytaSoitto();
    clearTimeout(tila.ilmoitus);
    valimuisti.clear();
    Object.assign(tila, {
      aktiivinen: true,
      ensimmainen: Number(ensimmainen),
      yhteensa: Number(yhteensa),
      positio: -1,
      data: null,
      edellinen: null,
      hakee: false,
      ohitetut: [],
      varoitus: varoitus || null,
      virhe_positio: varoitus ? Number(ensimmainen) : null,
    });
    paivitaPalkki();
    return mene(tila.ensimmainen - 1).then((ok) => {
      if (varoitus) {
        tila.varoitus = varoitus;
        tila.virhe_positio = Number(ensimmainen);
        paivitaPalkki();
        ikkunat()?.lahetaKelaus?.(tilannekuva());
      }
      return ok;
    });
  }

  function ilmoita(teksti) {
    if (tila.aktiivinen) return;
    const palkki = el("kelauspalkki");
    const kentta = el("kelausteksti");
    if (!palkki || !kentta) return;
    kentta.textContent = teksti;
    palkki.querySelector(".kelausnapit")?.setAttribute("hidden", "");
    palkki.classList.remove("kelaus-varoitus");
    palkki.hidden = false;
    clearTimeout(tila.ilmoitus);
    tila.ilmoitus = setTimeout(() => {
      if (!tila.aktiivinen) palkki.hidden = true;
    }, ILMOITUKSEN_KESTO);
  }

  function lukitutValitsin() {
    return laajennokset().lukitut || "";
  }

  function estaLukitut(tapahtuma) {
    if (!tila.aktiivinen) return;
    const lukitut = lukitutValitsin();
    if (!lukitut) return;
    if (tapahtuma.target?.closest?.(lukitut)) {
      tapahtuma.stopPropagation();
      tapahtuma.preventDefault?.();
    }
  }

  document.addEventListener("click", estaLukitut, true);
  document.addEventListener("contextmenu", estaLukitut, true);

  document.addEventListener("click", (tapahtuma) => {
    const kohde = tapahtuma.target;
    if (kohde?.closest?.("#kelaus-seuraava")) seuraava();
    else if (kohde?.closest?.("#kelaus-soita")) soita();
    else if (kohde?.closest?.("#kelaus-loppuun")) loppuun();
  });

  const api = {
    aktiivinen: () => tila.aktiivinen,
    data: () => tila.data,
    aloita,
    seuraava,
    soita,
    loppuun,
    ilmoita,
    tilannekuva,
    peilaa,
  };
  ns.kelaus = api;

  // Yhteensopivuus: sama API SurveyParty-nimiavaruudessa.
  const sp = root.SurveyParty = root.SurveyParty || {};
  sp.kelaus = api;
})(window);
