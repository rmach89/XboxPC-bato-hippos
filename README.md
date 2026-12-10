# Xbox PC for Batocera and HippOS

**Your Microsoft Store and PC Game Pass games, in the Batocera and HippOS carousel.**

Adds an **Xbox PC** system to the Batocera and HippOS carousels (under Microsoft, next to Xbox, Xbox 360 and Xbox Cloud Gaming) for the Microsoft Store and PC Game Pass games you own. The games run on your machine through [Nexus Launcher](https://github.com/domsvoboda/nexus-launcher). Nothing streams.

> **Version 0.2.0: still being tested on real hardware.** Nexus Launcher officially supports desktop Linux, not Batocera or HippOS. Signing in is the biggest unknown (see *Known risks*). Please report what works and what doesn't.

![Xbox PC carousel background](art/xboxpc-background.jpg)

## What you get

- **An Xbox PC system** in the carousel, with its logo and background (or your own, see *Carousel background*).
- **Nexus Launcher** at the top of the Xbox PC list: sign in, browse the Store, install and update games.
- **Your installed games in the list**, with their Store details (description, developer, publisher, release date, genre, ratings) and pictures (cover, banner, logo). Each one starts straight into the game. New installs show up after you close Nexus Launcher.
- **3D game boxes** (on by default): a black case with the Xbox PC header, a green line, the game's Store cover, and the stacked logo and the game's name on the spine.
- **Controller combos**, while Nexus Launcher or a game is open:

  | Combo | Does |
  |---|---|
  | **Hotkey/Guide + Start**, or **View + Menu** (Share/Create + Options, Select + Start), held ½ s | Closes the game and Nexus Launcher, back to EmulationStation |
  | Hold **Esc** on a keyboard for 2 s | The same (a short Esc still goes to the game) |
  | Hold **LB + RB + LT + RT** for 1 s (L1 + R1 + L2 + R2), or **F8** | Adds or removes the game you're playing in the list |
- **Launch Single Game** (optional, Batocera): picking Xbox PC opens Nexus Launcher straight away while it's the only entry, and closing it goes back to the carousel.
- **F1 > Applications** (Batocera) or the desktop menu (HippOS): *Xbox PC* and *Xbox PC Uninstaller*.

Nexus Launcher handles the Microsoft side: sign-in, licenses, downloads, the Nexus Runtime (Proton-based), and updates for itself, its runtime and your games, all from its own **Settings**.

## What you need

- Batocera or HippOS on an **x86_64 PC** with a Vulkan-capable GPU. ARM64 is experimental in Nexus Launcher.
- A recent system: Nexus Launcher's runtime needs **glibc 2.38 or newer**.
- A Microsoft account that owns the games, or **PC Game Pass** (not Core or Standard).
- Space for the games. They install to `/userdata/system/Games`.

## Install

Open a terminal (F1 > Applications > xterm, or SSH as `root` / `linux`) and run:
```sh
curl -fsSL https://raw.githubusercontent.com/rmach89/XboxPC-bato-hippos/main/install.sh | bash
```
That's all. The script downloads the rest of Xbox PC from this repository, installs it, and downloads the latest Nexus Launcher AppImage from its GitHub releases, checked against the release's SHA-512 checksum. On Batocera it asks one question (Launch Single Game). Then:

1. Restart EmulationStation (Main Menu > Quit > Restart EmulationStation).
2. Open **Nexus Launcher** from the Xbox PC list and sign in.
3. The **Standard runtime** installs by itself the first time Nexus Launcher opens, through Nexus Launcher's own installer (you'll see a pop-up). Updates, and the optional CachyOS runtime, are in its **Settings**. For that first run only, Nexus Launcher's debugging port is open on this machine (127.0.0.1).

**Updating:** run the same command again. Your settings, sign-in and games are kept.

Options, set before the command:

| Option | Does |
|---|---|
| `XBOXPC_SINGLE_LAUNCH=yes` / `no` | Answers the Launch Single Game question |
| `XBOXPC_APPIMAGE=/path/to/Nexus-Launcher.AppImage` | Uses an AppImage you already have |


## Settings

In `/userdata/system/add-ons/xboxpc/config.json` (also reachable over the network share):

| Setting | Default | |
|---|---|---|
| `game_list` | `"all"` | `"all"` installed games, `"picked"` only games you add with the combo, or `"off"` |
| `game_list_3d` | `true` | 3D game boxes; `false` for flat covers. Needs Pillow; without it, games keep flat covers |
| `exit_hold_seconds` | `0.5` | How long to hold Hotkey/Guide + Start or View + Menu |
| `esc_hold_seconds` | `2` | How long to hold Esc |
| `add_hold_seconds` | `1` | How long to hold LB + RB + LT + RT |
| `exit_tip` | `true` | A pop-up with the exit combo when Nexus Launcher or a game starts |
| `match_es_environment` | `true` | Batocera: opened from F1, Nexus Launcher and its games use the screen and graphics settings saved from the last EmulationStation launch |
| `game_env` | `{}` | Settings passed to every game (Wine, Proton, vkd3d-proton, DXVK, Mesa); an empty value removes one |
| `game_mesa` | `auto` | Batocera with AMD graphics: `auto` gives the games in `mesa_games` Xbox PC's own AMD Vulkan driver (Mesa 25.0.7) when started from Batocera's list; `always` uses it for every game; `system` never |
| `mesa_games` | `["15539133ef4e1d0d"]` | Nexus game IDs that crash with Batocera's AMD driver (Retro Classics) |
| `close_after_game` | `true` | Closes Nexus Launcher when you quit a game started from Batocera's list (not while a download runs) |
| `return_to_carousel` | `true` | With Launch Single Game, go back to the carousel when Nexus Launcher closes |

Changes apply the next time you close Nexus Launcher (the list is refreshed then). A Settings screen is planned (see *Roadmap*).

## Carousel background

Xbox PC comes with its own background (above). To use a different one, copy a 1920×1080 image named `xboxpc-background.jpg` (or `.png`) to the top of the share folder (`\\BATOCERA\share`), then run the install command again. It's kept in `/userdata/system/add-ons/xboxpc/custom/` from then on. Themes with per-system backgrounds (like Carbon) show it.

## Batocera and HippOS

| | Batocera | HippOS |
|---|---|---|
| Shortcuts | F1 > Applications | Desktop applications menu |
| Carousel art | System themes and `/userdata/themes` | `/userdata/themes` only |
| After a reboot or update | A service puts the shortcuts and art back | Nothing needed: everything is in `/userdata` |
| Launch Single Game | Asked during install | Off |
| File owner | root | The HippOS user |

## With BUA

Xbox PC works alongside [BUA (Batocera Unofficial Add-ons)](https://github.com/batocera-unofficial-addons/batocera-unofficial-addons):
- It has no `bin/` or `lib/` folder, so BUA's symlink manager doesn't link any of Xbox PC's files into the system.
- It takes only `libcups.so.2` from BUA's shared libraries (`/userdata/system/add-ons/.dep`) when the system has none, never the whole folder.
- On labwc (Batocera 44+), Nexus Launcher gets its own full-screen window rule, next to BUA's.
- **Installing through BUA:** BUA's app script runs the install with `XBOXPC_BUA=1`:
  ```sh
  curl -fsSL https://raw.githubusercontent.com/rmach89/XboxPC-bato-hippos/main/install.sh | XBOXPC_BUA=1 XBOXPC_SINGLE_LAUNCH=no bash
  ```
  Then there's no *Xbox PC Uninstaller* in F1, since BUA handles removal; later updates remember it. BUA's uninstall script calls:
  ```sh
  bash /userdata/system/add-ons/xboxpc/uninstall.sh --yes          # keeps sign-in, settings and Nexus Launcher
  bash /userdata/system/add-ons/xboxpc/uninstall.sh --yes --all    # removes them too (games are never deleted)
  ```

## Known risks

- **Sign-in storage:** Nexus Launcher saves your sign-in in a Secret Service password store, which neither Batocera nor HippOS ships. Xbox PC brings its own (on HippOS's session bus, or a private one on Batocera, plus a busctl stand-in where needed) and saves to `/userdata/system/add-ons/xboxpc/keyring/secrets.json`. That file is readable only by its owner, but there's no wallet password (Batocera has no login to unlock one with), so anyone who can read your Batocera's files could copy it. Delete it to forget your sign-in. Systems with their own password store keep using it.
- **Passkeys:** if passkey sign-in hangs, Nexus Launcher's fallback needs Google Chrome. Sign in with your password or the Microsoft Authenticator app instead.
- **Printing library:** Electron needs libcups, which Batocera lacks. Xbox PC brings a do-nothing stand-in (from Xbox Cloud Gaming), used only when the system has no real one.
- **Root:** Batocera runs everything as root, so Nexus Launcher starts with `--no-sandbox`.
- **In-app updates:** Nexus Launcher only updates itself when its file isn't writable by others. A `/userdata` on exFAT or NTFS ignores permissions; run `bash /userdata/system/add-ons/xboxpc/Fetch-Nexus.sh` to update it instead.
- **Games:** support varies per game. See Nexus Launcher's [compatibility list](https://github.com/domsvoboda/nexus-launcher/wiki/Compatibility).

## Logs

All in `/userdata/system/logs`: `xboxpc-install.log`, `xboxpc.log` (the last launch: where it was started from, screen, sound, password store, controller helper) and `xboxpc.log.1` (the launch before), `xboxpc-gamelist.log`. For account, library or download problems, use Nexus Launcher's own Settings > Nexus backend > Open backend diagnostic log.

## Uninstall

F1 > Applications > **Xbox PC Uninstaller**, or:
```sh
bash /userdata/system/add-ons/xboxpc/uninstall.sh
```
Your sign-in, settings and Nexus Launcher stay in `/userdata/system/add-ons/xboxpc` so reinstalling picks up where you left off. Add `--all` to remove those too. Installed games are never deleted; remove them in Nexus Launcher first if you want the space back.

## Roadmap

- **Xbox PC Settings screen**: in F1 on Batocera, and in the Xbox PC list on HippOS.
- **Profiles and PIN**: a "Who's playing?" screen, each person with their own Microsoft sign-in (Nexus Launcher supports separate profiles).
- **Controller messages**: disconnect and low-battery notices.

## Files

```
install.sh                          the installer: downloads everything else
uninstall.sh                        removal
system/add-ons/xboxpc/              what gets installed
  Install-XboxPC.sh                 sets up the system, art, shortcuts, service
  Fetch-Nexus.sh                    downloads and checks the Nexus Launcher AppImage
  Launch-XboxPC.sh                  starts Nexus Launcher or a game
  xboxpc-helper.py                  controller combos
  Sync-GameList.py                  installed games -> Batocera's list
  gamebox3d.py                      3D game cases
  xboxpc-keyring.py, standins/busctl  password store and busctl stand-in for sign-in
  xboxpc-labwc.py                   full-screen window rule on labwc
  Return-To-Carousel.py, launchsingle/   from Xbox Cloud Gaming for Batocera
tools/batocera-nexus-setup.sh       the original test script (Ports entry only)
art/                                logos and the sample case
```

## License

[MIT](LICENSE). Bundled pieces keep their own licenses: jeepney (MIT, `system/add-ons/xboxpc/libs/python/jeepney/LICENSE`). Nexus Launcher isn't bundled; it's downloaded from its own releases and is under its own MIT license.

## Credits

- [Nexus Launcher](https://github.com/domsvoboda/nexus-launcher) by domsvoboda (MIT), built on [Xodus](https://github.com/xodus-gaming/xodus).
- [jeepney](https://gitlab.com/takluyver/jeepney) by Thomas Kluyver (MIT), bundled in `libs/python/jeepney` for the password store.
- Return to carousel and Launch Single Game from [Xbox Cloud Gaming for Batocera](https://github.com/rmach89/xcloud-batocera-hippos).
- Not affiliated with Microsoft or Xbox. Xbox is a trademark of Microsoft. A valid game license is required.
