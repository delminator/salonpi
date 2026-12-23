# Chapitre 2 — Premier succès : une prise connectée

**Objectif :** allumer et éteindre une prise depuis le terminal. Si ton ampli a un gros interrupteur mécanique (il se rallume tout seul quand le courant revient), c'est déjà la solution pour l'allumer !

## 2.1 Installer la prise Shelly

1. Branche la prise. Elle crée son propre petit réseau Wi-Fi nommé `ShellyPlug…`.
2. Avec ton téléphone, connecte-toi à ce Wi-Fi, puis ouvre `http://192.168.33.1` dans le navigateur.
3. Dans **Settings → Wi-Fi**, indique ton Wi-Fi à la maison. La prise redémarre et rejoint ton réseau.
4. Retrouve son adresse IP dans l'interface de ta box et **réserve-la** (comme pour le Pi).

::: astuce
Pas besoin de l'appli Shelly ni de créer un compte : la prise a une **API locale**. On lui parle directement sur le réseau de la maison, sans passer par Internet.
:::

Dans l'interface web de la prise, réglage conseillé : **« Power on default mode » = « Restore last »**. Après une coupure de courant, la prise revient dans l'état où elle était.

## 2.2 Parler à la prise avec curl

`curl` est un petit outil qui envoie une requête web, exactement comme un navigateur, mais depuis le terminal.

::: commande
**Sur le Pi ou le PC** (remplace l'adresse par celle de ta prise) :
```
curl "http://192.168.1.50/rpc/Switch.Set?id=0&on=true"
```
:::

::: attendu
Clic ! La prise s'allume, et le terminal affiche `{"was_on":false}`.
:::

Pour l'éteindre, remplace `true` par `false`. Pour connaître son état :

::: commande
```
curl "http://192.168.1.50/rpc/Switch.GetStatus?id=0"
```
:::

Dans la réponse, `"output":true` veut dire allumée. Tu verras aussi la puissance consommée (`apower`, en watts) : pratique pour savoir si l'ampli est vraiment en marche ou juste en veille.

::: probleme
- **`Failed to connect`** : mauvaise adresse IP, ou la prise n'est pas sur le même réseau que toi.
- **Ça répond mais rien ne se passe** : vérifie que c'est bien une prise de génération 2 ou plus récente (Plus, Plug S Gen3…). Les anciennes Shelly de première génération utilisent une autre adresse : `http://IP/relay/0?turn=on`.
:::

## 2.3 L'ampli se rallume-t-il tout seul ?

Branche l'ampli sur la prise, allume-le normalement, puis éteins la **prise**, attends 5 secondes, et rallume-la.

- **L'ampli se rallume** : parfait, la prise suffira pour l'allumer et l'éteindre. Tu pourras sauter le chapitre 3, sauf si tu veux aussi régler son volume.
- **L'ampli reste en veille** (petite LED rouge) : il faudra l'infrarouge pour l'allumer (chapitre 3). La prise reste utile pour couper complètement la nuit.

**✅ Résultat du chapitre :** tu allumes une prise depuis le terminal. Ta première action réelle sur le salon !
