# salonpi 🎛️

<p align="center"><img src="livret/kidcode-ado.svg" width="160" alt="kidcode ado"></p>

*A **kidcode ado** project — real hardware, real code, a step-by-step booklet in French.* The booklet PDF is attached to each [release](https://github.com/delminator/salonpi/releases).

Turn a **Raspberry Pi** into a universal living-room remote, controlled from your **phone**, your **GNOME desktop** and the **terminal**, with no cloud and no account.

- 🔌 switch the amplifier and smart plugs (Shelly, local API) on and off
- 🔊 PC volume (PipeWire), or amplifier volume if it has an IR remote
- 🎮 friends online: Steam (Web API) and Discord (via Lanyard) → notification + LED animation
- ⏳ LED loading bar: Steam download progress from the PC, or anything via `POST /api/leds`
- 📺 keep the TV awake by replaying a harmless remote key (infrared; HDMI-CEC as a fallback)
- 📊 a live **VU meter**, measured on the PC and shown on the phone and on an LED strip (WS2812B)
- 🔔 notifications shared between phone, GNOME and the LED strip

Everything runs in **simulation mode** without any hardware, so you can try it right away.

A step-by-step **French booklet** for beginners is included (`livret/`): every command is explained, and every chapter ends with something that visibly works.

## Quick try (no hardware)

```bash
python3 server/salonpi.py --simulation
# open http://localhost:8780/#jeton=change-moi
```

## Layout

| Folder | What |
|---|---|
| `server/` | the Pi server (Python standard library only) + `config.example.toml` |
| `web/` | the phone remote (installable web app) |
| `pc-agent/` | Fedora agent: remote PC volume (`wpctl`) + VU meter (`parec`) sent over UDP |
| `cli/salon` | command-line client |
| `gnome/` | GNOME Shell extension (GNOME 45+) |
| `install/` | install scripts for the Pi and the PC |
| `livret/` | the booklet (Markdown → HTML → PDF with pandoc + WeasyPrint: `livret/build.sh`) |

## Architecture

```
 phone (web app) ─┐
 GNOME extension ─┼── HTTP + token ──►  Raspberry Pi: salonpi  ──► Shelly plugs (HTTP)
 salon (CLI) ─────┘     ◄── SSE ────          │                ──► TV (infrared)       
                                              │                ──► TV (HDMI-CEC, opt.)
 PC Fedora: salonpi-pc ── UDP VU levels ──►   │                ──► LED strip (SPI)
            (wpctl/parec) ◄── HTTP volume ────┘
```

## License

GPLv3. Written with the help of Claude (Anthropic).
