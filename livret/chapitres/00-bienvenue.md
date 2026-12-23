# Bienvenue dans ton salon connecté

*Un projet de la collection **kidcode ado** : de vrais projets, du vrai matériel, et tout le code à toi.*

Ce livret t'accompagne pas à pas pour transformer un **Raspberry Pi** en télécommande universelle du salon :

- 🔌 **allumer et éteindre l'ampli** (et d'autres prises) depuis ton téléphone, ton PC ou le terminal ;
- 🔊 **régler le volume** du PC (ou de l'ampli, s'il a une télécommande) ;
- 📺 **empêcher la télé de se mettre en veille** toute seule ;
- 🌈 une **barre LED** derrière la télé, façon console de salon : elle se remplit au démarrage du PC et pendant les téléchargements Steam, danse sur la musique (VU-mètre) ;
- 🎮 **les copains en ligne** : quand un ami se connecte sur Steam ou Discord, la barre s'anime et une notification propose « on y va ? » ;
- 🔔 un **bandeau de notifications** : un message envoyé depuis le téléphone s'affiche sur le PC, et inversement ;
- 🖥️ une **icône dans la barre de GNOME** pour tout piloter sans quitter ton bureau.

Tout le code est fourni et commenté en français. Tu n'as pas besoin de savoir programmer : chaque commande est expliquée. Mais si tu as envie de bidouiller, tout est fait pour que tu puisses modifier et ajouter tes propres idées.

## Comment lire ce livret

Chaque chapitre se termine par **un résultat visible** : une prise qui s'allume, un bouton qui marche, une LED qui clignote. Fais-les dans l'ordre, ils s'appuient les uns sur les autres. Tu n'es pas obligé de tout faire : les chapitres 4 (HDMI-CEC) et 8 (bandeau LED) sont optionnels.

Tu croiseras ces encadrés :

::: commande
Une commande à taper dans le terminal. Tape-la telle quelle (ou copie-la), puis appuie sur **Entrée**.
:::

::: attendu
Ce que tu dois voir si tout s'est bien passé.
:::

::: probleme
Si ça ne marche pas : les causes les plus fréquentes et comment les corriger.
:::

::: astuce
Un conseil, un raccourci ou une explication pour les curieux.
:::

## Deux machines, deux terminaux

Tu vas travailler sur **deux ordinateurs** :

| Où ? | Comment tu le reconnais | Rôle |
|---|---|---|
| **Ton PC Fedora** | l'invite ressemble à `toi@ton-pc:~$` | là où tu es assis, avec GNOME |
| **Le Raspberry Pi** | l'invite ressemble à `toi@salonpi:~$` | le petit boîtier près de la télé |

Avant chaque commande, regarde bien **où** tu dois la taper. En cas de doute, regarde le nom après le `@`.

## Ta trousse de survie du terminal

Six réflexes qui font gagner un temps fou. Essaie-les tout de suite dans un terminal (sur Fedora : touche **Super**, puis tape « Terminal ») :

| Touche ou commande | Ce que ça fait |
|---|---|
| **Tab** | complète automatiquement : tape `cd Doc` puis **Tab**, et le terminal écrit `cd Documents/` à ta place. Si rien ne se passe, appuie deux fois : il te montre les choix possibles. |
| **Flèche ↑** | rappelle les commandes précédentes : inutile de retaper. |
| **Ctrl+C** | arrête le programme en cours (dans le terminal, ce n'est **pas** « copier » !). |
| **Ctrl+Maj+C / Ctrl+Maj+V** | copier / coller dans le terminal. Pratique pour les commandes de ce livret. |
| `pwd`, `ls`, `cd dossier`, `cd ..`, `cd ~` | où suis-je ? / qu'y a-t-il ici ? / entrer dans un dossier / remonter d'un cran / rentrer à la maison |
| `commande --help` | l'aide rapide de presque n'importe quelle commande. `man commande` pour le manuel complet (**q** pour quitter). |

::: astuce
Une commande qui ne répond rien, c'est en général **bon signe** : sous Linux, pas de nouvelles, bonnes nouvelles. Les erreurs, elles, s'affichent toujours.
:::

## Le matériel

Tout est listé au début du livret, dans **la liste des ingrédients**. Quelques précisions :

::: astuce
**Pourquoi un Pi Zero 2 ?** salonpi ne fait que de petites choses : répondre au téléphone, allumer des LED, envoyer un signal infrarouge. Le Pi Zero 2 W suffit largement et coûte bien moins cher qu'un Pi 5. Tout le livret marche aussi avec un Pi 3, 4 ou 5 si tu en as un qui traîne.
:::

::: probleme
**W ou WH ?** Le « H » veut dire que les **picots** (la rangée de 40 broches) sont déjà soudés. Sans eux, impossible de brancher l'infrarouge et le bandeau. Ton Pi est un « W » sans picots ? Ajoute un *GPIO hammer header* (des picots qu'on enfonce au marteau, sans soudure, le kit fournit l'outil), ou soude une barrette de 2 × 20 picots.
:::

::: astuce
**Pourquoi un Raspberry Pi plutôt qu'une appli toute faite ?** Parce que tout reste chez toi (aucun compte, aucun cloud), que tu comprends ce qui se passe, et que tu peux ajouter n'importe quelle idée : un bouton « soirée film », un réveil en musique, une notification quand le lave-linge a fini…
:::
