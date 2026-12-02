# Xbox PC for Batocera and HippOS

Adds an **Xbox PC** system to the Batocera and HippOS carousels for the Microsoft Store and PC Game Pass games you own, played locally through [Nexus Launcher](https://github.com/domsvoboda/nexus-launcher).

> **Status: planning and testing.** The add-on isn't built yet. Right now this repo holds the design, the art, and a test script that checks whether Nexus Launcher runs and signs in on your machine.

![Xbox PC background](art/xboxpc-background.jpg)

## Testing Nexus Launcher first

Nexus Launcher officially supports desktop Linux (SteamOS, Fedora, Arch, Ubuntu 24.04+), not Batocera or HippOS. Before anything else is built, it has to run and sign in there.

1. Copy `tools/batocera-nexus-setup.sh` to the share folder (`\\BATOCERA\share\`).
2. SSH in (`root` / `linux` by default) and run:
   ```sh
   bash /userdata/batocera-nexus-setup.sh
   ```
3. In EmulationStation: Game Settings > Update Gamelists, then start **Nexus Launcher** from Ports.
4. Sign in, then install the **Nexus Runtime** from Nexus Launcher's Settings.

The script checks glibc (2.38+ needed) and Vulkan, downloads the latest x86_64 AppImage from Nexus Launcher's releases, and adds a Ports entry that starts it with `--no-sandbox` (Batocera runs as root). Output goes to `/userdata/system/logs/nexus-launcher.log`.

**Known risk:** Nexus Launcher stores your Microsoft sign-in in a system wallet (Secret Service / KWallet), which Batocera doesn't ship. Sign-in is the step most likely to fail.

## Planned features

**Carousel and game list**
- An **Xbox PC** system in the Microsoft group (`xboxpc`), with its own logo and background.
- The game list starts with **Nexus Launcher**, followed by your **installed** games (all of them, or only the ones you pick). Each game launches directly through Nexus Launcher's `--launch-game` option.
- **3D game boxes** (Settings, off by default): a black case with the Xbox PC header, a green line, and the stacked logo plus the game's name on the spine. The cover is the game's tall Store cover, falling back to the square art. Needs Pillow; without it, games keep their flat covers.
- **Launch Single Game** (optional) and a return to the carousel on exit.

**Batocera vs HippOS**
| | Batocera | HippOS |
|---|---|---|
| Xbox PC Settings | F1 > Applications | Under Nexus Launcher in the game list |
| Game list | Nexus Launcher, then games | Nexus Launcher, Settings, then games |

**Controller helper** (runs while Nexus Launcher or a game is open)
- Hold **View + Menu** to exit back to EmulationStation.
- Hold **LB + RB + LT + RT** (or **F8**) to add or remove the current game in the list.
- Controller disconnect and low-battery messages.

**Profiles and PIN**
- A "Who's playing?" screen, with each person having their own Microsoft sign-in through Nexus Launcher's profiles, and an optional PIN. Still to check: whether profiles share installed games.

**Handled by Nexus Launcher itself**
Updates for the launcher, backend, runtimes and games; Store region and language; download speed limit; offline play; diagnostic logs; an in-game FPS counter.

**Not carried over from Xbox Cloud Gaming**
Stream and picture settings, the intro video, vibration strength, and the sign-in keyboard (Nexus has its own).

## Art

| File | Use |
|---|---|
| `art/xboxpc-logo.png` | Carousel logo, 3D box header |
| `art/xboxpc-logo-stacked.png` | 3D box spine |
| `art/xboxpc-background.jpg` | Carousel background (1920×1080) |
| `art/3dbox-example.png` | Sample 3D case, with a made-up stand-in cover |

## What you'll need

- Batocera or HippOS on an x86_64 PC with a Vulkan-capable GPU.
- A Microsoft account that owns the games, or PC Game Pass (not Core or Standard).
- Space for the games themselves.

## Credits

- [Nexus Launcher](https://github.com/domsvoboda/nexus-launcher) by domsvoboda (MIT), built on [Xodus](https://github.com/xodus-gaming/xodus).
- Not affiliated with Microsoft or Xbox. Xbox is a trademark of Microsoft. A valid game license is required.
