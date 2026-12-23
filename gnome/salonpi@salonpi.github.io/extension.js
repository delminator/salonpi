// Extension GNOME « Salon » — une icône dans la barre du haut pour piloter salonpi.
// Réglages : ~/.config/salonpi/client.json  →  {"url": "http://salonpi.local:8780", "jeton": "..."}
// (le même fichier que la commande  salon  dans le terminal)

import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import St from 'gi://St';
import Soup from 'gi://Soup?version=3.0';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as Slider from 'resource:///org/gnome/shell/ui/slider.js';

// Permet d'utiliser "await" avec ces fonctions asynchrones de GLib/Soup.
Gio._promisify(Soup.Session.prototype, 'send_and_read_async');
Gio._promisify(Soup.Session.prototype, 'send_async');
Gio._promisify(Gio.DataInputStream.prototype, 'read_line_async');

const decodeur = new TextDecoder();
const encodeur = new TextEncoder();

function lireConfig() {
    const chemin = GLib.build_filenamev([GLib.get_user_config_dir(), 'salonpi', 'client.json']);
    try {
        const [, contenu] = GLib.file_get_contents(chemin);
        const conf = JSON.parse(decodeur.decode(contenu));
        conf.url = conf.url.replace(/\/+$/, '');
        return conf;
    } catch (e) {
        return null;
    }
}

const BoutonSalon = GObject.registerClass(
class BoutonSalon extends PanelMenu.Button {
    _init(extension) {
        super._init(0.0, 'Salon');
        this._extension = extension;
        this._session = new Soup.Session({timeout: 0});   // 0 = pas de coupure (flux direct)
        this._annulation = new Gio.Cancellable();
        this._attente = 0;
        this._miseAJour = false;
        this._minuteurVolume = 0;
        this._prises = new Map();

        this.add_child(new St.Icon({icon_name: 'audio-speakers-symbolic',
            style_class: 'system-status-icon'}));
        this._construireMenu();

        this.menu.connect('open-state-changed', (_menu, ouvert) => {
            if (ouvert)
                this._rafraichir();
        });

        this._conf = lireConfig();
        if (this._conf)
            this._ecouterDirect();
        else
            this._etat.label.text = 'Crée ~/.config/salonpi/client.json';
    }

    // ---------------------------------------------------------------- menu
    _construireMenu() {
        this._etat = new PopupMenu.PopupMenuItem('…', {reactive: false});
        this.menu.addMenuItem(this._etat);

        this._ampli = new PopupMenu.PopupSwitchMenuItem('Ampli', false);
        this._ampli.connect('toggled', (_item, allume) =>
            this._action('ampli/alimentation', {allumer: allume}));
        this.menu.addMenuItem(this._ampli);

        // Volume de l'ampli : deux boutons − et +
        const ligneVolume = new PopupMenu.PopupBaseMenuItem({activate: false});
        ligneVolume.add_child(new St.Label({text: 'Volume ampli', x_expand: true,
            y_align: Clutter.ActorAlign.CENTER}));
        for (const [texte, pas] of [['−', -1], ['+', 1]]) {
            const b = new St.Button({label: texte, style_class: 'button',
                style: 'padding: 4px 14px; margin-left: 6px;'});
            b.connect('clicked', () => this._action('ampli/volume', {pas}));
            ligneVolume.add_child(b);
        }
        this.menu.addMenuItem(ligneVolume);

        // Volume du PC : un curseur
        const lignePc = new PopupMenu.PopupBaseMenuItem({activate: false});
        lignePc.add_child(new St.Icon({icon_name: 'audio-volume-medium-symbolic',
            style_class: 'popup-menu-icon'}));
        this._curseur = new Slider.Slider(0);
        this._curseur.x_expand = true;
        this._curseur.connect('notify::value', () => {
            if (this._miseAJour)
                return;
            // on attend que le curseur ne bouge plus depuis 300 ms avant d'envoyer
            if (this._minuteurVolume)
                GLib.source_remove(this._minuteurVolume);
            this._minuteurVolume = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
                this._minuteurVolume = 0;
                this._action('pc/volume', {valeur: Math.round(this._curseur.value * 100)});
                return GLib.SOURCE_REMOVE;
            });
        });
        lignePc.add_child(this._curseur);
        this.menu.addMenuItem(lignePc);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Prises'));
        this._sectionPrises = new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this._sectionPrises);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Télé'));
        this._antiVeille = new PopupMenu.PopupSwitchMenuItem('Empêcher la veille', false);
        this._antiVeille.connect('toggled', (_item, actif) =>
            this._action('tele', {action: 'anti_veille', actif}));
        this.menu.addMenuItem(this._antiVeille);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction('Ouvrir la télécommande web', () => {
            if (this._conf)
                Gio.AppInfo.launch_default_for_uri(this._conf.url, null);
        });
        this.menu.addAction('Envoyer « coucou » au salon', () =>
            this._action('notification', {texte: 'Coucou depuis GNOME 👋',
                couleur: '#3584e4', source: 'gnome'}));
    }

    // ----------------------------------------------------------- réseau
    async _api(chemin, donnees) {
        const message = Soup.Message.new(donnees === undefined ? 'GET' : 'POST',
            `${this._conf.url}/api/${chemin}`);
        message.request_headers.append('X-Jeton', this._conf.jeton);
        if (donnees !== undefined) {
            message.set_request_body_from_bytes('application/json',
                new GLib.Bytes(encodeur.encode(JSON.stringify(donnees))));
        }
        const octets = await this._session.send_and_read_async(message,
            GLib.PRIORITY_DEFAULT, this._annulation);
        const reponse = JSON.parse(decodeur.decode(octets.get_data()) || '{}');
        if (message.get_status() !== Soup.Status.OK)
            throw new Error(reponse.erreur ?? `erreur ${message.get_status()}`);
        return reponse;
    }

    async _action(chemin, donnees) {
        if (!this._conf)
            return;
        try {
            await this._api(chemin, donnees);
            await this._rafraichir();
        } catch (e) {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                Main.notifyError('Salon', e.message);
        }
    }

    async _rafraichir() {
        this._conf = lireConfig();
        if (!this._conf)
            return;
        try {
            const e = await this._api('etat');
            this._afficher(e);
        } catch (err) {
            this._etat.label.text = `Pi injoignable (${this._conf.url})`;
        }
    }

    _afficher(e) {
        this._miseAJour = true;     // évite de renvoyer au Pi ce qu'il vient de nous dire
        this._etat.label.text = e.simulation ? 'salonpi — simulation' : `salonpi ${e.version}`;
        this._ampli.label.text = e.ampli.nom;
        this._ampli.setToggleState(e.ampli.allume);
        this._curseur.reactive = e.pc.en_ligne;
        if (e.pc.en_ligne)
            this._curseur.value = e.pc.volume / 100;
        this._antiVeille.setToggleState(e.tele.anti_veille);

        // Les prises : on (re)crée un interrupteur par prise
        this._sectionPrises.removeAll();
        for (const p of e.prises) {
            const item = new PopupMenu.PopupSwitchMenuItem(p.nom, p.allumee);
            item.connect('toggled', (_i, allume) =>
                this._action(`prise/${encodeURIComponent(p.id)}`, {allumer: allume}));
            this._sectionPrises.addMenuItem(item);
        }
        this._miseAJour = false;
    }

    // ------------------------------------- notifications du salon en direct
    async _ecouterDirect() {
        while (!this._annulation.is_cancelled()) {
            try {
                const url = `${this._conf.url}/api/direct?jeton=${encodeURIComponent(this._conf.jeton)}`;
                const message = Soup.Message.new('GET', url);
                const flux = await this._session.send_async(message,
                    GLib.PRIORITY_DEFAULT, this._annulation);
                if (message.get_status() !== Soup.Status.OK)
                    throw new Error(`erreur ${message.get_status()}`);
                const lecteur = new Gio.DataInputStream({base_stream: flux,
                    close_base_stream: true});
                let evenement = '';
                for (;;) {
                    const [ligne] = await lecteur.read_line_async(GLib.PRIORITY_DEFAULT,
                        this._annulation);
                    if (ligne === null)
                        break;      // le Pi a coupé : on se reconnectera
                    const texte = decodeur.decode(ligne);
                    if (texte.startsWith('event: ')) {
                        evenement = texte.slice(7);
                    } else if (texte.startsWith('data: ') && evenement === 'notification') {
                        const n = JSON.parse(texte.slice(6));
                        if (n.source !== 'gnome')
                            Main.notify('🔔 Salon', n.texte);
                    } else if (texte === '') {
                        evenement = '';
                    }
                }
            } catch (e) {
                if (e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                    return;
            }
            // on réessaie dans 10 secondes
            await new Promise(resolve => {
                this._attente = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 10, () => {
                    this._attente = 0;
                    resolve();
                    return GLib.SOURCE_REMOVE;
                });
            });
        }
    }

    destroy() {
        this._annulation.cancel();
        if (this._attente)
            GLib.source_remove(this._attente);
        if (this._minuteurVolume)
            GLib.source_remove(this._minuteurVolume);
        this._session.abort();
        super.destroy();
    }
});

export default class SalonExtension extends Extension {
    enable() {
        this._bouton = new BoutonSalon(this);
        Main.panel.addToStatusArea(this.uuid, this._bouton);
    }

    disable() {
        this._bouton?.destroy();
        this._bouton = null;
    }
}
