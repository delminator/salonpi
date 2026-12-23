#!/usr/bin/env bash
# Raccourci des chapitres 7 et 9 : installe sur le PC Fedora
#   - l'agent salonpi-pc (volume + VU-mètre), en service utilisateur
#   - la commande  salon  dans le terminal
#   - l'extension GNOME « Salon »
# Usage :  bash install/installer-pc.sh salonpi.local MON-JETON
set -euo pipefail
PI="${1:?Usage : $0 <nom-du-pi> <jeton>}"
JETON="${2:?Usage : $0 <nom-du-pi> <jeton>}"
DOSSIER="$(cd "$(dirname "$0")/.." && pwd)"
UUID="salonpi@delminator.github.io"

# 1. l'agent
mkdir -p ~/.local/share/salonpi ~/.config/systemd/user
cp "$DOSSIER/pc-agent/salonpi_pc.py" ~/.local/share/salonpi/
sed -e "s#--pi PI#--pi $PI#" -e "s#--jeton JETON#--jeton $JETON#" \
    "$DOSSIER/systemd/salonpi-pc.service" > ~/.config/systemd/user/salonpi-pc.service
systemctl --user daemon-reload
systemctl --user enable --now salonpi-pc
echo "✓ agent salonpi-pc démarré"

# 2. le pare-feu de Fedora doit laisser le Pi parler à l'agent (port 8790)
if command -v firewall-cmd >/dev/null; then
    sudo firewall-cmd --permanent --add-port=8790/tcp >/dev/null
    sudo firewall-cmd --reload >/dev/null
    echo "✓ port 8790 ouvert dans le pare-feu"
fi

# 3. la commande salon + ses réglages
mkdir -p ~/.local/bin ~/.config/salonpi
install -m 755 "$DOSSIER/cli/salon" ~/.local/bin/salon
printf '{\n  "url": "http://%s:8780",\n  "jeton": "%s"\n}\n' "$PI" "$JETON" > ~/.config/salonpi/client.json
chmod 600 ~/.config/salonpi/client.json
echo "✓ commande salon installée (essaie :  salon etat)"

# 4. l'extension GNOME
mkdir -p ~/.local/share/gnome-shell/extensions
cp -r "$DOSSIER/gnome/$UUID" ~/.local/share/gnome-shell/extensions/
echo "✓ extension copiée. Déconnecte-toi puis reconnecte-toi, puis :"
echo "    gnome-extensions enable $UUID"
