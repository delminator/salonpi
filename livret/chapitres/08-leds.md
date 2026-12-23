# Chapitre 8 — Le bandeau LED : VU-mètre, barre de chargement et copains en ligne

**Objectif :** un bandeau lumineux derrière la télé qui danse sur la musique, se remplit comme une barre de chargement pendant les téléchargements Steam, et s'anime quand un copain se connecte pour jouer.

## 8.1 Le branchement

**Tout débranché, Pi compris.** Ce chapitre se monte sur la **breadboard**, sans soudure.

### Le schéma d'ensemble

```
Alim 5 V ─► fiche jack à bornier (+) ──┬──────────────► fil ROUGE du bandeau (+5V)
                                       │
                                  [1000 µF]   (bande grise « − » vers GND)
                                       │
            fiche jack à bornier (−) ──┴──┬───────────► fil BLANC du bandeau (GND)
                                          └───────────► GND du Pi (broche 6)

Pi broche 19 (GPIO 10) ──► 74AHCT125 ──► [330 Ω] ──► fil VERT du bandeau (DIN)
```

Les trois règles d'or :

1. **Le bandeau ne s'alimente jamais par le Pi** : il a sa propre alim 5 V, et le Pi garde la sienne.
2. **Masse commune** : le GND de l'alim, du bandeau et du Pi sont reliés.
3. **Le convertisseur 74AHCT125** transforme le signal 3,3 V du Pi en 5 V pour le bandeau. Sans lui, ça marche… parfois.

::: probleme
- **Le sens du bandeau** : de petites flèches sont imprimées dessus. On branche au **début**, là où la flèche part. Brancher à l'autre bout ne casse rien, mais rien ne s'allume.
- **Les couleurs des fils** varient d'un fabricant à l'autre. Fie-toi aux inscriptions sur le bandeau : `5V` (ou `+5V`), `GND`, et `DIN` (ou `DI`).
- **Le condensateur a un sens** : la bande grise marquée « − » va au GND.
:::

### La puce 74AHCT125, broche par broche

Enfonce la puce **à cheval sur la rainure** du milieu de la breadboard. L'encoche (ou le petit rond) indique la **broche 1** : en haut à gauche quand l'encoche est en haut. Les broches se comptent ensuite vers le bas, puis remontent de l'autre côté :

```
                 ┌────U────┐
         GND ─ 1─┤ 1OE VCC ├─14─ +5V
  Pi GPIO 10 ─ 2─┤ 1A  4OE ├─13─ +5V
 330 Ω → DIN ─ 3─┤ 1Y   4A ├─12─ GND
         +5V ─ 4─┤ 2OE  4Y ├─11─ (rien)
         GND ─ 5─┤ 2A  3OE ├─10─ +5V
      (rien) ─ 6─┤ 2Y   3A ├─9 ─ GND
         GND ─ 7─┤ GND  3Y ├─8 ─ (rien)
                 └─────────┘
```

| Broche | Va vers | Pourquoi |
|---|---|---|
| 14 | +5V de l'alim | alimente la puce **en 5 V** : c'est ce qui donne un signal 5 V en sortie |
| 7 | GND | la masse |
| 1 | GND | active la porte n° 1 (elle s'active quand cette broche est à 0) |
| 2 | broche 19 du Pi (GPIO 10) | le signal 3,3 V qui arrive du Pi |
| 3 | résistance 330 Ω, puis DIN du bandeau | le signal 5 V qui repart vers le bandeau |
| 4, 10, 13 | +5V | désactivent les trois portes qu'on n'utilise pas |
| 5, 9, 12 | GND | évitent que les entrées inutilisées « flottent » |

::: astuce
La puce a quatre portes identiques, on n'en utilise qu'une. Il en reste 9 dans le sachet : de quoi recommencer si tu te trompes !
:::

## 8.2 Activer SPI et installer la bibliothèque

::: commande
**Sur le Pi :**
```
sudo raspi-config nonint do_spi 0
python3 -m venv --system-site-packages ~/salonpi-venv
~/salonpi-venv/bin/pip install adafruit-circuitpython-neopixel-spi
```
:::

- La première ligne active SPI (le `0` veut dire « oui », c'est piégeux !).
- Raspberry Pi OS demande d'installer les bibliothèques Python dans un **environnement virtuel** (`venv`) : un dossier à part, qui ne mélange rien avec le système.

## 8.3 Dire à salonpi d'utiliser le bandeau

Dans `config.toml` :

```
[leds]
mode = "spi"
nombre = 60
luminosite = 0.3
```

::: probleme
**Avec une alimentation 5 V 2 A, ne dépasse pas `luminosite = 0.5`.** 60 LED en blanc à fond tirent environ 3,6 A : l'alim chaufferait et le bandeau clignoterait. À 0,3, elles tirent au plus 1,1 A, et c'est déjà très lumineux dans un salon le soir.
:::

Puis on dit au service d'utiliser le Python du `venv` :

::: commande
```
sudo sed -i 's#/usr/bin/python3#/home/'$USER'/salonpi-venv/bin/python3#' /etc/systemd/system/salonpi.service
sudo systemctl daemon-reload
sudo systemctl restart salonpi
```
:::

::: attendu
Lance de la musique sur le PC : le bandeau s'allume du centre vers les bords, vert puis rouge. Envoie une notification depuis le téléphone : tout le bandeau flashe dans sa couleur.
:::

::: probleme
- **Rien ne s'allume** : `journalctl -u salonpi` affiche-t-il « LED : impossible d'ouvrir le bandeau » ? Vérifie SPI (`ls /dev/spidev*`) et que ton utilisateur est dans le groupe `spi` (`groups`).
- **Couleurs fausses** (rouge et vert inversés) : dans `salonpi.py`, remplace `neopixel_spi.GRB` par `neopixel_spi.RGB`.
- **Le Pi redémarre quand les LED s'allument** : le bandeau tire son courant du Pi. Revois la règle d'or n° 1.
:::

## 8.4 Sans bandeau ? L'aperçu sur le téléphone

Dans l'appli du téléphone, ouvre **« Aperçu du bandeau LED »** : tu vois en direct ce que le Pi affiche (ou afficherait). Pratique pour tester les effets avant d'avoir soudé quoi que ce soit, même en mode simulation.

## 8.5 La barre de chargement

Le bandeau se remplit de gauche à droite, avec un reflet qui le parcourt :

- **au démarrage du Pi**, pendant 2 secondes : le signe que salonpi est prêt ;
- **pendant un téléchargement Steam sur le PC** : l'agent du PC (chapitre 7) lit la progression dans les fichiers de Steam et l'envoie au Pi toutes les 3 secondes.

Pour vérifier que l'agent trouve bien Steam :

::: commande
**Sur le PC :**
```
python3 ~/salonpi/pc-agent/salonpi_pc.py --test-steam
```
:::

Lance la mise à jour d'un jeu dans Steam.

::: attendu
Une barre progresse dans le terminal, avec le nom du jeu et le pourcentage. Steam n'écrit pas la progression à chaque seconde : la barre avance par à-coups, c'est normal.
:::

Elle joue aussi quand **tu allumes le PC** (en fait : quand tu ouvres ta session, car c'est là que l'agent démarre), et elle se **vide** quand tu l'éteins.

### Choisir les couleurs

Chaque LED du bandeau peut prendre n'importe quelle couleur, indépendamment des autres. Dans `config.toml` :

```
[leds]
barre = "arc-en-ciel"
```

- `"unie"` : une seule couleur (bleu pour Steam) ;
- `"arc-en-ciel"` : toutes les couleurs, qui défilent doucement le long de la barre ;
- `["#00ffcc", "#0066ff", "#cc00ff"]` : un **dégradé** entre tes couleurs, de gauche à droite. Mets-en autant que tu veux.

::: astuce
Pour trouver le code d'une couleur (`#ff8800`…), cherche « color picker » dans ton navigateur : il affiche le code de la couleur que tu choisis.
:::

Tu peux aussi piloter la barre toi-même, pour n'importe quoi d'autre (une sauvegarde, un rendu vidéo…) :

::: commande
```
curl -H "X-Jeton: TON-JETON" -d '{"progression": 0.5}' http://salonpi.local:8780/api/leds
```
:::

`0.5` = à moitié remplie. `null` = « ça charge » sans pourcentage (un point lumineux fait des allers-retours). `false` = on arrête. Sans nouvelles pendant 30 secondes, la barre s'éteint toute seule.

## 8.6 Les copains en ligne (Steam et Discord)

Quand un copain se connecte, ou lance un jeu, salonpi :

1. envoie une **notification** au téléphone et à GNOME (« Copain joue à … — on y va ? ») ;
2. fait partir **deux comètes** des bords du bandeau : à gauche dans la couleur du service (bleu Steam, violet Discord), à droite dans **la couleur du copain**. Elles se croisent, puis tout le bandeau s'allume en dégradé de l'une à l'autre ;
3. laisse un **petit témoin** qui respire au bout du bandeau tant que le copain est en ligne.

### Steam

1. **Une clé d'API** (gratuite) : connecte-toi sur `https://steamcommunity.com/dev/apikey`, mets `salonpi` comme nom de domaine, et copie la clé. **Garde-la secrète** : c'est comme un mot de passe. (Steam refuse la clé aux comptes « limités », ceux qui n'ont jamais rien acheté.)
2. **Le SteamID du copain** : 17 chiffres qui commencent par `7656119`. Demande-lui son lien de profil Steam, et colle-le sur un site comme steamid.io pour obtenir le « steamID64 ».
3. Le copain doit avoir un **profil public**, avec les « détails des jeux » publics, sinon Steam ne dit pas à quoi il joue.

### Discord

Discord ne donne pas cette information aux petits programmes comme le nôtre. On passe par **Lanyard**, un service gratuit et libre : le copain rejoint simplement le serveur Discord de Lanyard (le lien est sur `https://github.com/Phineas/lanyard`), et son statut devient lisible.

1. **L'identifiant Discord du copain** : dans Discord, **Paramètres → Avancés → Mode développeur**, puis clic droit sur son nom → **Copier l'identifiant**.
2. Vérifie que Lanyard le voit :

::: commande
```
curl https://api.lanyard.rest/v1/users/SON-IDENTIFIANT
```
:::

::: attendu
Une réponse qui contient `"success":true` et `"discord_status":"online"` (ou `idle`, `dnd`, `offline`).
:::

::: astuce
Lanyard rend le statut Discord du copain **lisible par tout le monde** qui connaît son identifiant. Demande-lui son accord : c'est lui qui choisit en rejoignant (ou en quittant) le serveur.
:::

### Le dire à salonpi

Dans `config.toml` :

```
[presence]
cle_steam = "TA-CLÉ-STEAM"
intervalle_secondes = 60

[[presence.copains]]
nom = "Copain"
steam_id = "76561190000000000"
discord_id = "123456789012345678"
couleur = "#ff8800"     # sa couleur à lui (facultatif)
```

Copie le bloc `[[presence.copains]]` pour chaque copain. Puis `sudo systemctl restart salonpi`.

Pas de copain sous la main pour tester ? Fais semblant :

::: commande
```
curl -H "X-Jeton: TON-JETON" -d '{"nom": "Copain", "service": "steam", "jeu": "Un super jeu"}' http://salonpi.local:8780/api/copains/simuler
```
:::

::: attendu
Les comètes bleues traversent le bandeau, et la notification arrive sur le téléphone et dans GNOME.
:::

**✅ Résultat du chapitre :** le salon s'illumine en rythme, se remplit pendant les téléchargements, et te prévient quand les copains sont là.
