(function (root) {
  "use strict";

  /*
   * Käynnistää kelauksen data.pikakelaus- / data-pikakelaus-*-kentistä
   * ja kutsuu naky-toimintoa kelauksen päätyttyä.
   */

  const ns = root.WebsocketPeli = root.WebsocketPeli || {};
  const sp = root.SurveyParty = root.SurveyParty || {};

  let kelausAvain = "";
  let kelausNaky = false;

  function kelausApi() {
    return ns.kelaus || sp.kelaus;
  }

  function popup() {
    return ns.ikkunat?.popup || sp.ikkunat?.popup;
  }

  function kaynnistaPikakelaus(kohde) {
    if (popup()) return;
    if (!kohde || kohde.ensimmainen == null || kohde.yhteensa == null) return;
    const avain = `${kohde.tunniste || "avaus"}:${kohde.ensimmainen}:${kohde.yhteensa}`;
    if (avain === kelausAvain) return;
    kelausAvain = avain;
    kelausNaky = false;
    kelausApi()?.aloita({
      ensimmainen: Number(kohde.ensimmainen),
      yhteensa: Number(kohde.yhteensa),
      varoitus: kohde.varoitus || "",
    });
  }

  document.addEventListener("data-paivitetty", () => {
    if (document.data?.pikakelaus) kaynnistaPikakelaus(document.data.pikakelaus);
  });

  document.addEventListener("yhteys-avattu", () => {
    const alku = document.body.dataset.pikakelausAlku;
    const loppu = document.body.dataset.pikakelausLoppu;
    if (!alku || !loppu) return;
    kaynnistaPikakelaus({
      ensimmainen: Number(alku),
      yhteensa: Number(loppu),
      varoitus: document.body.dataset.pikakelausVaroitus || "",
      tunniste: document.body.dataset.pikakelausTunniste || "avaus",
    });
  });

  document.addEventListener("kelaus-paattyi", (tapahtuma) => {
    if (kelausNaky || !kelausAvain) return;
    kelausNaky = true;
    const ohitetut = tapahtuma?.detail?.ohitetut || [];
    document.toiminto?.naky?.({ohitetut}).then((vastaus) => {
      if (vastaus?.data) {
        document.data = vastaus.data;
        document.dispatchEvent(new Event("data-paivitetty"));
      }
    }).catch(() => {});
  });

  ns.pikakelaus = {kaynnista: kaynnistaPikakelaus};
})(window);
