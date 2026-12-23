#!/usr/bin/env python3
"""salonpi — le petit serveur du Raspberry Pi.

Il pilote l'ampli, les prises connectées, la télé (infrarouge ou HDMI-CEC), le
bandeau LED, surveille si les copains sont en ligne (Steam, Discord),
et sert la page web utilisée par le téléphone.

Aucune dépendance à installer : uniquement la bibliothèque standard de Python.
(Le bandeau LED, lui, demande une bibliothèque en plus : voir le chapitre 8.)

Lancer en mode simulation (sans aucun matériel) :
    python3 salonpi.py --simulation
Lancer pour de vrai (lit config.toml à côté du script) :
    python3 salonpi.py
"""
import argparse
import colorsys
import math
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

VERSION = "0.2.0"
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


def hex_vers_rgb(couleur):
    couleur = couleur.lstrip("#")
    return tuple(int(couleur[i:i + 2], 16) for i in (0, 2, 4))


def melanger(c1, c2, t):
    """Mélange deux couleurs : t=0 → c1, t=1 → c2."""
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def attenuer(c, t):
    return tuple(int(v * t) for v in c)


class Leds:
    """Le bandeau LED.

    Une boucle dessine ~30 images par seconde. À chaque image, on choisit
    QUOI afficher, par ordre de priorité :
      1. un flash de notification ;
      2. l'animation « un copain arrive » (Steam / Discord) ;
      3. la barre qui se remplit au démarrage (du Pi ou du PC) ou se vide à l'extinction du PC ;
      4. le VU-mètre, si du son sort du PC ;
      5. la barre de chargement (un téléchargement Steam sur le PC, par exemple) ;
      6. sinon : bandeau éteint, sauf de petits témoins pour les copains en ligne.
    En simulation, rien n'est allumé mais tout est calculé (pratique pour tester).
    """

    FPS = 30

    def __init__(self, conf):
        self.mode = conf.get("mode", "simulation")
        self.nombre = int(conf.get("nombre", 60))
        self.luminosite = float(conf.get("luminosite", 0.3))
        self.bandeau = None
        self.flash = None            # (couleur, début, durée)
        self.arrivee = None          # (couleur, début)
        self.vu = (0.0, 0.0)
        self.vu_recu = 0.0
        self.progression = None      # None, ou (valeur 0–1 ou None si inconnue, couleur, reçue à)
        self.temoins = []            # couleurs des copains en ligne
        # Couleurs de la barre de chargement :
        #   "unie"        = la couleur envoyée (bleu Steam pour les téléchargements)
        #   "arc-en-ciel" = toutes les couleurs, qui défilent doucement
        #   ["#ff0000", "#0000ff", …] = un dégradé entre ces couleurs, de gauche à droite
        barre = conf.get("barre", "unie")
        self.barre = [hex_vers_rgb(c) for c in barre] if isinstance(barre, list) else barre
        self.image = [(0, 0, 0)] * self.nombre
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
        # Au démarrage : une barre de chargement qui se remplit en 2 secondes.
        self.demarrage = time.time()
        self.extinction = 0.0

    # --- ce que le reste du programme appelle --------------------------------
    def notifier(self, couleur, secondes=2.0):
        self.flash = (couleur, time.time(), secondes)

    def copain_arrive(self, couleur, couleur_copain=None):
        """couleur = celle du service (Steam, Discord) ; couleur_copain = celle
        choisie pour ce copain dans config.toml, s'il en a une."""
        self.arrivee = (couleur, couleur_copain or couleur, time.time())

    def afficher_vu(self, gauche, droite):
        self.vu, self.vu_recu = (gauche, droite), time.time()

    def regler_progression(self, valeur, couleur=(0, 120, 255)):
        """valeur entre 0 et 1, None = « ça charge » sans savoir combien, ou
        progression = False pour arrêter."""
        if valeur is False:
            self.progression = None
        else:
            self.progression = (valeur, couleur, time.time())

    # --- les effets -------------------------------------------------------------
    def _couleur_barre(self, i, couleur, t):
        """La couleur de la LED n° i dans la barre de chargement."""
        n = self.nombre
        if self.barre == "arc-en-ciel":
            teinte = (i / n + t * 0.05) % 1.0          # défile doucement
            return tuple(int(v * 255) for v in colorsys.hsv_to_rgb(teinte, 1.0, 1.0))
        if isinstance(self.barre, list) and self.barre:
            if len(self.barre) == 1:
                return self.barre[0]
            position = i / max(n - 1, 1) * (len(self.barre) - 1)
            k = min(int(position), len(self.barre) - 2)
            return melanger(self.barre[k], self.barre[k + 1], position - k)
        return couleur

    def _barre(self, valeur, couleur, t):
        """La barre de chargement : elle se remplit de gauche à droite, avec un
        reflet brillant qui la parcourt. Si valeur est None (on ne sait pas
        combien il reste), un petit segment fait des allers-retours."""
        n = self.nombre
        couleurs = [self._couleur_barre(i, couleur, t) for i in range(n)]
        if valeur is None:
            centre = (n - 1) * (0.5 - 0.5 * math.cos(t * 2.0))
            return [melanger(attenuer(c, 0.06), c, max(0.0, 1 - abs(i - centre) / 4))
                    for i, c in enumerate(couleurs)]
        plein = valeur * n
        reflet = (t * n * 0.6) % max(plein, 1)
        image = []
        for i, c in enumerate(couleurs):
            fond = attenuer(c, 0.06)            # la partie vide, à peine allumée
            if i + 1 <= plein:
                brillance = max(0.0, 1 - abs(i - reflet) / 3)
                image.append(melanger(c, (255, 255, 255), 0.5 * brillance))
            elif i < plein:                     # la LED du bout, à moitié remplie
                image.append(melanger(fond, c, plein - i))
            else:
                image.append(fond)
        return image

    def _vu(self):
        n = self.nombre
        moitie = n // 2
        gauche, droite = self.vu
        image = [(0, 0, 0)] * n
        for i in range(moitie):
            fraction = i / max(moitie - 1, 1)          # 0 au centre, 1 au bord
            couleur = (int(255 * fraction), int(255 * (1 - fraction)), 0)  # vert → rouge
            if fraction <= gauche:
                image[moitie - 1 - i] = couleur
            if fraction <= droite:
                image[moitie + i] = couleur
        return image

    def _arrivee(self, couleur, couleur_copain, age):
        """Deux comètes partent des bords : celle de gauche dans la couleur du
        service (Steam, Discord), celle de droite dans la couleur du copain.
        Elles se croisent, puis le bandeau « respire » une fois, en dégradé
        de l'une à l'autre."""
        n = self.nombre
        if age < 1.5:
            tete = age / 1.5 * (n - 1)
            image = [(0, 0, 0)] * n
            for i in range(n):
                gauche = attenuer(couleur, max(0.0, 1 - (tete - i) / 6)) if i <= tete else (0, 0, 0)
                j = n - 1 - i                              # distance depuis le bord droit
                droite = attenuer(couleur_copain, max(0.0, 1 - (tete - j) / 6)) if j <= tete else (0, 0, 0)
                image[i] = tuple(min(255, a + b) for a, b in zip(gauche, droite))
            return image
        respiration = max(0.0, math.sin((age - 1.5) / 1.5 * math.pi))
        return [attenuer(melanger(couleur, couleur_copain, i / max(n - 1, 1)), respiration)
                for i in range(n)]

    def calculer_image(self, maintenant):
        n = self.nombre
        if self.flash and maintenant - self.flash[1] < self.flash[2]:
            couleur, debut, duree = self.flash
            return [attenuer(couleur, 1 - (maintenant - debut) / duree)] * n
        if self.arrivee and maintenant - self.arrivee[2] < 3.0:
            return self._arrivee(self.arrivee[0], self.arrivee[1], maintenant - self.arrivee[2])
        if maintenant - self.demarrage < 2.5:       # le Pi ou le PC vient de démarrer
            return self._barre(min(1.0, (maintenant - self.demarrage) / 2), (0, 120, 255), maintenant)
        if maintenant - self.extinction < 1.5:      # le PC s'éteint : la barre se vide
            return self._barre(max(0.0, 1 - (maintenant - self.extinction) / 1.5), (0, 120, 255), maintenant)
        # Le PC envoie le VU-mètre en permanence, même en silence : on ne
        # l'affiche que s'il y a vraiment du son, sinon il cacherait tout le reste.
        if maintenant - self.vu_recu < 0.5 and max(self.vu) > 0.03:
            return self._vu()
        if self.progression and maintenant - self.progression[2] < 30:   # oubliée après 30 s sans nouvelles
            return self._barre(self.progression[0], self.progression[1], maintenant)
        image = [(0, 0, 0)] * n
        respiration = 0.55 + 0.45 * math.sin(maintenant * 1.5)
        for k, couleur in enumerate(self.temoins[:n]):       # témoins au bout du bandeau
            image[n - 1 - k] = attenuer(couleur, respiration)
        return image

    def boucle(self):
        while True:
            self.image = self.calculer_image(time.time())
            if self.bandeau is not None:
                for i, couleur in enumerate(self.image):
                    self.bandeau[i] = couleur
                self.bandeau.show()
            time.sleep(1 / self.FPS)


class Presence:
    """Surveille si des copains sont en ligne sur Steam ou Discord.

    - Steam : API officielle (GetPlayerSummaries), avec une clé gratuite
      (chapitre 8). Le profil du copain doit être public.
    - Discord : Discord ne donne pas cette information facilement. On passe
      par Lanyard (api.lanyard.rest), un service gratuit : le copain doit
      simplement rejoindre son serveur Discord (chapitre 8).
    """

    NOMS = {"steam": "Steam", "discord": "Discord"}

    def __init__(self, conf, salon):
        self.salon = salon
        self.cle_steam = conf.get("cle_steam", "")
        self.intervalle = max(30, int(conf.get("intervalle_secondes", 60)))
        self.couleurs = {"steam": hex_vers_rgb(conf.get("couleur_steam", "#1b9cff")),
                         "discord": hex_vers_rgb(conf.get("couleur_discord", "#5865f2"))}
        self.copains = conf.get("copains", [])
        # La couleur perso de chaque copain (facultative) : couleur = "#ff8800"
        self.couleurs_copains = {c["nom"]: hex_vers_rgb(c["couleur"])
                                 for c in self.copains if c.get("couleur")}
        # etats[nom][service] = {"en_ligne": bool, "jeu": str ou None}
        self.etats = {c["nom"]: {} for c in self.copains}
        self.erreurs_vues = set()

    def _json(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": f"salonpi/{VERSION}"})
        with urllib.request.urlopen(req, timeout=10) as reponse:
            return json.load(reponse)

    def _steam(self):
        ids = {c["steam_id"]: c["nom"] for c in self.copains if c.get("steam_id")}
        if not ids or not self.cle_steam:
            return
        d = self._json("https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/"
                       f"?key={self.cle_steam}&steamids={','.join(ids)}")
        for joueur in d.get("response", {}).get("players", []):
            nom = ids.get(joueur.get("steamid"))
            if nom:   # personastate : 0 = hors ligne, 1 = en ligne, 2 = occupé, 3 = absent…
                self.mettre_a_jour(nom, "steam", joueur.get("personastate", 0) != 0,
                                   joueur.get("gameextrainfo"))

    def _discord(self, copain):
        d = self._json(f"https://api.lanyard.rest/v1/users/{copain['discord_id']}")["data"]
        jeux = [a["name"] for a in d.get("activities", []) if a.get("type") == 0]  # 0 = « Joue à »
        self.mettre_a_jour(copain["nom"], "discord", d.get("discord_status") != "offline",
                           jeux[0] if jeux else None)

    def mettre_a_jour(self, nom, service, en_ligne, jeu=None):
        avant = self.etats.setdefault(nom, {}).get(service)
        jeu = jeu if en_ligne else None
        self.etats[nom][service] = {"en_ligne": en_ligne, "jeu": jeu}
        if avant is not None:   # au tout premier passage, on ne fait que noter l'état
            couleur = self.couleurs[service]
            if jeu and jeu != avant["jeu"]:
                self.salon.notifier(f"{nom} joue à {jeu} ({self.NOMS[service]}) — on y va ?",
                                    "#%02x%02x%02x" % couleur, "copains", flash=False)
                self.salon.leds.copain_arrive(couleur, self.couleurs_copains.get(nom))
            elif en_ligne and not avant["en_ligne"]:
                self.salon.notifier(f"{nom} est en ligne sur {self.NOMS[service]}",
                                    "#%02x%02x%02x" % couleur, "copains", flash=False)
                self.salon.leds.copain_arrive(couleur, self.couleurs_copains.get(nom))
        # Un témoin par copain et par service, dans la couleur du copain s'il en a une
        self.salon.leds.temoins = [self.couleurs_copains.get(n, self.couleurs[srv])
                                   for n, etats in self.etats.items()
                                   for srv, e in etats.items() if e["en_ligne"]]
        if avant != self.etats[nom][service]:
            self.salon.diffuser("copains", self.etat())

    def etat(self):
        return [{"nom": nom, **{srv: e for srv, e in etats.items()}}
                for nom, etats in self.etats.items()]

    def boucle(self):
        if self.salon.simulation:
            log("copains : pas de surveillance en simulation (essaie /api/copains/simuler)")
            return
        while True:
            for nom, appel in [("steam", self._steam)] + [
                    ("discord", lambda c=c: self._discord(c)) for c in self.copains if c.get("discord_id")]:
                try:
                    appel()
                except (OSError, ValueError, KeyError) as e:
                    if (nom, type(e)) not in self.erreurs_vues:   # on ne le dit qu'une fois
                        self.erreurs_vues.add((nom, type(e)))
                        log(f"copains : {nom} injoignable :", e)
            time.sleep(self.intervalle)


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
        self.copains = Presence(conf.get("presence", {}), self)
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
    def notifier(self, texte, couleur="#00aaff", source="?", flash=True):
        rgb = hex_vers_rgb(couleur)
        notif = {"texte": texte[:200], "couleur": couleur, "source": source,
                 "heure": time.strftime("%H:%M")}
        self.notifications = ([notif] + self.notifications)[:20]
        if flash:   # les copains ont leur propre animation : pas de flash en plus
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
            "copains": self.copains.etat(),
            "leds": {"progression": self.leds.progression[0] if self.leds.progression else None},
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
                if chemin == "/api/leds":     # l'image actuelle du bandeau (aperçu web)
                    return self.repondre(200, {"image": ["#%02x%02x%02x" % c for c in salon.leds.image]})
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
                elif chemin == "/api/leds":
                    # {"progression": 0.42} → barre remplie à 42 %
                    # {"progression": null} → « ça charge » sans pourcentage
                    # {"progression": false} → on arrête
                    if d.get("effet") in ("demarrage", "extinction"):   # envoyé par l'agent du PC
                        setattr(salon.leds, d["effet"], time.time())
                        return self.repondre(200, {"ok": True})
                    valeur = d.get("progression", False)
                    if valeur not in (None, False):
                        valeur = max(0.0, min(1.0, float(valeur)))
                    salon.leds.regler_progression(valeur, hex_vers_rgb(d.get("couleur", "#0078ff")))
                elif chemin == "/api/copains/simuler":
                    # Pour tester sans attendre un vrai copain :
                    # {"nom": "Copain", "service": "steam", "en_ligne": true, "jeu": "Un jeu"}
                    service = d.get("service", "steam")
                    if service not in Presence.NOMS:
                        raise ValueError("service : steam ou discord")
                    nom = str(d.get("nom", "Copain"))[:40]
                    if service not in salon.copains.etats.get(nom, {}):
                        salon.copains.mettre_a_jour(nom, service, False)
                    if d.get("couleur"):
                        salon.copains.couleurs_copains[nom] = hex_vers_rgb(d["couleur"])
                    salon.copains.mettre_a_jour(nom, service, bool(d.get("en_ligne", True)),
                                                d.get("jeu"))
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
    threading.Thread(target=salon.leds.boucle, daemon=True).start()
    threading.Thread(target=salon.copains.boucle, daemon=True).start()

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
