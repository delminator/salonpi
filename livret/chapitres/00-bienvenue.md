# Bienvenue dans ton salon connecté

Ce livret t'accompagne pas à pas pour transformer un **Raspberry Pi** en télécommande universelle du salon :

- 🔌 **allumer et éteindre l'ampli** (et d'autres prises) depuis ton téléphone, ton PC ou le terminal ;
- 🔊 **régler le volume** du PC (ou de l'ampli, s'il a une télécommande) ;
- 📺 **empêcher la télé de se mettre en veille** toute seule ;
- 📊 un **VU-mètre** qui danse sur la musique, sur le téléphone et sur un bandeau LED ;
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

## Le matériel

### L'essentiel (chapitres 1 à 3, 5 à 7, 9)

| Matériel | Pourquoi |
|---|---|
| Raspberry Pi 5 (4 Go) ou Raspberry Pi 4 | le cerveau du projet |
| Alimentation officielle du Pi | une alim faiblarde = plantages bizarres |
| Carte microSD 32 Go | le « disque dur » du Pi |
| Boîtier avec ventilateur | il va tourner jour et nuit |
| Une ou plusieurs prises connectées **Shelly** (Plug S Gen3 ou équivalent) | se pilotent en local, sans passer par Internet |
| Module récepteur infrarouge 38 kHz (TSOP38238 ou VS1838B) | pour apprendre les touches de la télécommande de la télé |
| Module émetteur infrarouge **avec transistor** (ou LED IR 940 nm + transistor 2N2222 + résistances) | pour « appuyer » sur les touches de la télé à ta place |
| Quelques fils Dupont femelle-femelle | pour brancher sans soudure |

### Pour le plan B HDMI-CEC (chapitre 4, optionnel)

| Matériel | Pourquoi |
|---|---|
| Câble micro-HDMI vers HDMI | pour parler à la télé par le câble |

### Pour le bandeau LED (chapitre 8, optionnel)

| Matériel | Pourquoi |
|---|---|
| Bandeau WS2812B 5 V (60 LED/m, 1 m) | des LED dont on choisit la couleur une par une |
| Alimentation 5 V 4 A | le Pi ne peut pas alimenter 60 LED |
| Convertisseur de niveau 74AHCT125 | le Pi parle en 3,3 V, le bandeau attend du 5 V |
| Condensateur 1000 µF et résistance 330 Ω | protègent le bandeau |

::: astuce
**Pourquoi un Raspberry Pi plutôt qu'une appli toute faite ?** Parce que tout reste chez toi (aucun compte, aucun cloud), que tu comprends ce qui se passe, et que tu peux ajouter n'importe quelle idée : un bouton « soirée film », un réveil en musique, une notification quand le lave-linge a fini…
:::
