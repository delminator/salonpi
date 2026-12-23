# Chapitre 10 — Aller plus loin

Tu as maintenant un salon connecté qui ne dépend d'aucun cloud. Quelques idées pour continuer :

## Idées faciles

- **Bouton « Soirée film »** sur le téléphone : dans `web/index.html`, ajoute un bouton ; dans `web/app.js`, enchaîne `action("ampli/alimentation", {allumer: true})`, `action("prise/lampe", {allumer: false})`…
- **Tout éteindre à 1 h du matin** : une tâche planifiée sur le Pi (`crontab -e`) qui appelle `curl` sur l'API de salonpi.
- **Notification « lave-linge terminé »** : une prise Shelly sous le lave-linge mesure sa consommation (`apower`). Quand elle retombe à presque 0, on envoie une notification.

## Idées moyennes

- **Afficher le titre de la musique** : sur le PC, `playerctl metadata title` donne le morceau en cours. Ajoute-le dans l'agent et affiche-le sur le téléphone.
- **Plus de commandes télé** : `cec-ctl --help-all` liste tout ce que le CEC sait faire (changer d'entrée, régler le volume de la télé…).
- **Anti-veille costaud** : si ta télé ignore la demande d'état, essaie d'envoyer une touche inoffensive, par exemple :
  `cec-ctl -d /dev/cec0 --to 0 --user-control-pressed ui-cmd=f5 --user-control-released`.

## Idées ambitieuses

- **HTTPS** sur le réseau local, pour que le téléphone accepte l'appli en vraie application installable (*PWA*).
- **Un écran tactile** sur le Pi, avec un vrai VU-mètre à aiguilles.
- **Home Assistant** : salonpi peut coexister avec, si un jour tu veux aller vers la domotique complète.

## Dépannage général

| Symptôme | Où regarder |
|---|---|
| Le téléphone ne se connecte plus | le Pi est-il allumé ? `ping 192.168.1.20` depuis le PC |
| Une action renvoie une erreur | `journalctl -u salonpi -f` sur le Pi |
| « jeton invalide » | le jeton de `config.toml` et celui du téléphone ou de `client.json` doivent être identiques |
| Le PC n'apparaît plus | `systemctl --user status salonpi-pc` sur le PC |

## Partager tes améliorations

Le projet est sous licence libre **GPLv3** : tu peux le modifier et le partager. Si tu ajoutes quelque chose de chouette, propose-le sur GitHub : c'est comme ça que les logiciels libres grandissent !
