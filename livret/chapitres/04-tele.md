# Chapitre 4 — La télé : fini la mise en veille surprise

**Objectif :** empêcher la télé de s'éteindre toute seule pendant que le PC l'utilise.

## 4.1 D'abord, le plus simple : le menu de la télé

Beaucoup de télés s'éteignent toutes seules pour deux raisons :

- **« pas de signal »** pendant quelques minutes ;
- **« aucune action sur la télécommande depuis 4 heures »** : c'est une règle européenne d'économie d'énergie.

Fouille dans les réglages de la télé : **Général**, **Économie d'énergie** ou **Éco**, puis cherche « Veille automatique », « Arrêt automatique » ou « Mise hors tension auto ». **Désactive-les.**

Si ça suffit, tu n'as besoin de rien d'autre pour la télé. Saute directement au chapitre 5.

## 4.2 Sinon : HDMI-CEC

HDMI-CEC permet aux appareils branchés en HDMI de se parler : c'est ce qui fait qu'une console allume la télé toute seule. Selon la marque, il porte un autre nom : Anynet+ (Samsung), SIMPLINK (LG), Bravia Sync (Sony), EasyLink (Philips), Viera Link (Panasonic). **Active-le** dans les réglages de la télé.

Branche le Pi sur une **entrée HDMI libre** de la télé (le PC reste sur la sienne). Sur le Pi, utilise la prise HDMI la plus proche du port d'alimentation.

## 4.3 Parler à la télé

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

## 4.4 Tester l'anti-veille

Dans `config.toml` (chapitre 5) :

```
[tele]
mode = "cec"
anti_veille_minutes = 30
```

Toutes les 30 minutes, le Pi « tapote » la télé. Si elle s'éteint quand même au bout de 4 heures, ta télé ne compte que les vraies touches de télécommande. On pourra alors essayer d'envoyer une touche inoffensive : on en reparlera au chapitre 10.

**✅ Résultat du chapitre :** la télé reste allumée tant que tu le décides.
