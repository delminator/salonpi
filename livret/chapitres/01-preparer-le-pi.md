# Chapitre 1 — Préparer le Raspberry Pi

**Objectif :** installer le système sur le Pi et s'y connecter depuis ton PC, sans écran ni clavier sur le Pi.

## 1.1 Installer Raspberry Pi Imager sur le PC

Raspberry Pi Imager prépare la carte microSD. Sur Fedora, il existe en Flatpak.

::: commande
**Sur le PC :**
```
flatpak install flathub org.raspberrypi.rpi-imager
flatpak run org.raspberrypi.rpi-imager
```
:::

## 1.2 Créer une clé SSH (si tu n'en as pas déjà une)

SSH permet de piloter le Pi depuis le terminal du PC. Une **clé** évite de taper un mot de passe à chaque fois, et c'est plus sûr.

::: commande
**Sur le PC :**
```
ls ~/.ssh/id_ed25519.pub
```
:::

Si le fichier existe, passe à la suite. Sinon, crée la clé (appuie sur Entrée à chaque question) :

::: commande
```
ssh-keygen -t ed25519
cat ~/.ssh/id_ed25519.pub
```
:::

La deuxième commande affiche ta clé **publique** : une ligne qui commence par `ssh-ed25519`. Garde-la sous la main pour l'étape suivante.

::: astuce
Il y a deux fichiers : `id_ed25519` (la clé **privée**, ne la donne jamais à personne) et `id_ed25519.pub` (la clé **publique**, faite pour être partagée). Le Pi garde la publique, et seul ton PC, qui a la privée, pourra s'y connecter.
:::

## 1.3 Préparer la carte microSD

Dans Raspberry Pi Imager :

1. **Appareil** : ton modèle de Pi.
2. **Système** : *Raspberry Pi OS Lite (64-bit)*. « Lite » = sans bureau graphique, le Pi n'en a pas besoin.
3. **Stockage** : ta carte microSD.
4. Clique sur **Suivant**, puis sur **Modifier les réglages** :
   - nom d'hôte : **`salonpi`** ;
   - un nom d'utilisateur et un mot de passe (note-les) ;
   - ton réseau Wi-Fi (le Pi Zero 2 n'a que le Wi-Fi **2,4 GHz** : si ta box sépare les deux réseaux, choisis celui en 2,4 GHz) ;
   - pays : FR, fuseau horaire : Europe/Paris, clavier : fr ;
   - onglet **Services** : active SSH, choisis **« Authentification par clé publique »** et colle ta clé publique.
5. Écris la carte, mets-la dans le Pi, branche le Pi. Attends deux minutes.

## 1.4 Première connexion

::: commande
**Sur le PC** (remplace `toi` par le nom d'utilisateur choisi) :
```
ssh toi@salonpi.local
```
:::

La première fois, SSH demande si tu fais confiance à cette machine : tape `yes`.

::: attendu
L'invite devient `toi@salonpi:~ $`. Tu es **dans** le Pi : tout ce que tu tapes maintenant s'exécute sur lui.
:::

::: probleme
- **`Could not resolve hostname salonpi.local`** : le nom `.local` n'est pas trouvé. Regarde l'adresse IP du Pi dans l'interface de ta box (liste des appareils connectés), puis `ssh toi@192.168.1.XX`.
- **`Permission denied (publickey)`** : la clé publique n'a pas été copiée. Refais l'étape 1.3 en vérifiant l'onglet Services.
:::

## 1.5 Mettre le Pi à jour

::: commande
**Sur le Pi :**
```
sudo apt update
sudo apt full-upgrade -y
sudo apt install -y git v4l-utils qrencode
```
:::

- `sudo` : exécuter en administrateur (le Pi te demandera ton mot de passe) ;
- `apt update` : télécharger la liste des mises à jour ; `full-upgrade` : les installer ;
- `git` sert à récupérer le projet, `v4l-utils` contient les outils infrarouge et HDMI-CEC, `qrencode` fabrique des QR codes.

## 1.6 Récupérer le projet

::: commande
**Sur le Pi :**
```
git clone https://github.com/VOTRE-COMPTE/salonpi.git
cd salonpi
ls
```
:::

::: attendu
`ls` affiche les dossiers `server`, `web`, `pc-agent`, `gnome`, `livret`…
:::

::: astuce
**Réserver l'adresse IP du Pi.** Dans l'interface de ta box, cherche « bail DHCP statique » ou « réservation d'adresse » et associe une adresse fixe au Pi. Comme ça, son adresse ne changera jamais. C'est très utile pour le téléphone.
:::

**✅ Résultat du chapitre :** tu pilotes le Pi depuis ton PC, et le projet est dessus.
