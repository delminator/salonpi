// salonpi — la page du téléphone.
// Elle parle au Pi avec fetch() (actions) et reçoit le VU-mètre en direct (EventSource).
"use strict";

const $ = (id) => document.getElementById(id);
// Le jeton peut arriver dans l'adresse : http://salonpi.local:8780/#jeton=XXX
// (pratique avec un QR code). La partie après # n'est jamais envoyée au serveur.
const depuisAdresse = new URLSearchParams(location.hash.slice(1)).get("jeton");
if (depuisAdresse) {
  localStorage.setItem("salonpi-jeton", depuisAdresse);
  history.replaceState(null, "", location.pathname);
}
let jeton = localStorage.getItem("salonpi-jeton") || "";
let etat = null;

// ---------- petits utilitaires ----------
function bulle(texte) {
  const b = $("bulle");
  b.textContent = texte;
  b.classList.add("visible");
  clearTimeout(bulle.minuteur);
  bulle.minuteur = setTimeout(() => b.classList.remove("visible"), 2500);
}

async function api(chemin, donnees) {
  const options = { headers: { "X-Jeton": jeton } };
  if (donnees !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(donnees);
  }
  const reponse = await fetch("/api/" + chemin, options);
  if (reponse.status === 401) { demanderJeton(); throw new Error("jeton invalide"); }
  const json = await reponse.json();
  if (!reponse.ok) throw new Error(json.erreur || reponse.statusText);
  return json;
}

async function action(chemin, donnees) {
  try {
    await api(chemin, donnees);
    await rafraichir();
  } catch (e) {
    bulle("⚠️ " + e.message);
  }
}

function demanderJeton() {
  const d = $("dialogue-jeton");
  if (d.open) return;
  d.showModal();
  d.addEventListener("close", () => {
    jeton = $("jeton").value.trim();
    localStorage.setItem("salonpi-jeton", jeton);
    demarrer();
  }, { once: true });
}

// ---------- affichage de l'état ----------
function afficher() {
  if (!etat) return;
  const a = etat.ampli;
  $("ampli-nom").textContent = a.nom + (etat.simulation ? " (simulation)" : "");
  const bouton = $("ampli-power");
  bouton.textContent = a.allume ? "⏻ Éteindre" : "⏻ Allumer";
  bouton.classList.toggle("allume", a.allume);
  $("ampli-volume").textContent = a.volume_mode === "aucun" ? "PC" : a.volume;

  const pc = etat.pc;
  $("pc-etat").textContent = pc.en_ligne ? "" : "— hors ligne";
  $("pc-volume").disabled = !pc.en_ligne;
  if (pc.en_ligne && document.activeElement !== $("pc-volume")) {
    $("pc-volume").value = pc.volume;
  }
  $("pc-valeur").textContent = pc.en_ligne ? pc.volume + (pc.muet ? " 🔇" : "") : "–";

  const conteneur = $("prises");
  conteneur.replaceChildren(...etat.prises.map((p) => {
    const b = document.createElement("button");
    b.textContent = (p.allumee ? "💡 " : "⭘ ") + p.nom;
    b.classList.toggle("allume", p.allumee);
    b.onclick = () => action("prise/" + encodeURIComponent(p.id), { allumer: "basculer" });
    return b;
  }));

  $("anti-veille").checked = etat.tele.anti_veille;
  $("notifs").replaceChildren(...etat.notifications.map(ajouterNotif));
  afficherCopains(etat.copains);
}

// Un copain par ligne : « 🟢 Steam — joue à … » ou « ⚫ hors ligne »
function afficherCopains(copains) {
  $("carte-copains").hidden = !copains || copains.length === 0;
  if (!copains) return;
  $("copains").replaceChildren(...copains.map((c) => {
    const li = document.createElement("li");
    const services = ["steam", "discord"].filter((s) => c[s] && c[s].en_ligne).map((s) =>
      (s === "steam" ? "Steam" : "Discord") + (c[s].jeu ? ` (joue à ${c[s].jeu})` : ""));
    li.textContent = `${services.length ? "🟢" : "⚫"} ${c.nom} — ${services.join(", ") || "hors ligne"}`;
    return li;
  }));
}

function ajouterNotif(n) {
  const li = document.createElement("li");
  li.style.borderColor = n.couleur;
  li.textContent = `${n.heure} — ${n.texte}`;
  return li;
}

async function rafraichir() {
  try {
    etat = await api("etat");
    afficher();
  } catch (e) {
    $("connexion").classList.remove("ok");
  }
}

// ---------- le VU-mètre ----------
const vu = { g: 0, d: 0, crete_g: 0, crete_d: 0 };

function dessinerVu() {
  const c = $("vu");
  const ctx = c.getContext("2d");
  const L = c.width, H = c.height, h = H / 2 - 6;
  ctx.clearRect(0, 0, L, H);
  [[vu.g, vu.crete_g, 4], [vu.d, vu.crete_d, H / 2 + 2]].forEach(([niveau, crete, y]) => {
    const degrade = ctx.createLinearGradient(0, 0, L, 0);
    degrade.addColorStop(0, "#19c37d");
    degrade.addColorStop(0.7, "#ffd23f");
    degrade.addColorStop(1, "#ff5c5c");
    ctx.fillStyle = degrade;
    ctx.fillRect(0, y, L * niveau, h);
    ctx.fillStyle = "#fff";
    ctx.fillRect(L * crete - 2, y, 3, h);
  });
  // les crêtes redescendent doucement
  vu.crete_g = Math.max(vu.g, vu.crete_g - 0.006);
  vu.crete_d = Math.max(vu.d, vu.crete_d - 0.006);
  requestAnimationFrame(dessinerVu);
}

// ---------- le direct (SSE) ----------
let flux = null;
function brancherDirect() {
  if (flux) flux.close();
  flux = new EventSource("/api/direct?jeton=" + encodeURIComponent(jeton));
  flux.onopen = () => $("connexion").classList.add("ok");
  flux.onerror = () => $("connexion").classList.remove("ok");
  flux.addEventListener("vu", (e) => {
    const d = JSON.parse(e.data);
    vu.g = d.g; vu.d = d.d;
    $("vu-info").textContent = "";
  });
  flux.addEventListener("copains", (e) => afficherCopains(JSON.parse(e.data)));
  flux.addEventListener("notification", (e) => {
    const n = JSON.parse(e.data);
    bulle("🔔 " + n.texte);
    $("notifs").prepend(ajouterNotif(n));
  });
}

// ---------- l'aperçu du bandeau (10 images/s, seulement quand il est ouvert) ----------
setInterval(async () => {
  if (!$("apercu").open || document.hidden || !jeton) return;
  try {
    const { image } = await api("leds");
    const b = $("bandeau");
    if (b.children.length !== image.length) {
      b.replaceChildren(...image.map(() => document.createElement("span")));
    }
    image.forEach((c, i) => { b.children[i].style.background = c; });
  } catch { /* le Pi est injoignable : on réessaie juste après */ }
}, 100);

// ---------- les boutons ----------
$("ampli-power").onclick = () => action("ampli/alimentation", { allumer: "basculer" });
document.querySelectorAll("[data-volume]").forEach((b) => {
  b.onclick = () => action("ampli/volume", { pas: Number(b.dataset.volume) });
});
document.querySelectorAll("[data-tele]").forEach((b) => {
  b.onclick = () => action("tele", { action: b.dataset.tele });
});
$("anti-veille").onchange = (e) => action("tele", { action: "anti_veille", actif: e.target.checked });
$("pc-volume").onchange = (e) => action("pc/volume", { valeur: Number(e.target.value) });
$("pc-muet").onclick = () => action("pc/volume", { muet: "basculer" });
$("form-notif").onsubmit = (e) => {
  e.preventDefault();
  const texte = $("notif-texte").value.trim();
  if (!texte) return;
  action("notification", { texte, couleur: $("notif-couleur").value, source: "téléphone" });
  $("notif-texte").value = "";
};

// ---------- démarrage ----------
function demarrer() {
  if (!jeton) return demanderJeton();
  rafraichir();
  brancherDirect();
}
setInterval(rafraichir, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) rafraichir(); });
requestAnimationFrame(dessinerVu);
demarrer();
