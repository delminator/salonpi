# Chapitre 8 — Le bandeau LED : VU-mètre et notifications en couleur

**Objectif :** un bandeau lumineux derrière la télé qui danse sur la musique et flashe à chaque notification.

## 8.1 Le branchement

**Tout débranché, Pi compris.**

```
Alim 5 V (+) ──────────────┬──────────── +5V du bandeau
                           │
                     [1000 µF]   (patte − vers GND)
                           │
Alim 5 V (−) ──────────────┴──┬───────── GND du bandeau
                              └───────── GND du Pi (broche 6)

Pi broche 19 (GPIO 10, MOSI) ── 74AHCT125 ── [330 Ω] ── DIN du bandeau
```

Les trois règles d'or :

1. **Le bandeau ne s'alimente jamais par le Pi** : une alim 5 V à part.
2. **Masse commune** : le GND de l'alim, du bandeau et du Pi sont reliés.
3. **Le convertisseur 74AHCT125** transforme le signal 3,3 V du Pi en 5 V pour le bandeau. Sans lui, ça marche… parfois.

::: astuce
Pourquoi la broche 19 (SPI) ? Le Pi 5 ne sait pas piloter ces LED de la même façon que le Pi 4. Avec **SPI**, la même méthode marche sur les deux.
:::

## 8.2 Activer SPI et installer la bibliothèque

::: commande
**Sur le Pi :**
```
sudo raspi-config nonint do_spi 0
python3 -m venv --system-site-packages ~/salonpi-venv
~/salonpi-venv/bin/pip install adafruit-circuitpython-neopixel-spi
```
:::

- La première ligne active SPI (le `0` veut dire « oui », c'est piégeux !).
- Raspberry Pi OS demande d'installer les bibliothèques Python dans un **environnement virtuel** (`venv`) : un dossier à part, qui ne mélange rien avec le système.

## 8.3 Dire à salonpi d'utiliser le bandeau

Dans `config.toml` :

```
[leds]
mode = "spi"
nombre = 60
luminosite = 0.3
```

Puis on dit au service d'utiliser le Python du `venv` :

::: commande
```
sudo sed -i 's#/usr/bin/python3#/home/'$USER'/salonpi-venv/bin/python3#' /etc/systemd/system/salonpi.service
sudo systemctl daemon-reload
sudo systemctl restart salonpi
```
:::

::: attendu
Lance de la musique sur le PC : le bandeau s'allume du centre vers les bords, vert puis rouge. Envoie une notification depuis le téléphone : tout le bandeau flashe dans sa couleur.
:::

::: probleme
- **Rien ne s'allume** : `journalctl -u salonpi` affiche-t-il « LED : impossible d'ouvrir le bandeau » ? Vérifie SPI (`ls /dev/spidev*`) et que ton utilisateur est dans le groupe `spi` (`groups`).
- **Couleurs fausses** (rouge et vert inversés) : dans `salonpi.py`, remplace `neopixel_spi.GRB` par `neopixel_spi.RGB`.
- **Le Pi redémarre quand les LED s'allument** : le bandeau tire son courant du Pi. Revois la règle d'or n° 1.
:::

**✅ Résultat du chapitre :** le salon s'illumine en rythme.
