# Chapitre 3 — La télé ne s'endort plus (infrarouge)

**Objectif :** empêcher la télé de s'éteindre toute seule pendant que le PC l'utilise. Pour ça, le Pi va devenir **une deuxième télécommande**.

## 3.1 D'abord, le plus simple : le menu de la télé

Une télé s'éteint toute seule pour deux raisons :

- **« pas de signal »** pendant quelques minutes ;
- **« aucune touche de télécommande depuis 4 heures »** : c'est une règle européenne d'économie d'énergie. Le PC a beau envoyer une image, la télé croit que personne ne la regarde.

Fouille dans les réglages de la télé : **Général**, **Économie d'énergie** ou **Éco**, puis cherche « Veille automatique », « Arrêt automatique » ou « Mise hors tension auto ». **Désactive-les.**

Si ça suffit, tant mieux ! Mais beaucoup de télés remettent ce réglage à zéro lors d'une mise à jour, ou ne permettent pas de le désactiver. Le Pi va donc appuyer sur une touche de la télécommande à ta place, de temps en temps.

## 3.2 Le principe

Une télécommande envoie des **éclairs de lumière infrarouge** (invisibles à l'œil) : une sorte de morse très rapide. Le Pi va :

1. **écouter** ce morse avec un récepteur, et l'enregistrer dans un fichier ;
2. **le rejouer** avec une LED infrarouge pointée vers la télé.

::: astuce
Tu veux voir l'infrarouge ? Regarde la LED d'une télécommande à travers l'appareil photo de ton téléphone en appuyant sur une touche : elle clignote en violet !
:::

## 3.3 Le branchement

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

Place l'émetteur pour qu'il « voie » la façade de la télé. Le récepteur, lui, ne sert que pour apprendre les touches : sa position n'a pas d'importance.

## 3.4 Activer l'infrarouge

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

## 3.5 Choisir la touche « réveil »

Il faut une touche que la télé **reconnaît** (pour remettre son minuteur à zéro) mais qui **ne dérange pas** le film. Essaie dans cet ordre avec la vraie télécommande, pendant que le PC affiche quelque chose :

1. une **flèche** (haut ou bas) quand aucun menu n'est ouvert ;
2. la touche **Info** ou **Retour** (au pire, un petit bandeau apparaît 2 secondes) ;
3. **Volume −**, à condition que le son passe par l'ampli et pas par les haut-parleurs de la télé.

Garde la première qui ne fait rien de visible.

## 3.6 Apprendre les touches

::: commande
**Sur le Pi** (ici, on suppose que le récepteur est `/dev/lirc1`) :
```
mkdir -p ~/salonpi/server/ir-codes
cd ~/salonpi/server/ir-codes
ir-ctl -d /dev/lirc1 --receive=tele_reveil.txt
```
:::

Pointe la télécommande vers le récepteur, appuie **une fois** brièvement sur la touche choisie, puis **Ctrl+C**.

::: attendu
`cat tele_reveil.txt` affiche une longue liste de `pulse` et `space` : c'est le morse de ta touche !
:::

Fais pareil pour la touche **Marche/Arrêt**, dans le fichier `tele_power.txt`. Elle te servira à allumer ou éteindre la télé depuis le téléphone.

## 3.7 Rejouer la touche

::: commande
```
ir-ctl -d /dev/lirc0 --send=tele_power.txt
```
:::

::: attendu
La télé s'éteint (ou s'allume). Le Pi est devenu une télécommande !
:::

::: probleme
- **Rien ne se passe** : rapproche la LED et vise bien le capteur de la télé (souvent en bas, au milieu). Les petits modules sans transistor portent à peine 50 cm.
- **Ça marche une fois sur deux** : réenregistre la touche en appuyant plus brièvement.
:::

## 3.8 Le dire à salonpi

Dans `~/salonpi/server/config.toml` (on le crée au chapitre 5), tu indiqueras :

```
[tele]
mode = "ir"
anti_veille_minutes = 60      # une "touche" par heure, largement assez pour 4 heures

[ir]
peripherique = "/dev/lirc0"   # l'émetteur
```

**✅ Résultat du chapitre :** le Pi allume la télé et l'empêche de s'endormir, sans que tu touches à la télécommande.
