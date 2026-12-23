# Chapitre 3 — L'infrarouge : devenir la télécommande de l'ampli

**Objectif :** apprendre les touches de la télécommande de l'ampli, puis les rejouer avec le Pi.

::: astuce
**Chapitre à compléter quand on connaîtra le modèle exact de l'ampli.** Certains amplis récents se pilotent aussi par le réseau (Denon, Yamaha, Onkyo…). Dans ce cas, on remplacera l'infrarouge par quelques requêtes `curl`, comme pour la prise.
:::

## 3.1 Le principe

Une télécommande envoie des **éclairs de lumière infrarouge** (invisibles à l'œil) : une sorte de morse très rapide. Le Pi va :

1. **écouter** ce morse avec un récepteur, et l'enregistrer dans un fichier ;
2. **le rejouer** avec une LED infrarouge pointée vers l'ampli.

::: astuce
Tu veux voir l'infrarouge ? Regarde la LED d'une télécommande à travers l'appareil photo de ton téléphone en appuyant sur une touche : elle clignote en violet !
:::

## 3.2 Le branchement

**Débranche le Pi avant de brancher quoi que ce soit.**

| Module | Broche du module | Broche du Pi |
|---|---|---|
| Récepteur | VCC (ou +) | broche 1 (3,3 V) |
| Récepteur | GND (ou −) | broche 6 (GND) |
| Récepteur | OUT (ou S) | broche 11 (GPIO 17) |
| Émetteur | VCC | broche 2 (5 V) |
| Émetteur | GND | broche 9 (GND) |
| Émetteur | IN (ou S, ou DAT) | broche 12 (GPIO 18) |

::: probleme
Le récepteur se branche sur le **3,3 V** (broche 1), jamais sur le 5 V : sa sortie arrive directement dans le Pi, et du 5 V pourrait l'abîmer.
:::

## 3.3 Activer l'infrarouge

::: commande
**Sur le Pi :**
```
sudo nano /boot/firmware/config.txt
```
:::

`nano` est un éditeur de texte dans le terminal. Descends tout en bas avec les flèches et ajoute ces deux lignes :

```
dtoverlay=gpio-ir,gpio_pin=17
dtoverlay=gpio-ir-tx,gpio_pin=18
```

Enregistre avec **Ctrl+O** puis **Entrée**, quitte avec **Ctrl+X**, puis redémarre : `sudo reboot`.

Après le redémarrage, reconnecte-toi et regarde quels appareils infrarouges existent :

::: commande
```
ls /dev/lirc*
ir-ctl -f -d /dev/lirc0
ir-ctl -f -d /dev/lirc1
```
:::

::: attendu
Deux appareils : l'un affiche `Device can receive raw IR` (le récepteur), l'autre `Device can send raw IR` (l'émetteur). Note lequel est lequel : l'ordre peut changer d'un Pi à l'autre.
:::

## 3.4 Apprendre une touche

::: commande
**Sur le Pi** (ici, on suppose que le récepteur est `/dev/lirc1`) :
```
mkdir -p ~/salonpi/server/ir-codes
cd ~/salonpi/server/ir-codes
ir-ctl -d /dev/lirc1 --receive=power.txt
```
:::

Pointe la télécommande vers le récepteur, appuie **une fois** brièvement sur la touche **Marche**, puis **Ctrl+C**.

::: attendu
`cat power.txt` affiche une longue liste de `pulse` et `space` : c'est le morse de ta touche !
:::

Recommence pour les touches de volume, avec les noms de fichiers `vol_plus.txt` et `vol_moins.txt`.

## 3.5 Rejouer la touche

Pointe la LED de l'émetteur vers l'ampli (à moins de 2 mètres pour commencer).

::: commande
```
ir-ctl -d /dev/lirc0 --send=power.txt
```
:::

::: attendu
L'ampli s'allume (ou s'éteint). Le Pi est devenu une télécommande !
:::

::: probleme
- **Rien ne se passe** : rapproche la LED et vise bien le capteur de l'ampli. Les petits modules sans transistor portent à peine 50 cm.
- **Ça marche une fois sur deux** : réenregistre la touche en appuyant plus brièvement.
:::

## 3.6 Le dire à salonpi

Dans `~/salonpi/server/config.toml` (on le crée au chapitre 5), tu indiqueras :

```
[ampli]
alimentation = "ir"
volume = "ir"

[ir]
peripherique = "/dev/lirc0"   # l'émetteur
```

**✅ Résultat du chapitre :** le Pi allume l'ampli et change son volume par infrarouge.
