+++
title = "Compass on Bluefin: a modern Linux launcher"
author = ["Diego Zamboni"]
summary = "How I set up Compass on Fedora Bluefin with working snippets, clipboard history and GNOME shortcuts."
date = 2026-12-21T00:35:00+01:00
publishDate = 2026-12-22T15:00:00+01:00
tags = ["linux", "mac", "bluefin", "gnome", "wayland", "howto"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/compass-icon.svg"
series = ["Linux on Mac"]
series_order = 4
+++

I've been using [Linux on my old MacBook Pro]({{< relref "linux-on-mac" >}}), and one thing I missed from macOS was Raycast. Not so much the app launcher, but the other features: clipboard history, quick commands, and especially text snippets. I found [Compass](https://tunaos.org/compass), and it turns out to be a pretty nice replacement. It even supports (some) Raycast extensions natively!

{{< figure src="compass-screenshot.png" alt="Compass launcher with a search field and actions for clipboard history, snippets, terminal programs and extensions." >}}

Bluefin briefly shipped Compass through its [experimental Homebrew tap](https://github.com/ublue-os/homebrew-experimental-tap), but [removed it](https://github.com/ublue-os/bluefin/pull/5237) after some desktop issues, so I decided to install it on my own.


## Why the AppImage instead of Flatpak? {#why-the-appimage-instead-of-flatpak}

The [Flatpak](https://tunaos.org/install?app=org.tunaos.compass) is the easiest way to install Compass, but due to the limitations of Flatpak sandboxing, it doesn't include the keyboard input helper needed for automatic snippet expansion. You can still pick a snippet from the launcher, but typing a keyword and having it expand anywhere requires a native helper that can read and generate keyboard events.

That's the part I really wanted, so I decided to use the [official AppImage distribution](https://github.com/tuna-os/compass/releases).


## Installing the Compass AppImage {#installing-the-compass-appimage}

To make future upgrades easier, I put each version in its own directory and use a `current` symlink to choose which one runs:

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


## The trick to getting snippets to expand {#the-trick-to-getting-snippets-to-expand}

For automatic snippet expansion to work, Compass needs to run an input server that monitors and injects keystrokes. For this, the input server needs the `CAP_DAC_OVERRIDE` capability. The AppImage can't carry Linux file capabilities inside it, but the [Compass documentation](https://github.com/tuna-os/compass/blob/v0.30.2/packaging/README.md#the-input-server) says to extract the input helper, grant it `CAP_DAC_OVERRIDE`, and point Compass to that copy:

```sh
./Compass-x86_64.AppImage --appimage-extract usr/libexec/compass/compass-input-server
cp squashfs-root/usr/libexec/compass/compass-input-server ./compass-input-server
sudo setcap cap_dac_override+ep ./compass-input-server
getcap ./compass-input-server
```

{{< warning >}}
This is a powerful privilege: `CAP_DAC_OVERRIDE` can bypass ordinary file permissions. Make sure the helper file can only modified by you. Remember to repeat it when you install a newer version.
{{< /warning >}}

I made a small wrapper at `~/bin/compass` so the helper is always configured, even when I start Compass by hand:

```sh
#!/bin/sh
export COMPASS_INPUT_SERVER_BIN="$HOME/.local/opt/compass/current/compass-input-server"
exec "$HOME/.local/opt/compass/current/Compass-x86_64.AppImage" "$@"
```

Make the wrapper executable with `chmod +x ~/bin/compass` and make sure `~/bin` comes before Homebrew in your `PATH`. Now `compass` always runs my selected AppImage.


## GNOME integration: startup and hotkeys {#gnome-integration-startup-and-hotkeys}

For enabling clipboard history and window switching, I installed the [Compass GNOME Shell extension](https://github.com/tuna-os/compass/blob/v0.30.2/extensions/gnome-shell/README.md) following its own instructions.

For starting Compass automatically on login, I created a custom systemd service. Here's my systemd service definition, saved as `~/.config/systemd/user/app-org.tunaos.compass.service`:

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

A couple of things to keep in mind:

-   For Compass global keybindings to work, the service has to have the correct name. I had initially named it `compass.service`. Renaming it to `app-org.tunaos.compass.service` fixed that.
-   Shortcuts sometimes failed until I restarted the service. Making Compass start after GNOME's portal services fixed it (see the `After` and `Wants` lines).

{{< tip >}}
If you're running Compass on an older Intel GPU, try adding <kbd>Environment=WGPU_BACKEND=gl</kbd> under <kbd>[Service]</kbd> in your systemd unit. On my Haswell-based MacBook Pro, Compass was taking a couple of seconds to appear after being idle, even though it was already running. Switching from Vulkan to OpenGL made it open almost instantly and also got rid of the "Haswell Vulkan support is incomplete" warnings. Don't forget to run <kbd>systemctl --user daemon-reload</kbd> and restart the Compass service after making the change.
{{< /tip >}}

The other small annoyance was the app icon, which was showing up as a generic icon. First, I extracted `org.tunaos.compass.svg` from the AppImage and copied it under `~/.local/share/icons/hicolor/scalable/apps/`:

```sh
cd ~/.local/opt/compass/0.30.2
./Compass-x86_64.AppImage --appimage-extract usr/share/icons/hicolor/scalable/apps/org.tunaos.compass.svg
mkdir -p ~/.local/share/icons/hicolor/scalable/apps
cp squashfs-root/usr/share/icons/hicolor/scalable/apps/org.tunaos.compass.svg ~/.local/share/icons/hicolor/scalable/apps/
```

Then, created `~/.local/share/applications/org.tunaos.compass.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Compass
Comment=Application launcher
Exec=compass start
Icon=org.tunaos.compass
Terminal=false
Categories=Utility;
```

{{< tip >}}
The icon was not being picked up at first. The trick was to rebuild the icon cache:

```sh
gtk4-update-icon-cache -f -t ~/.local/share/icons/hicolor
touch ~/.local/share/icons/hicolor
```
{{< /tip >}}


## The result {#the-result}

I now have `Super+Space` for Compass, `Super+Shift+V` for clipboard history, and snippet keywords that expand across my desktop. All the shortcuts are managed inside Compass itself. It's fast, even on my old MacBook Pro.

It took more tinkering than installing Raycast on macOS, but the end result is exactly what I wanted.
