# La liste des ingrédients {.unnumbered .ingredients}

Comme pour une recette : on fait les courses **avant** de commencer. Coche au fur et à mesure que tout arrive. Aucune soudure n'est nécessaire (sauf, peut-être, les picots du Pi : voir plus bas).

## 🧠 Le cerveau — chapitres 1, 5, 6

| ☐ | Ingrédient | Qté | Pourquoi |
|:-:|:--------------------------|:-:|:--------------------|
| ☐ | **Raspberry Pi Zero 2 W** ou **WH** (en kit : alim micro-USB 5 V, boîtier, adaptateur mini-HDMI) | 1 | le cerveau, caché près de la télé : pas d'écran, pas de clavier |
| ☐ | Carte microSD 32 Go (classe A1) | 1 | le « disque dur » du Pi |
| ☐ | *Si ton Pi est un « W » :* picots *GPIO hammer header* (ou barrette 2 × 20 à souder) | 1 | sans picots, rien ne se branche |

## 🔌 L'ampli — chapitre 2

| ☐ | Ingrédient | Qté | Pourquoi |
|:-:|:--------------------------|:-:|:--------------------|
| ☐ | Prise connectée **Shelly Plug S Gen3**, compatible prises françaises (type E) | 1 | allume et coupe l'ampli. Une de plus par appareil à piloter (lampe…) |

## 📺 La télé — chapitre 3

| ☐ | Ingrédient | Qté | Pourquoi |
|:-:|:--------------------------|:-:|:--------------------|
| ☐ | Module **émetteur** infrarouge 38 kHz (3 broches : DAT, VCC, GND) | 1 | « appuie » sur les touches de la télé à ta place |
| ☐ | Module **récepteur** infrarouge 38 kHz | 1 | apprend les touches de la vraie télécommande |
| ☐ | Fils Dupont **femelle-femelle** | 6 | relient les modules au Pi |

## 🌈 La barre LED façon console de salon — chapitre 8

| ☐ | Ingrédient | Qté | Pourquoi |
|:-:|:--------------------------|:-:|:--------------------|
| ☐ | Ruban **WS2812B 5 V**, 60 LED/m, 1 m | 1 | chaque LED prend la couleur qu'on veut |
| ☐ | Alimentation **5 V 2 A** (ou 4 A), fiche jack 5,5 × 2,1 mm | 1 | le ruban a sa propre alim, jamais celle du Pi |
| ☐ | Fiche jack DC **femelle** à bornier à vis | 1 | branche l'alim sans souder |
| ☐ | Puce **74AHCT125** (SN74AHCT125N, boîtier DIP-14) | 1 | traduit le 3,3 V du Pi en 5 V pour le ruban |
| ☐ | Condensateur **1000 µF** (10 V ou plus) | 1 | amortit le coup de jus à l'allumage |
| ☐ | Résistance **330 Ω** | 1 | protège l'entrée du ruban |
| ☐ | Breadboard 400 points | 1 | on monte tout dessus, sans soudure |
| ☐ | Fils Dupont **mâle-femelle** et **mâle-mâle** | ~10 | Pi → breadboard, et sur la breadboard |

## 🧰 Déjà à la maison

| ☐ | Quoi | Pour |
|:-:|:------------------------|:----------------------|
| ☐ | Le PC Fedora avec GNOME, relié à l'ampli par le jack | l'agent, la commande `salon`, l'extension GNOME |
| ☐ | Un téléphone | l'appli télécommande |
| ☐ | Un petit tournevis plat | le bornier de la fiche jack |
| ☐ | Facultatif : câble mini-HDMI vers HDMI (souvent dans le kit du Pi) | le plan B HDMI-CEC du chapitre 4 |

::: astuce
**Petits budgets :** les fils, résistances, condensateurs et la breadboard existent en lots ou en « kit de démarrage Arduino ». Il en restera plein pour tes projets suivants !
:::
