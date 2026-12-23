# Chapitre 5 — Le serveur salonpi

**Objectif :** lancer le programme qui réunit tout (prises, ampli, télé), d'abord en simulation, puis pour de vrai, et le faire démarrer tout seul.

## 5.1 Essai en simulation

Le mode **simulation** fait semblant d'avoir tout le matériel : rien ne s'allume pour de vrai, le programme écrit juste ce qu'il *aurait* fait. C'est parfait pour découvrir sans rien casser.

::: commande
**Sur le Pi :**
```
cd ~/salonpi/server
python3 salonpi.py --simulation
```
:::

::: attendu
```
19:53:40 VU-mètre : écoute UDP sur le port 8791
19:53:40 salonpi 0.1.0 (SIMULATION) → http://salonpi.local:8780/
```
:::

Sur le PC, ouvre `http://salonpi.local:8780/#jeton=change-moi` dans le navigateur. Clique sur les boutons et regarde le terminal du Pi : chaque clic y laisse une ligne `[simulation] …`.

Arrête le serveur avec **Ctrl+C**.

## 5.2 La configuration

::: commande
```
cp config.example.toml config.toml
nano config.toml
```
:::

Le fichier est commenté ligne par ligne. Les points importants :

1. **Le jeton** : un mot de passe partagé entre le Pi, le téléphone, le PC et GNOME. Génères-en un :

   ::: commande
   ```
   python3 -c "import secrets; print(secrets.token_urlsafe(16))"
   ```
   :::

   et colle-le à la place de `change-moi`.

2. **Les prises** : pour chaque prise Shelly, mets `type = "shelly"` et son adresse IP.
3. **L'ampli** : `alimentation = "prise:ampli"` (chapitre 2), et `volume = "aucun"` s'il n'a pas de télécommande : les boutons − / + régleront alors le volume du PC.
4. **La télé** : `mode = "ir"` et `anti_veille_minutes = 60` (chapitre 3).
5. **Le PC** : l'adresse de ton PC (chapitre 7), par exemple `http://mon-pc.local:8790`.

::: astuce
Ce format s'appelle **TOML**. Les `[sections]` regroupent les réglages, et `[[prises]]` (double crochet) veut dire « un élément de plus dans la liste des prises » : copie le bloc pour ajouter une prise.
:::

Relance sans `--simulation` :

::: commande
```
python3 salonpi.py
```
:::

Les boutons agissent maintenant pour de vrai !

## 5.3 Démarrage automatique

On va confier salonpi à **systemd**, le chef d'orchestre de Linux : il le lance au démarrage et le relance s'il plante.

::: commande
```
cd ~/salonpi
bash install/installer-pi.sh
```
:::

Le script (lis-le, il est court !) :

- ajoute ton utilisateur aux groupes qui ont le droit d'utiliser le matériel (`video` pour l'infrarouge et le CEC, `spi` pour les LED) ;
- installe le fichier `systemd/salonpi.service` dans le système ;
- active et démarre le service.

Les commandes utiles pour la suite :

| Commande | Effet |
|---|---|
| `systemctl status salonpi` | est-ce que ça tourne ? |
| `journalctl -u salonpi -f` | voir le journal en direct (Ctrl+C pour quitter) |
| `sudo systemctl restart salonpi` | relancer après avoir modifié `config.toml` |

**✅ Résultat du chapitre :** salonpi démarre tout seul avec le Pi.
