#!/usr/bin/env python3
"""salonpi-pc — l'agent qui tourne sur le PC Fedora.

Trois rôles :
  1. Régler le volume du PC à distance (le Pi, le téléphone ou GNOME lui demandent).
     Il utilise  wpctl  (PipeWire), déjà installé sur Fedora.
  2. Mesurer le son qui sort du PC et envoyer les niveaux au Pi ~30 fois par
     seconde (VU-mètre). Il "écoute" la sortie son avec  parec  (paquet
     pulseaudio-utils, présent par défaut sur Fedora Workstation).
  3. Surveiller les téléchargements Steam et envoyer leur progression au Pi :
     le bandeau LED devient une barre de chargement.

Lancer :
    python3 salonpi_pc.py --pi salonpi.local --jeton MON-JETON
Sans Pi (juste pour voir le VU-mètre dans le terminal) :
    python3 salonpi_pc.py --test-vu
"""
import argparse
import array
import json
import math
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "0.2.0"
SORTIE = "@DEFAULT_AUDIO_SINK@"     # la sortie son par défaut (celle reliée à l'ampli)


# ------------------------------------------------- téléchargements Steam ----
# Steam garde, pour chaque jeu, un petit fichier texte « appmanifest_XXX.acf »
# dans le dossier steamapps. Pendant une mise à jour, on y lit combien d'octets
# sont à télécharger et combien le sont déjà.

DOSSIERS_STEAM = [Path.home() / ".local/share/Steam",
                  Path.home() / ".steam/steam",
                  Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]  # Flatpak
MISE_A_JOUR_EN_COURS = 1024      # un « drapeau » dans StateFlags


def bibliotheques_steam():
    """Tous les dossiers steamapps (Steam peut avoir plusieurs disques)."""
    trouves = set()
    for racine in DOSSIERS_STEAM:
        vdf = racine / "steamapps/libraryfolders.vdf"
        if vdf.exists():
            trouves.add((racine / "steamapps").resolve())
            for chemin in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace")):
                trouves.add((Path(chemin) / "steamapps").resolve())
    return [d for d in trouves if d.is_dir()]


def telechargement_steam():
    """Renvoie (nom du jeu, progression 0–1) du téléchargement en cours, ou None."""
    meilleur = None
    for dossier in bibliotheques_steam():
        for fichier in dossier.glob("appmanifest_*.acf"):
            try:
                texte = fichier.read_text(errors="replace")
            except OSError:
                continue
            champs = dict(re.findall(r'"(name|StateFlags|BytesToDownload|BytesDownloaded)"\s+"([^"]*)"', texte))
            try:
                drapeaux = int(champs.get("StateFlags", 0))
                total = int(champs.get("BytesToDownload", 0))
                fait = int(champs.get("BytesDownloaded", 0))
            except ValueError:
                continue
            if drapeaux & MISE_A_JOUR_EN_COURS and total > 0 and fait < total:
                if meilleur is None or total > meilleur[2]:     # le plus gros d'abord
                    meilleur = (champs.get("name", "?"), fait / total, total)
    return meilleur[:2] if meilleur else None


def suivre_steam(quand_change):
    """Regarde toutes les 3 secondes ; appelle quand_change(nom, progression)
    pendant un téléchargement, puis quand_change(None, None) à la fin."""
    en_cours = False
    while True:
        dl = telechargement_steam()
        if dl:
            quand_change(*dl)
            en_cours = True
        elif en_cours:
            quand_change(None, None)
            en_cours = False
        time.sleep(3)


# ---------------------------------------------------------------- volume ----

def lire_volume():
    """Renvoie (volume 0–100, muet ?) en lisant  wpctl get-volume."""
    texte = subprocess.run(["wpctl", "get-volume", SORTIE], capture_output=True,
                           text=True, check=True, timeout=3).stdout
    # Exemple de réponse : "Volume: 0.45 [MUTED]"
    trouve = re.search(r"Volume:\s*([\d.]+)", texte)
    volume = round(float(trouve.group(1)) * 100) if trouve else 0
    return volume, "MUTED" in texte


def regler_volume(valeur=None, pas=None, muet=None):
    if valeur is not None:
        valeur = max(0, min(100, int(valeur)))
        subprocess.run(["wpctl", "set-volume", SORTIE, f"{valeur}%"], check=True, timeout=3)
    if pas:
        signe = "+" if int(pas) > 0 else "-"
        # -l 1.0 = jamais plus de 100 % (protège les oreilles et les enceintes)
        subprocess.run(["wpctl", "set-volume", "-l", "1.0", SORTIE,
                        f"{abs(int(pas))}%{signe}"], check=True, timeout=3)
    if muet is not None:
        etat = "toggle" if muet == "basculer" else ("1" if muet else "0")
        subprocess.run(["wpctl", "set-mute", SORTIE, etat], check=True, timeout=3)
    v, m = lire_volume()
    return {"volume": v, "muet": m}


# -------------------------------------------------------------- VU-mètre ----

TAUX = 22050          # échantillons par seconde : largement assez pour un VU-mètre
IMAGES = 30           # mesures envoyées par seconde


def niveau(echantillons):
    """Transforme un paquet d'échantillons en un niveau entre 0 et 1.
    On calcule la puissance moyenne (RMS) puis on la passe en décibels,
    pour que le VU-mètre réagisse comme l'oreille : -60 dB = 0, 0 dB = 1."""
    if not echantillons:
        return 0.0
    rms = math.sqrt(sum(e * e for e in echantillons) / len(echantillons)) / 32768
    if rms <= 0:
        return 0.0
    db = 20 * math.log10(rms)
    return max(0.0, min(1.0, (db + 60) / 60))


def mesurer_vu(quand_mesure):
    """Lit en continu le son qui sort du PC et appelle quand_mesure(gauche, droite)."""
    taille = TAUX // IMAGES * 2 * 2     # échantillons/image × 2 canaux × 2 octets
    commande = ["parec", "--device=@DEFAULT_MONITOR@", "--format=s16le",
                f"--rate={TAUX}", "--channels=2", "--latency-msec=30", "--raw"]
    lisse_g = lisse_d = 0.0
    while True:
        proc = subprocess.Popen(commande, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while True:
                brut = proc.stdout.read(taille)
                if not brut:
                    break
                ech = array.array("h", brut[: len(brut) // 2 * 2])
                g, d = niveau(ech[0::2]), niveau(ech[1::2])
                # montée rapide, descente douce : c'est ce qui rend un VU-mètre agréable
                lisse_g = g if g > lisse_g else lisse_g * 0.85 + g * 0.15
                lisse_d = d if d > lisse_d else lisse_d * 0.85 + d * 0.15
                quand_mesure(lisse_g, lisse_d)
        finally:
            proc.kill()
        time.sleep(2)   # parec s'est arrêté (changement de sortie son…) : on relance


def musique_en_cours():
    """Vrai si un lecteur joue en ce moment (Spotify, Firefox/YouTube, VLC,
    Rhythmbox…). Ces lecteurs l'annoncent sur le « bus » D-Bus avec MPRIS,
    un standard de Linux : on demande juste qui est en train de jouer."""
    try:
        sortie = subprocess.run(["busctl", "--user", "--json=short", "call", "org.freedesktop.DBus",
                                 "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames"],
                                capture_output=True, text=True, timeout=3, check=True).stdout
        lecteurs = [n for n in json.loads(sortie)["data"][0] if n.startswith("org.mpris.MediaPlayer2.")]
        for lecteur in lecteurs:
            etat = subprocess.run(["busctl", "--user", "get-property", lecteur, "/org/mpris/MediaPlayer2",
                                   "org.mpris.MediaPlayer2.Player", "PlaybackStatus"],
                                  capture_output=True, text=True, timeout=3).stdout
            if '"Playing"' in etat:
                return True
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError):
        return True     # en cas de doute, on laisse passer le VU-mètre
    return False


# ------------------------------------------------------------ serveur HTTP ----

def creer_gestionnaire(jeton):
    class Gestionnaire(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def repondre(self, code, donnees):
            corps = json.dumps(donnees).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def do_GET(self):
            if self.headers.get("X-Jeton") != jeton:
                return self.repondre(401, {"erreur": "jeton invalide"})
            if self.path == "/etat":
                v, m = lire_volume()
                return self.repondre(200, {"volume": v, "muet": m, "version": VERSION})
            self.repondre(404, {"erreur": "inconnu"})

        def do_POST(self):
            if self.headers.get("X-Jeton") != jeton:
                return self.repondre(401, {"erreur": "jeton invalide"})
            if self.path != "/volume":
                return self.repondre(404, {"erreur": "inconnu"})
            try:
                taille = min(int(self.headers.get("Content-Length", 0) or 0), 10_000)
                d = json.loads(self.rfile.read(taille) or b"{}")
                self.repondre(200, regler_volume(d.get("valeur"), d.get("pas"), d.get("muet")))
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                self.repondre(400, {"erreur": str(e)})

    return Gestionnaire


def main():
    p = argparse.ArgumentParser(description="Agent salonpi pour le PC Fedora")
    p.add_argument("--pi", help="nom ou IP du Raspberry Pi (ex : salonpi.local)")
    p.add_argument("--jeton", help="le même jeton que dans config.toml du Pi")
    p.add_argument("--port", type=int, default=8790, help="port de l'agent (défaut 8790)")
    p.add_argument("--port-vu", type=int, default=8791, help="port UDP du Pi (défaut 8791)")
    p.add_argument("--port-pi", type=int, default=8780, help="port web du Pi (défaut 8780)")
    p.add_argument("--vu", choices=["musique", "toujours"], default="musique",
                   help="musique = VU-mètre seulement quand un lecteur joue (défaut) ; "
                        "toujours = dès qu'il y a du son (jeux, vidéos, bips…)")
    p.add_argument("--test-vu", action="store_true", help="affiche le VU-mètre dans le terminal")
    p.add_argument("--test-steam", action="store_true",
                   help="affiche la progression des téléchargements Steam dans le terminal")
    args = p.parse_args()

    if args.test_steam:
        print("Dossiers Steam trouvés :", *bibliotheques_steam(), sep="\n  ")
        print("Lance une mise à jour dans Steam… (Ctrl+C pour quitter)")
        try:
            suivre_steam(lambda nom, prog: print(
                f"\r{nom} : {'█' * int(prog * 30):<30} {prog:.0%}   " if nom else "\rterminé !" + " " * 40,
                end="", flush=True))
        except KeyboardInterrupt:
            print()
        return

    if args.test_vu:
        def barre(g, d):
            print(f"\rG {'█' * int(g * 30):<30}  D {'█' * int(d * 30):<30}", end="", flush=True)
        try:
            mesurer_vu(barre)
        except KeyboardInterrupt:
            print()
        return

    if not args.pi or not args.jeton:
        sys.exit("Il faut --pi et --jeton (ou --test-vu pour un essai).")

    # Le VU-mètre part dans un fil d'exécution à part, en UDP vers le Pi.
    # UDP = on envoie sans attendre de réponse : si un paquet se perd, tant pis,
    # le suivant arrive 33 ms plus tard. Parfait pour du "temps réel".
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    adresse_pi = (socket.gethostbyname(args.pi), args.port_vu)

    # En mode « musique », on vérifie toutes les 2 secondes si un lecteur joue.
    lecture = {"en_cours": True}

    def surveiller_lecteurs():
        while True:
            lecture["en_cours"] = musique_en_cours()
            time.sleep(2)

    if args.vu == "musique":
        threading.Thread(target=surveiller_lecteurs, daemon=True).start()

    def envoyer(g, d):
        if not lecture["en_cours"]:
            return      # pas de musique : le bandeau reste libre pour le reste
        paquet = json.dumps({"g": round(g, 3), "d": round(d, 3), "jeton": args.jeton})
        try:
            sock.sendto(paquet.encode(), adresse_pi)
        except OSError:
            pass

    threading.Thread(target=mesurer_vu, args=(envoyer,), daemon=True).start()

    def envoyer_leds(donnees):
        req = urllib.request.Request(f"http://{args.pi}:{args.port_pi}/api/leds",
                                     data=json.dumps(donnees).encode(),
                                     headers={"Content-Type": "application/json",
                                              "X-Jeton": args.jeton})
        try:
            urllib.request.urlopen(req, timeout=3).close()
            return True
        except OSError:
            return False

    # Le PC démarre : la barre de chargement se remplit sur le bandeau.
    # Au démarrage, le réseau n'est pas toujours prêt : on réessaie pendant une minute.
    def annoncer_demarrage():
        for _ in range(30):
            if envoyer_leds({"effet": "demarrage"}):
                return
            time.sleep(2)

    threading.Thread(target=annoncer_demarrage, daemon=True).start()

    # Les téléchargements Steam → barre de chargement sur le bandeau du Pi.
    def progression_steam(nom, progression):
        envoyer_leds({"progression": progression if nom else False, "couleur": "#1b9cff"})

    threading.Thread(target=suivre_steam, args=(progression_steam,), daemon=True).start()
    serveur = ThreadingHTTPServer(("0.0.0.0", args.port), creer_gestionnaire(args.jeton))
    print(f"salonpi-pc {VERSION} : volume sur le port {args.port}, VU-mètre → {args.pi}:{args.port_vu}")
    # Le PC s'éteint (systemd arrête l'agent avec le signal SIGTERM) :
    # la barre se vide sur le bandeau, puis on quitte.
    def au_revoir(*_):
        envoyer_leds({"effet": "extinction"})
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, au_revoir)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("au revoir !")


if __name__ == "__main__":
    main()
