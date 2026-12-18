# Prometheus Launcher

The official launcher for [Prometheus](https://www.prmths.lol). Download it at https://www.prmths.lol/download.

## What it does

- **Install:** run it once. It installs itself for your Windows user (no administrator rights) and registers the `prometheus-player://` link that the website's **Play** button opens.
- **Play:** when you press Play, it downloads the right player for the game's year (2021 for now), checks the download's SHA-256 fingerprint against the website's manifest, and starts the game. The game keeps its downloaded files in its own folder, `%LOCALAPPDATA%\Prometheus\Cache`, not in the temp folder it would share with Roblox.
- **Updates itself:** after a game starts, it compares itself with the website's copy and swaps in the new version for the next start.
- **Studio:** the download page's Studio button installs that year's Studio the same way, adds a Start menu entry, and keeps it up to date.
- **Copy and paste from Roblox Studio:** while Prometheus Studio is open, a model you copy in a current Roblox Studio is converted so it pastes in the 2021 Studio. The copied model (only that, and never copies made in Prometheus Studio itself) is sent to the website, which converts it and sends it back; nothing is stored.
- **Discord:** while a game is open, it shows "Playing Prometheus" in Discord with the game's name and picture. Nothing is sent if Discord isn't running.
- **Start menu:** it adds a **Prometheus** Start menu entry that opens the website, so searching "Prometheus" finds it.
- **Uninstall:** search "Prometheus" in Start and right-click > **Uninstall**, or use **Settings > Apps > Installed apps**. Uninstalling (or `PrometheusLauncher.exe --uninstall`) closes any open Prometheus game and removes everything the launcher added: `%LOCALAPPDATA%\Prometheus`, `AppData\LocalLow\Prometheus`, the Start menu entries and the `prometheus-player://` link.

The website address is built in, so a Play link can't point the launcher at another server.

## See exactly what you're installing

The [`transparency`](transparency/) folder lists every file of the 2021 player and Studio with its SHA-256 fingerprint, shows every byte that differs from Roblox's original programs, and has a small script to check your own install.

## Building

Needs the .NET SDK. The launcher targets .NET Framework 4.8, which ships with Windows 10 and 11.

```
dotnet build -c Release
```

The result is `bin/Release/net48/PrometheusLauncher.exe`.

`package-client.ps1` is the script that packages a player folder into the zip, manifest and per-file fingerprint list that the launcher downloads.

`player-list-icons/make-icons.py` (Python with Pillow and fontTools) makes the player's six changed People-list files, the staff icons and the verified badge, from RFD's originals before packaging; [`transparency`](transparency/README.md) lists them.
