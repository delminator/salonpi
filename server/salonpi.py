#!/usr/bin/env python3
"""salonpi — le petit serveur du Raspberry Pi.

Il pilote l'ampli, les prises connectées, la télé (HDMI-CEC) et le bandeau LED,
et sert la page web utilisée par le téléphone.

Aucune dépendance à installer : uniquement la bibliothèque standard de Python.
(Le bandeau LED, lui, demande une bibliothèque en plus : voir le chapitre 8.)

Lancer en mode simulation (sans aucun matériel) :
    python3 salonpi.py --simulation
Lancer pour de vrai (lit config.toml à côté du script) :
    python3 salonpi.py
"""
import argparse
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "0.1.0"
ICI = Path(__file__).resolve().parent
DOSSIER_WEB = ICI.parent / "web"


def log(*morceaux):
    print(time.strftime("%H:%M:%S"), *morceaux, flush=True)


# ============================================================================
#  Les "pilotes" : un petit objet par type de matériel.
#  Chacun a une version "simulation" qui ne fait qu'écrire dans le journal.
# ============================================================================

class Prise:
    """Une prise connectée (Shelly Gen2/Gen3 ou simulation)."""

    def __init__(self, conf):
        self.id = conf["id"]
        self.nom = conf.get("nom", self.id)
        self.type = conf.get("type", "simulation")
        self.adresse = conf.get("adresse", "")
        self.allumee = False

    def _shelly(self, methode, **params):
        # API locale Shelly : http://IP/rpc/Switch.Set?id=0&on=true
        requete = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"http://{self.adresse}/rpc/{methode}?{requete}"
        with urllib.request.urlopen(url, timeout=3) as reponse:
            return json.load(reponse)

    def changer(self, allumer):
        if self.type == "shelly":
            self._shelly("Switch.Set", id=0, on=str(allumer).lower())
        else:
            log(f"[simulation] prise « {self.nom} » →", "ON" if allumer else "OFF")
        self.allumee = allumer

    def lire(self):
        if self.type == "shelly":
            try:
                self.allumee = bool(self._shelly("Switch.GetStatus", id=0)["output"])
            except (OSError, KeyError, ValueError) as e:
                log(f"prise « {self.nom} » injoignable : {e}")
        return {"id": self.id, "nom": self.nom, "allumee": self.allumee}


class Infrarouge:
    """Rejoue des codes appris avec  ir-ctl --receive=fichier.txt"""

    def __init__(self, conf, simulation):
        self.peripherique = conf.get("peripherique", "/dev/lirc0")
        self.dossier = ICI / conf.get("dossier_codes", "ir-codes")
        self.simulation = simulation

    def existe(self, nom_code):
        return (self.dossier / f"{nom_code}.txt").exists()

    def envoyer(self, nom_code):
        fichier = self.dossier / f"{nom_code}.txt"
        if self.simulation:
            log(f"[simulation] infrarouge → {nom_code}")
            return
        if not fichier.exists():
            raise FileNotFoundError(f"code infrarouge manquant : {fichier}")
        subprocess.run(["ir-ctl", "-d", self.peripherique, f"--send={fichier}"],
                       check=True, timeout=5)


class Tele:
    """La télé, en infrarouge (ir-ctl) ou en HDMI-CEC (cec-ctl, paquet v4l-utils)."""

    def __init__(self, conf, ir):
        self.mode = conf.get("mode", "simulation")   # "simulation", "ir" ou "cec"
        self.peripherique = conf.get("peripherique", "/dev/cec0")
        self.minutes = float(conf.get("anti_veille_minutes", 0))
        self.anti_veille = self.minutes > 0
        self.dernier_reveil = None
        self.ir = ir

    def _cec(self, *args):
        if self.mode != "cec":
            log("[simulation] cec-ctl", *args)
            return
        subprocess.run(["cec-ctl", "-d", self.peripherique, "--playback", *args],
                       check=True, timeout=10, capture_output=True)

    def _ir(self, *noms):
        # Envoie le premier code qui existe : par exemple "tele_allumer" si la
        # télécommande a une touche dédiée, sinon "tele_power" (qui bascule).
        for nom in noms:
            if self.ir.existe(nom):
                return self.ir.envoyer(nom)
        return self.ir.envoyer(noms[-1])

    def allumer(self):
        if self.mode == "ir":
            return self._ir("tele_allumer", "tele_power")
        self._cec("--to", "0", "--image-view-on")

    def eteindre(self):
        if self.mode == "ir":
            return self._ir("tele_eteindre", "tele_power")
        self._cec("--to", "0", "--standby")

    def reveiller(self):
        if self.mode == "ir":
            # Une touche sans effet visible (voir le chapitre 3) : la télé croit
            # qu'on s'en sert, et son minuteur de mise en veille repart de zéro.
            self.ir.envoyer("tele_reveil")
        else:
            # En CEC : demande discrète "quel est ton état ?". Sur certaines
            # télés, ça suffit à repousser la mise en veille (chapitre 4).
            self._cec("--to", "0", "--give-device-power-status")
        self.dernier_reveil = time.strftime("%H:%M")

    def boucle_anti_veille(self):
        while True:
            time.sleep(max(self.minutes, 1) * 60)
            if self.anti_veille:
                try:
                    self.reveiller()
                except (OSError, subprocess.SubprocessError) as e:
                    log("anti-veille : échec", e)


class Leds:
    """Le bandeau LED. En simulation, on se contente de retenir l'état."""

    def __init__(self, conf):
        self.mode = conf.get("mode", "simulation")
        self.nombre = int(conf.get("nombre", 60))
        self.luminosite = float(conf.get("luminosite", 0.3))
        self.bandeau = None
        self.flash_jusqua = 0.0
        self.flash_couleur = (0, 0, 0)
        if self.mode == "spi":
            try:
                import board          # bibliothèques Adafruit, voir chapitre 8
                import neopixel_spi
                self.bandeau = neopixel_spi.NeoPixel_SPI(
                    board.SPI(), self.nombre, brightness=self.luminosite,
                    auto_write=False, pixel_order=neopixel_spi.GRB)
            except Exception as e:      # noqa: BLE001 — on veut continuer quoi qu'il arrive
                log("LED : impossible d'ouvrir le bandeau, passage en simulation :", e)
                self.mode = "simulation"

    def notifier(self, couleur, secondes=2.0):
        self.flash_couleur = couleur
        self.flash_jusqua = time.time() + secondes

    def afficher_vu(self, gauche, droite):
        """Le VU-mètre : la moitié gauche du bandeau pour le canal gauche,
        la moitié droite pour le canal droit, en partant du centre."""
        if self.bandeau is None:
            return
        n = self.nombre
        moitie = n // 2
        if time.time() < self.flash_jusqua:
            self.bandeau.fill(self.flash_couleur)
        else:
            for i in range(moitie):
                fraction = i / max(moitie - 1, 1)          # 0 au centre, 1 au bord
                couleur = (int(255 * fraction), int(255 * (1 - fraction)), 0)  # vert → rouge
                self.bandeau[moitie - 1 - i] = couleur if fraction <= gauche else (0, 0, 0)
                self.bandeau[moitie + i] = couleur if fraction <= droite else (0, 0, 0)
        self.bandeau.show()


# ============================================================================
#  L'état global et les "événements" envoyés en direct aux navigateurs (SSE)
# ============================================================================

class Salon:
    def __init__(self, conf, simulation):
        self.conf = conf
        self.simulation = simulation
        if simulation:   # en simulation, tout le matériel devient simulé
            for p in conf.get("prises", []):
                p["type"] = "simulation"
            conf.setdefault("tele", {})["mode"] = "simulation"
            conf.setdefault("leds", {})["mode"] = "simulation"
            conf.setdefault("ampli", {}).update(alimentation="simulation", volume="simulation")
        self.jeton = conf.get("serveur", {}).get("jeton", "")
        self.ampli = conf.get("ampli", {})
        self.ampli_allume = False
        self.ampli_volume = 30           # volume simulé (0–100)
        self.prises = {p["id"]: Prise(p) for p in conf.get("prises", [])}
        ir_utile = "ir" in (self.ampli.get("alimentation"), self.ampli.get("volume"),
                            conf.get("tele", {}).get("mode"))
        self.ir = Infrarouge(conf.get("ir", {}), simulation or not ir_utile)
        self.tele = Tele(conf.get("tele", {}), self.ir)
        self.leds = Leds(conf.get("leds", {}))
        self.pc_url = conf.get("pc", {}).get("url", "").rstrip("/")
        self.vu = (0.0, 0.0)
        self.vu_recu = 0.0
        self.notifications = []           # les dernières notifications
        self.abonnes = []                 # files d'attente des navigateurs connectés
        self.verrou = threading.Lock()

    # --- diffusion en direct ---------------------------------------------
    def diffuser(self, evenement, donnees):
        message = f"event: {evenement}\ndata: {json.dumps(donnees)}\n\n".encode()
        with self.verrou:
            for file in list(self.abonnes):
                try:
                    file.put_nowait(message)
                except queue.Full:
                    pass

    # --- l'ampli ------------------------------------------------------------
    def ampli_alimentation(self, allumer):
        mode = self.ampli.get("alimentation", "simulation")
        if mode.startswith("prise:"):
            self.prises[mode.split(":", 1)[1]].changer(allumer)
        elif mode == "ir":
            if allumer != self.ampli_allume:   # en IR, "power" bascule : on ne l'envoie que si besoin
                self.ir.envoyer("power")
        else:
            log("[simulation] ampli →", "ON" if allumer else "OFF")
        self.ampli_allume = allumer

    def ampli_volume_pas(self, pas):
        mode = self.ampli.get("volume", "simulation")
        if mode == "ir":
            for _ in range(abs(pas)):
                self.ir.envoyer("vol_plus" if pas > 0 else "vol_moins")
                time.sleep(0.15)
        elif mode == "aucun":
            return self.pc_volume_pas(pas * 2)
        else:
            log(f"[simulation] volume ampli {pas:+d}")
        self.ampli_volume = max(0, min(100, self.ampli_volume + pas))
        return None

    # --- le PC -----------------------------------------------------------------
    def pc(self, chemin, donnees=None):
        if not self.pc_url:
            raise OSError("aucun PC configuré ([pc] url)")
        corps = None if donnees is None else json.dumps(donnees).encode()
        req = urllib.request.Request(self.pc_url + chemin, data=corps,
                                     headers={"Content-Type": "application/json",
                                              "X-Jeton": self.jeton})
        with urllib.request.urlopen(req, timeout=2) as reponse:
            return json.load(reponse)

    def pc_volume_pas(self, pas):
        return self.pc("/volume", {"pas": pas})

    # --- notifications -----------------------------------------------------
    def notifier(self, texte, couleur="#00aaff", source="?"):
        rgb = tuple(int(couleur.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        notif = {"texte": texte[:200], "couleur": couleur, "source": source,
                 "heure": time.strftime("%H:%M")}
        self.notifications = ([notif] + self.notifications)[:20]
        self.leds.notifier(rgb)
        self.diffuser("notification", notif)
        log("notification :", texte)

    # --- état complet ----------------------------------------------------------
    def etat(self):
        pc = {"en_ligne": False}
        if self.pc_url:
            try:
                pc = {"en_ligne": True, **self.pc("/etat")}
            except (OSError, ValueError):
                pass
        return {
            "version": VERSION,
            "simulation": self.simulation,
            "ampli": {"nom": self.ampli.get("nom", "Ampli"), "allume": self.ampli_allume,
                      "volume": self.ampli_volume,
                      "volume_mode": self.ampli.get("volume", "simulation")},
            "prises": [p.lire() for p in self.prises.values()],
            "tele": {"anti_veille": self.tele.anti_veille,
                     "dernier_reveil": self.tele.dernier_reveil},
            "pc": pc,
            "vu_actif": time.time() - self.vu_recu < 2,
            "notifications": self.notifications[:5],
        }

    # --- le VU-mètre : reçu du PC en UDP, ~30 fois par seconde ---------------
    def ecouter_vu(self, port):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", port))
        dernier_envoi = 0.0
        log(f"VU-mètre : écoute UDP sur le port {port}")
        while True:
            paquet, _ = sock.recvfrom(256)
            try:
                d = json.loads(paquet)
                if d.get("jeton") != self.jeton:
                    continue
                g, dr = float(d["g"]), float(d["d"])
            except (ValueError, KeyError, TypeError):
                continue
            self.vu, self.vu_recu = (g, dr), time.time()
            self.leds.afficher_vu(g, dr)
            if self.vu_recu - dernier_envoi > 0.05:       # au plus 20 fois/s vers les navigateurs
                dernier_envoi = self.vu_recu
                self.diffuser("vu", {"g": round(g, 3), "d": round(dr, 3)})


# ============================================================================
#  Le serveur web
# ============================================================================

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript",
         ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png",
         ".webmanifest": "application/manifest+json"}


def creer_gestionnaire(salon):
    class Gestionnaire(BaseHTTPRequestHandler):
        server_version = f"salonpi/{VERSION}"

        def log_message(self, fmt, *args):   # journal HTTP plus discret
            pass

        # --- utilitaires ---
        def repondre(self, code, donnees):
            corps = json.dumps(donnees, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def autorise(self):
            from urllib.parse import parse_qs, urlparse
            jeton = self.headers.get("X-Jeton") or \
                parse_qs(urlparse(self.path).query).get("jeton", [""])[0]
            return bool(salon.jeton) and jeton == salon.jeton

        def corps_json(self):
            taille = int(self.headers.get("Content-Length", 0) or 0)
            if taille > 10_000:
                raise ValueError("requête trop grosse")
            return json.loads(self.rfile.read(taille) or b"{}")

        # --- GET : fichiers de la page web, état, flux en direct ---
        def do_GET(self):
            chemin = self.path.split("?", 1)[0]
            if chemin.startswith("/api/"):
                if not self.autorise():
                    return self.repondre(401, {"erreur": "jeton invalide"})
                if chemin == "/api/etat":
                    return self.repondre(200, salon.etat())
                if chemin == "/api/direct":
                    return self.flux_direct()
                return self.repondre(404, {"erreur": "inconnu"})
            # fichiers statiques
            if chemin == "/":
                chemin = "/index.html"
            fichier = (DOSSIER_WEB / chemin.lstrip("/")).resolve()
            if DOSSIER_WEB.resolve() not in fichier.parents or not fichier.is_file():
                self.send_error(404)
                return
            contenu = fichier.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES.get(fichier.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(contenu)))
            self.end_headers()
            self.wfile.write(contenu)

        def flux_direct(self):
            """Server-Sent Events : le navigateur reste connecté et reçoit
            le VU-mètre et les notifications au fil de l'eau."""
            file = queue.Queue(maxsize=50)
            with salon.verrou:
                salon.abonnes.append(file)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                while True:
                    try:
                        message = file.get(timeout=15)
                    except queue.Empty:
                        message = b": ping\n\n"      # garde la connexion ouverte
                    self.wfile.write(message)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with salon.verrou:
                    salon.abonnes.remove(file)

        # --- POST : les actions ---
        def do_POST(self):
            if not self.autorise():
                return self.repondre(401, {"erreur": "jeton invalide"})
            try:
                d = self.corps_json()
                chemin = self.path.split("?", 1)[0]
                if chemin == "/api/ampli/alimentation":
                    allumer = (not salon.ampli_allume) if d.get("allumer") == "basculer" \
                        else bool(d.get("allumer"))
                    salon.ampli_alimentation(allumer)
                elif chemin == "/api/ampli/volume":
                    salon.ampli_volume_pas(int(d.get("pas", 0)))
                elif chemin.startswith("/api/prise/"):
                    prise = salon.prises[chemin.rsplit("/", 1)[1]]
                    allumer = (not prise.allumee) if d.get("allumer") == "basculer" \
                        else bool(d.get("allumer"))
                    prise.changer(allumer)
                elif chemin == "/api/tele":
                    action = d.get("action")
                    if action == "allumer":
                        salon.tele.allumer()
                    elif action == "eteindre":
                        salon.tele.eteindre()
                    elif action == "reveiller":
                        salon.tele.reveiller()
                    elif action == "anti_veille":
                        salon.tele.anti_veille = bool(d.get("actif"))
                    else:
                        raise ValueError("action télé inconnue")
                elif chemin == "/api/pc/volume":
                    return self.repondre(200, salon.pc("/volume", d))
                elif chemin == "/api/notification":
                    salon.notifier(str(d.get("texte", "")), d.get("couleur", "#00aaff"),
                                   d.get("source", "?"))
                else:
                    return self.repondre(404, {"erreur": "inconnu"})
                self.repondre(200, {"ok": True})
            except KeyError as e:
                self.repondre(404, {"erreur": f"introuvable : {e}"})
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                self.repondre(400, {"erreur": str(e)})

    return Gestionnaire


def main():
    parser = argparse.ArgumentParser(description="Serveur salonpi")
    parser.add_argument("--config", default=str(ICI / "config.toml"))
    parser.add_argument("--simulation", action="store_true",
                        help="aucun matériel : tout est simulé")
    args = parser.parse_args()

    chemin = Path(args.config)
    if not chemin.exists():
        exemple = ICI / "config.example.toml"
        if not args.simulation:
            sys.exit(f"Pas de configuration : {chemin}\n"
                     f"  → cp {exemple} {chemin}  puis modifie-le.")
        chemin = exemple
    conf = tomllib.loads(chemin.read_text(encoding="utf-8"))
    if args.simulation and os.environ.get("SALONPI_JETON"):
        conf.setdefault("serveur", {})["jeton"] = os.environ["SALONPI_JETON"]

    salon = Salon(conf, args.simulation)
    if salon.jeton in ("", "change-moi") and not args.simulation:
        sys.exit("Choisis un vrai jeton dans config.toml ([serveur] jeton).")

    port = int(conf.get("serveur", {}).get("port", 8780))
    port_vu = int(conf.get("serveur", {}).get("port_vu", 8791))
    threading.Thread(target=salon.ecouter_vu, args=(port_vu,), daemon=True).start()
    threading.Thread(target=salon.tele.boucle_anti_veille, daemon=True).start()

    serveur = ThreadingHTTPServer(("0.0.0.0", port), creer_gestionnaire(salon))
    serveur.daemon_threads = True
    mode = " (SIMULATION)" if args.simulation else ""
    log(f"salonpi {VERSION}{mode} → http://{socket.gethostname()}.local:{port}/")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        log("au revoir !")


if __name__ == "__main__":
    main()
