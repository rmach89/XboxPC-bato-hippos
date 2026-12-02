# Changelog

## 0.1.1

- Fixes Nexus Launcher not starting on Batocera ("libcups.so.2: cannot open shared object file"). Batocera has no printing library, which Electron needs. Xbox PC now uses a do-nothing stand-in (the same one Xbox Cloud Gaming uses) when the system doesn't have the real one, or BUA's libraries if BUA is installed.
- Starts Nexus Launcher on the right screen: X11, or Wayland on devices that use it.

## 0.1.0

First build, untested on real hardware.

- Xbox PC system (`xboxpc`, under Microsoft) with Nexus Launcher at the top of its list.
- Downloads the latest Nexus Launcher AppImage from its GitHub releases, checked against its SHA-512 checksum.
- Installed games in Batocera's list (all, picked, or off), each starting straight into the game.
- Optional 3D game boxes.
- Controller helper: hold View + Menu to close everything; hold LB + RB + LT + RT (or F8) to add or remove the current game.
- Optional Launch Single Game with return to the carousel (Batocera).
- F1 shortcuts and carousel logo, kept after reboots by a Batocera service; HippOS keeps everything in /userdata.
- Uses your own carousel background from `custom/xboxpc-background.jpg`.
