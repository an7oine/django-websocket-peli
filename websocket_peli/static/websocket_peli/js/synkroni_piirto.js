(function () {
  "use strict";

  // Synkroni ei paikkaa DOM:ia: sivu piirtää document.data:sta itse.
  document.addEventListener("DOMContentLoaded", () => {
    const synkroni = document.synkroni;
    if (!synkroni) return;
    synkroni.paivitaKaikki = false;
    synkroni._poimiMuuttuneetSolmut = () => [];
  });
})();
