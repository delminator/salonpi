# Chapitre 6 — La télécommande sur le téléphone

**Objectif :** une icône « Salon » sur l'écran d'accueil du téléphone, qui s'ouvre comme une vraie application.

## 6.1 Un QR code pour ne rien recopier

D'abord, l'adresse IP du Pi et ton jeton :

::: commande
**Sur le Pi :**
```
hostname -I
grep jeton ~/salonpi/server/config.toml
```
:::

::: attendu
`hostname -I` affiche l'adresse IP du Pi, par exemple `192.168.1.20` (s'il y a une deuxième adresse, plus longue avec des `:`, ignore-la). `grep` cherche le mot « jeton » dans le fichier et affiche la ligne trouvée.
:::

Puis fabrique le QR code :

::: commande
**Sur le Pi** (remplace l'adresse IP et le jeton par les tiens) :
```
qrencode -t ansiutf8 "http://192.168.1.20:8780/#jeton=TON-JETON"
```
:::

Un QR code s'affiche dans le terminal. Scanne-le avec l'appareil photo du téléphone : la télécommande s'ouvre, et le téléphone retient le jeton.

::: astuce
On utilise l'**adresse IP** plutôt que `salonpi.local`, parce que beaucoup de téléphones Android ne trouvent pas les noms en `.local`. Et la partie après le `#` n'est jamais envoyée sur le réseau : le jeton reste dans le téléphone.
:::

## 6.2 L'ajouter à l'écran d'accueil

- **Android (Chrome)** : menu **⋮**, puis **Ajouter à l'écran d'accueil**.
- **iPhone (Safari)** : bouton **Partager**, puis **Sur l'écran d'accueil**.

L'icône verte « Salon » apparaît, et la page s'ouvre en plein écran, sans barre d'adresse.

## 6.3 Comment ça marche ?

Ouvre `web/app.js` : c'est le programme de la page. Deux mécanismes à retenir :

- **`fetch()`** : quand tu appuies sur un bouton, la page envoie une petite requête au Pi (par exemple `POST /api/ampli/alimentation`), exactement comme `curl` au chapitre 2.
- **`EventSource`** : la page garde une connexion ouverte avec le Pi, qui lui **pousse** le VU-mètre et les notifications en direct (`/api/direct`). C'est ce qu'on appelle des *Server-Sent Events*.

::: astuce
**Premier bidouillage :** dans `web/style.css`, change la couleur `--accent: #19c37d;` (vert) par `#ff7a00` (orange), puis recharge la page. Tu viens de personnaliser ton application !
:::

**✅ Résultat du chapitre :** le salon se pilote depuis le canapé.
