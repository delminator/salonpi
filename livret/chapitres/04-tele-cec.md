# Chapitre 4 — Plan B pour la télé : HDMI-CEC (optionnel)

**Objectif :** une autre façon de parler à la télé, par le câble HDMI. À essayer seulement si l'infrarouge du chapitre 3 ne te convient pas (par exemple si le Pi est caché dans un meuble, loin de la télé).

::: astuce
Le CEC est moins fiable que l'infrarouge pour l'anti-veille : beaucoup de télés ne comptent que les vraies touches de télécommande. C'est pour ça que l'infrarouge est la solution principale de ce livret.
:::

## 4.1 Activer le CEC

HDMI-CEC permet aux appareils branchés en HDMI de se parler : c'est ce qui fait qu'une console allume la télé toute seule. Selon la marque, il porte un autre nom : Anynet+ (Samsung), SIMPLINK (LG), Bravia Sync (Sony), EasyLink (Philips), Viera Link (Panasonic). **Active-le** dans les réglages de la télé.

Branche le Pi sur une **entrée HDMI libre** de la télé (le PC reste sur la sienne), avec un câble mini-HDMI vers HDMI (sur un Pi 4 ou 5 : micro-HDMI, dans la prise la plus proche du port d'alimentation).

## 4.2 Parler à la télé

::: commande
**Sur le Pi :**
```
cec-ctl -d /dev/cec0 --playback
cec-ctl -d /dev/cec0 -S
```
:::

- La première commande présente le Pi à la télé comme un lecteur (*playback device*).
- La seconde affiche les appareils CEC trouvés : `-S` veut dire « montre la topologie ».

::: attendu
Tu vois une ligne `TV` avec l'adresse logique `0`.
:::

Essaie maintenant :

::: commande
```
cec-ctl -d /dev/cec0 --to 0 --standby
cec-ctl -d /dev/cec0 --to 0 --image-view-on
```
:::

La première éteint la télé, la seconde la rallume.

::: probleme
`--image-view-on` peut faire basculer la télé sur l'entrée du Pi. Repasse sur le PC avec la télécommande. C'est pour ça que salonpi, pour **éviter la veille**, utilise une commande plus discrète : il demande seulement à la télé son état (`--give-device-power-status`).
:::

## 4.3 Le dire à salonpi

Dans `config.toml` (chapitre 5) :

```
[tele]
mode = "cec"
anti_veille_minutes = 30
```

Toutes les 30 minutes, le Pi « tapote » la télé. Si elle s'éteint quand même au bout de 4 heures, ta télé ne compte que les vraies touches : reviens à l'infrarouge.

**✅ Résultat du chapitre :** tu sais piloter la télé par le câble HDMI.
