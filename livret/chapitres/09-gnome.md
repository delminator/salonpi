# Chapitre 9 — GNOME et le terminal : le salon sur ton bureau

**Objectif :** une icône dans la barre du haut de GNOME, et une commande `salon` dans le terminal.

## 9.1 La commande salon

Si tu as lancé `installer-pc.sh` au chapitre 7, elle est déjà là :

::: commande
**Sur le PC :**
```
salon etat
salon ampli on
salon volume + 3
salon pc 40
salon prise lampe bascule
salon notif "Le thé est prêt" "#ff8800"
```
:::

::: attendu
`salon etat` affiche l'état de l'ampli, du PC, des prises et de la télé.
:::

Ses réglages sont dans `~/.config/salonpi/client.json` (l'adresse du Pi et le jeton). L'extension GNOME lit le même fichier.

::: astuce
**Une notification quand une longue commande est finie :**
```
sudo dnf upgrade -y ; salon notif "Mise à jour finie ✅"
```
Le message arrive sur le téléphone et fait flasher le bandeau LED.
:::

## 9.2 L'extension GNOME

::: commande
Après `installer-pc.sh`, **déconnecte-toi puis reconnecte-toi** (GNOME ne découvre les nouvelles extensions qu'à l'ouverture de session), puis :
```
gnome-extensions enable salonpi@delminator.github.io
```
:::

::: attendu
Une icône 🔈 apparaît en haut à droite. Clique dessus : ampli, volume, prises, anti-veille de la télé. Les notifications envoyées depuis le téléphone s'affichent en bulle GNOME.
:::

::: probleme
L'icône n'apparaît pas ? Regarde les messages de GNOME Shell :
```
journalctl -f -o cat /usr/bin/gnome-shell
```
puis désactive et réactive l'extension. Une ligne mentionnant `salonpi` y indiquera l'erreur.
:::

## 9.3 Personnaliser l'extension

Le code est dans `~/.local/share/gnome-shell/extensions/salonpi@delminator.github.io/extension.js`. Idées pour démarrer :

- **Changer l'icône** : remplace `audio-speakers-symbolic` par `weather-clear-night-symbolic` ou `starred-symbolic`. Toutes les icônes disponibles se voient avec l'application *Icon Library* (`flatpak install flathub org.gnome.design.IconLibrary`).
- **Ajouter un bouton « Soirée film »** : copie la ligne `this.menu.addAction('Envoyer « coucou »…` et, dans la fonction, enchaîne plusieurs actions (allumer l'ampli, éteindre la lampe, volume à 30…).

Après chaque modification : déconnexion et reconnexion (sur Wayland, GNOME ne peut pas recharger une extension à chaud).

**✅ Résultat du chapitre :** le salon se pilote depuis ton bureau GNOME, à la souris ou au clavier.
