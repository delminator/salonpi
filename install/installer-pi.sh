#!/usr/bin/env bash
# Raccourci du chapitre 5 : installe salonpi comme service sur le Raspberry Pi.
# À lancer depuis le dossier du projet :   bash install/installer-pi.sh
set -euo pipefail
DOSSIER="$(cd "$(dirname "$0")/.." && pwd)"
CONF="$DOSSIER/server/config.toml"

if [[ ! -f "$CONF" ]]; then
    JETON="$(python3 -c 'import secrets; print(secrets.token_urlsafe(16))')"
    sed "s/^jeton = \"change-moi\"/jeton = \"$JETON\"/" "$DOSSIER/server/config.example.toml" > "$CONF"
    echo "✓ config.toml créé avec un jeton tout neuf : $JETON"
    echo "  (note-le : le téléphone, le PC et GNOME en auront besoin)"
else
    echo "✓ config.toml existe déjà, je n'y touche pas"
fi

# Les groupes qui donnent accès au matériel : CEC et infrarouge (video), LED (spi), GPIO (gpio)
for groupe in video spi gpio; do
    getent group "$groupe" >/dev/null && sudo usermod -aG "$groupe" "$USER"
done

sed -e "s#UTILISATEUR#$USER#" -e "s#DOSSIER#$DOSSIER#g" "$DOSSIER/systemd/salonpi.service" \
    | sudo tee /etc/systemd/system/salonpi.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now salonpi
echo "✓ salonpi tourne. Vérifie avec :  systemctl status salonpi"
echo "  Page web : http://$(hostname).local:8780/"
