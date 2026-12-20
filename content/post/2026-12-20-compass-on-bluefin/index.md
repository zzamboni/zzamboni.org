+++
title = "Compass on Bluefin: a Linux launcher with working snippets"
author = ["Diego Zamboni"]
summary = "How I set up Compass on Fedora Bluefin with working snippets, clipboard history, GNOME shortcuts and a safe way to roll back."
date = 2026-12-20T00:00:00+01:00
tags = ["linux", "mac", "bluefin", "gnome", "wayland", "howto"]
draft = true
creator = "Emacs (Org mode + ox-hugo)"
series = ["Linux on Mac"]
series_order = 4
+++

I've been using Linux on my old MacBook Pro, and one thing I missed from macOS was Raycast. Not so much the app launcher, but the little extras: clipboard history, quick commands, and especially text snippets. I found [Compass](https://github.com/tuna-os/compass), and it turns out to be a pretty nice replacement.

I'm running Fedora Bluefin with GNOME on Wayland. Compass works well here, but getting *all* its features working took a few extra steps. Here's what finally worked for me.

Bluefin briefly shipped Compass through an experimental Homebrew tap, then [removed it](https://github.com/ublue-os/bluefin/pull/5237) after some desktop issues. I had the Homebrew 0.28.8 build working, but wanted to try 0.30.2. The [official AppImage](https://github.com/tuna-os/compass/releases/tag/v0.30.2) made that easy. I also kept my old Homebrew install around, just in case.

## Why the AppImage instead of Flatpak?

The Flatpak is the easiest way to install Compass, but it doesn't include the keyboard input helper needed for *automatic* snippet expansion. You can still pick a snippet from the launcher, but typing a keyword and having it expand anywhere requires a native helper that can read keyboard events.

That's the part I really wanted, so I used the AppImage.

## Install it without losing the old version

I put each version in its own directory and use a `current` symlink to choose which one runs:

```sh
mkdir -p ~/.local/opt/compass/0.30.2
cd ~/.local/opt/compass/0.30.2

curl -fLO https://github.com/tuna-os/compass/releases/download/v0.30.2/Compass-x86_64.AppImage
curl -fLO https://github.com/tuna-os/compass/releases/download/v0.30.2/Compass-x86_64.AppImage.sha256
sha256sum -c Compass-x86_64.AppImage.sha256
chmod +x Compass-x86_64.AppImage

ln -sfn 0.30.2 ~/.local/opt/compass/current
```

When a new version comes out, I can install it beside this one and change the symlink. No need to overwrite a working version.

## The trick to getting snippets to expand

Initially, `compass doctor` said the input server was running and could inject keystrokes, but typing my keywords did nothing. The useful clue was in `compass logs`:

```text
Failed to open /dev/input/event0: Permission denied (os error 13)
no keyboard could be opened under /dev/input; snippet keywords will not expand
```

The AppImage can't carry Linux file capabilities inside it. The [Compass documentation](https://github.com/tuna-os/compass/blob/v0.30.2/packaging/README.md#the-input-server) says to extract the input helper, grant it `CAP_DAC_OVERRIDE`, and point Compass to that copy:

```sh
./Compass-x86_64.AppImage --appimage-extract usr/libexec/compass/compass-input-server
cp squashfs-root/usr/libexec/compass/compass-input-server ./compass-input-server
sudo setcap cap_dac_override+ep ./compass-input-server
getcap ./compass-input-server
```

This is a real privilege: `CAP_DAC_OVERRIDE` can bypass ordinary file permissions. Only do it for a helper you trust, and remember to repeat it when you install a newer version.

I made a small wrapper at `~/bin/compass` so the helper is always configured, even when I start Compass outside systemd:

```sh
#!/bin/sh
export COMPASS_INPUT_SERVER_BIN="$HOME/.local/opt/compass/current/compass-input-server"
exec "$HOME/.local/opt/compass/current/Compass-x86_64.AppImage" "$@"
```

Make the wrapper executable with `chmod +x ~/bin/compass` and make sure `~/bin` comes before Homebrew in your `PATH`. Now `compass` always runs my selected AppImage.

## Two GNOME details: shortcuts and startup

For clipboard history and window switching, I installed the [Compass GNOME Shell extension](https://github.com/tuna-os/compass/blob/v0.30.2/extensions/gnome-shell/README.md).

Global shortcuts needed another fix. At first, GNOME's portal rejected Compass's requests with `An app id is required`. My service was called `compass.service`, which didn't identify the application properly. Renaming it to `app-org.tunaos.compass.service` fixed that.

There was also a login-time race: shortcuts sometimes failed until I restarted the service. Making Compass start after GNOME's portal services fixed it. Here's my user unit, saved as `~/.config/systemd/user/app-org.tunaos.compass.service`:

```ini
[Unit]
Description=Compass launcher
After=graphical-session.target xdg-desktop-portal.service xdg-desktop-portal-gnome.service
Wants=xdg-desktop-portal.service xdg-desktop-portal-gnome.service
Requires=dbus.socket
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=%h/bin/compass start --hidden
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
```

Enable it with:

```sh
systemctl --user daemon-reload
systemctl --user enable --now app-org.tunaos.compass.service
```

The other small annoyance was the generic app icon. I extracted `org.tunaos.compass.svg` from the AppImage, copied it under `~/.local/share/icons/hicolor/scalable/apps/`, and put the SVG's *absolute path* in the desktop entry's icon setting at `~/.local/share/applications/org.tunaos.compass.desktop`. GNOME picked up the real icon right away.

## The result

I now have `Super+Space` for Compass, `Super+Shift+V` for clipboard history, and snippet keywords that expand across my desktop. All the shortcuts are managed inside Compass itself. It's fast, even on my old MacBook Pro.

It took more tinkering than installing Raycast on macOS, but the end result is exactly what I wanted. And because the AppImage, wrapper, and systemd unit are mine to manage, a change in Bluefin's bundled apps won't break my setup again.
