# Kisnt Control

An open-source, cross-platform (Linux · Windows · macOS) configurator for the **Kisnt KN85**
mechanical keyboard. Kisnt only ships a Windows driver, so this app re-implements everything that
driver can control, based on its reverse-engineered protocol (see [PROTOCOL.md](PROTOCOL.md)).

![Lighting effects](docs/screenshots/lighting.png)

| Feature | USB cable | 2.4 GHz |
|---|---|---|
| 19 firmware lighting effects (colour, rainbow, brightness, speed, direction) | ✅ | ✅ |
| Per-key RGB with presets, and reading colours back from the keyboard | ✅ | write only |
| Key remapping on the base and Fn layers (keys, shortcuts, mouse, media, disable…) | ✅ | ✅ |
| Onboard macros (record, edit delays, type text, mouse clicks; 5 playback modes) | ✅ | ✅ |
| Windows-key / Alt+F4 / Alt+Tab lock, Fn momentary/toggle, sleep timer, debounce | ✅ | ✅ |
| Live effects: music visualiser, screen sync, rainbow wave (streamed from the PC) | ✅ ~36 fps | music only |
| "Open website / program" keys (handled by the app while it runs) | ✅* | ✅ |
| Sleep/wake status | – | ✅ |
| Battery level (read while the keyboard is in Bluetooth mode) | – | – (Bluetooth only) |
| Reset / factory reset, profile import/export | ✅ | ✅ |

\* The wired path for host-action notifications is not yet confirmed on hardware.

**Verified on a real KN85 over USB:** lighting effects, per-key RGB write + read-back, live
streaming, key remapping (base and Fn layers) and onboard macros. Settings, all 2.4 GHz paths and
macOS/Windows builds follow the same decoded protocol but have not been tested on hardware yet.

Not included on purpose: firmware flashing (risk of bricking the board) and the LCD/TFT tools
that only apply to models with a screen. Bluetooth mode cannot be configured; the firmware
only accepts settings over USB or the receiver.

## Screenshots

| Per-key RGB | Key mapping |
|---|---|
| ![Per-key RGB](docs/screenshots/per-key-rgb.png) | ![Key mapping](docs/screenshots/key-mapping.png) |

| Macros | Live effects |
|---|---|
| ![Macros](docs/screenshots/macros.png) | ![Live effects](docs/screenshots/live-effects.png) |

| Settings |
|---|
| ![Settings](docs/screenshots/settings.png) |

## Run from source

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv run kisnt-control          # GUI
uv run kisnt-control list     # CLI: show connected interfaces
uv run kisnt-control effect static --color ff6e00
```

### Linux permissions

The app talks to `/dev/hidraw*`. Most desktops already give the logged-in user access; if the app
says it cannot open the keyboard, install the udev rule once:

```sh
sudo cp packaging/linux/70-kisnt-kn85.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger
```

The app uses the kernel `hidraw` interface, so your keyboard keeps working normally while it
is being configured.

### macOS

The KN85 identifies itself as an Apple keyboard. If macOS asks for **Input Monitoring**
permission the first time, allow it (System Settings → Privacy & Security).

## Build standalone apps

```sh
cd packaging
uv run pyinstaller --noconfirm --distpath ../dist --workpath ../build kisnt-control.spec
```

PyInstaller does not cross-compile: build on each OS, or push a `v*` tag and let the GitHub
Actions workflow in `.github/workflows/build.yml` produce Windows, macOS and Linux bundles.

## Tests

```sh
uv run pytest
```

## License

[MIT](LICENSE). Not affiliated with Kisnt or Shenzhen Youwei Technology.
