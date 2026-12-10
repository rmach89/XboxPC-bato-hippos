# Changelog

## 0.5.2

- **Mouse pointer from EmulationStation:** Batocera hides the pointer while EmulationStation runs, and Nexus Launcher and games started from it had none. Xbox PC now shows it while it's open (`batocera-mouse show`) and hides it again when it closes; `SDL_NOMOUSE` is no longer passed on.
- Xbox PC's AMD driver didn't help Retro Classics, so no game uses it unless you list it in `mesa_games` (settings version 7 empties the old default).

## 0.5.1

- **Launch Single Game is gone**: no question at install, and picking Xbox PC always shows its list. Updating takes `xboxpc` out of `/userdata/system/launchsingle.systems`; the shared Launch Single Game scripts stay for Xbox Cloud Gaming. The `return_to_carousel` settings are removed (settings version 6).

## 0.5.0

- **Retro Classics crashing on its first frame on Batocera 44 with AMD graphics** (`vkEndCommandBuffer Exception 0xc0000005`, RX 9060 XT): it runs on HippOS's Mesa 25.0.7 but crashes with Batocera 44's Mesa 26.2.5, while other games (DOOM) run fine on Batocera's. Games listed in the new `mesa_games` setting (Retro Classics to start with) now use Xbox PC's own AMD Vulkan driver when started from Batocera's list: RADV from Mesa 25.0.7 (Ubuntu 25.04's build, unchanged, with its libraries in one folder), downloaded once (about 32 MB, SHA-256 checked) to `mesa/` and checked to load before each launch. `"game_mesa": "always"` uses it for every game, `"system"` never. 32-bit games keep Batocera's 32-bit driver.
- The crash tests are taken back out (settings version 5): the descriptor heap/buffer switches and Proton's Wayland driver are removed from `game_env`; your own entries stay.

## 0.4.5

- The GPU choice from 0.4.4 never happened: it stopped counting graphics chips at the one with the screen, so it saw only one. Fixed.

## 0.4.4

- **Games crashing on their first frame on PCs with two graphics chips** (a graphics card plus the processor's own, e.g. Radeon RX 9060 XT + Ryzen 7000): games now use only the chip the screen is plugged into (`MESA_VK_DEVICE_SELECT`, `DRI_PRIME`), shown in xboxpc.log. `game_env` in config.json can still override it.

## 0.4.3

- **Games crashing on their first frame** (`vkEndCommandBuffer Exception 0xc0000005`) on AMD graphics: this happened from EmulationStation too, so it isn't the launch. vkd3d-proton's new descriptor heap path (`VK_EXT_descriptor_heap`) is now off for games, so they use the long-tested one (settings version 4 adds it to your config.json once).
- New `game_env` in config.json: settings passed to every game, to try fixes without a new release.
- Nexus Launcher keeps its shared memory in /tmp instead of Batocera's small /dev/shm (`--disable-dev-shm-usage`); it ended with a Bus error after games closed.
- xboxpc.log shows the graphics card, free shared memory and Nexus Launcher's real exit code (it always said 0).

## 0.4.2

- **Games crashing when Nexus Launcher is opened from F1** (`vkEndCommandBuffer Exception 0xc0000005`), while the same game ran from EmulationStation. Each launch from EmulationStation now saves its environment, and a launch from F1 takes the screen and graphics settings from it (display, Vulkan/Mesa/NVIDIA, Wine/Proton, library paths), so games start the same way from both. xboxpc.log lists every setting it changed. Open Xbox PC from EmulationStation once after updating so there is something to match. Off with `"match_es_environment": false` in config.json.

## 0.4.1

- **Installed through BUA** (`XBOXPC_BUA=1`): no Xbox PC Uninstaller in F1, since BUA handles removal; remembered for later updates.
- **Hotkey/Guide + Start exits at once** (held ½ s), like Batocera's emulators; View + Menu too. Holding Esc stays at 2 s. Existing settings are switched over once (settings version 3).
- **Sound from EmulationStation:** when started from EmulationStation, the session's runtime folder can be missing, so Wine found no sound device. Xbox PC now points games at the PulseAudio/PipeWire socket.
- xboxpc.log now says whether it was started from F1 or EmulationStation, the display, sound and runtime folder it got, and the launch before is kept as xboxpc.log.1.

## 0.4.0

Works alongside BUA (Batocera Unofficial Add-ons):
- BUA links every add-on's `bin/` and `lib/` files into /usr/bin and /usr/lib. Xbox PC's folders are renamed (`standins/`, `libs/`) so its busctl stand-in never becomes the system's; updating removes the old folders and any links BUA made to them.
- Only libcups is taken from BUA's shared libraries, never the whole `.dep` folder, whose Wayland and GTK libraries would override the system's for Nexus Launcher and every game. With BUA, the system usually has libcups already (BUA links it into /usr/lib).
- On Batocera's Wayland desktop (labwc, Batocera 44+), Nexus Launcher gets a full-screen window rule like BUA's apps get, instead of opening as a small floating window. BUA's rules are left alone; uninstalling removes Xbox PC's.

## 0.3.10

- The uninstaller's icon has the red trash-can badge, like Xbox Cloud Gaming's.

## 0.3.9

- 3D boxes: the spine has a header as tall as the front's, with the stacked logo in it, so the green line runs straight across the spine and front and meets at the corner.
- 3D boxes show the whole cover: the front has the same 2:3 shape as Microsoft's tall covers, so nothing is cut off. Existing boxes are redrawn once.

## 0.3.8

- Fixes losing the mouse (unclickable dialogs) on HippOS and Batocera: Nexus Launcher is a Wayland window again, not an Xwayland one, and Esc is no longer grabbed at all. Holding Esc is now noticed from the keyboard's state; only F8 is taken over.
- The Standard game runtime installs by itself the first time Nexus Launcher opens, through Nexus Launcher's own installer (the same as its Settings button), so it's checked, recorded and updated as usual. For that first run only, Nexus Launcher's debugging port is open on this machine (127.0.0.1). If it can't, it tries again a day later, and Settings still works.

## 0.3.7

- Fixes "The keyring is running, but has no default wallet" on HippOS: a system password store now only counts when it has a default wallet. One that's installed but never set up is skipped, and Xbox PC's own store runs on a private bus instead (the empty one holds the name on the desktop's bus).

## 0.3.6

- HippOS has no password store either: Xbox PC's own now runs on the desktop's existing session bus there, so Nexus Launcher stays on the desktop's bus. A private bus is only started when there's none (Batocera). The desktop's bus is never stopped; only the store is.

## 0.3.5

HippOS, matched to how Xbox Cloud Gaming handles it:
- Nothing is changed in HippOS's system area, not even to remove old links: its built-in themes show the system's name or their own art; themes in /userdata/themes get the logo and background, and ones added later get them when EmulationStation starts (now with the bundled background too).
- Installed with sudo, the folders made along the way (add-ons, logs, EmulationStation scripts, the desktop's applications folder) also go to the HippOS user, not only Xbox PC's own files.
- Game details follow HippOS's language (hippos.conf), then the system locale.
- A Nexus Launcher sign-in from before is carried over from HippOS's home (/userdata) as well as Batocera's.

## 0.3.4

- Keyboard keys now work when Batocera runs in a container or through a remote/browser screen, where nothing reaches /dev/input: F8 and a new **hold Esc for 2 seconds** (closes the game and Nexus Launcher) are read through the X11 display, like Xbox Cloud Gaming's keys. A short Esc still reaches the game.
- On a Wayland screen with Xwayland, Nexus Launcher runs on Xwayland so those keys work while its window has focus.

## 0.3.3

- Fixes games failing to start on a Wayland screen ("No displays available", Vulkan finding no devices): Wine/Proton draws through X11, so Xbox PC now passes on the Xwayland display, or turns on Proton's Wayland driver (PROTON_ENABLE_WAYLAND=1) when there's no Xwayland.

## 0.3.2

- 3D boxes keep the top of the cover, where titles and logos usually are; a cover taller than the box front is trimmed at the bottom instead of evenly. Existing boxes are redrawn once.

## 0.3.1

- Nothing is copied into Batocera's system area any more: the F1 shortcuts and the carousel logo and background in system themes are symlinks to the files in /userdata, put back at every boot by the xboxpc service (no batocera-save-overlay). Themes in /userdata still get copies.
- The xboxpc service now links the bundled background too (it only linked your own before).

## 0.3.0

- Game details from the Microsoft Store catalog (the one Xbox Cloud Gaming uses): description, developer, publisher, release date, genre, user rating and age rating, with kid-friendly games marked. In Batocera's language; cached for a week.
- Store pictures: the box art, the tall cover for the 3D boxes, the banner as fanart and the game's logo as marquee. Pictures update when the Store's change.
- The "hold View + Menu" tip is now a pop-up when Nexus Launcher or a game starts, not part of every description (`"exit_tip": false` hides it).

## 0.2.6

- 3D game boxes are on by default, since there's no settings screen to turn them on. Existing installs are switched on once when updating; set `"game_list_3d": false` in config.json for flat covers.

## 0.2.5

- A game started from Batocera's list now closes Nexus Launcher too when you quit it, so you're straight back in EmulationStation. Waits while a download is running. Turn it off with `"close_after_game": false` in config.json.
- Closing leftovers only targets Nexus Launcher's own programs, not anything that merely mentions its folders.

## 0.2.4

- A game whose files were deleted leaves Batocera's list, even while Nexus Launcher still lists it as installed.

## 0.2.3

- F8 and LB + RB + LT + RT now work for a game started from inside Nexus Launcher, not only one started from Batocera's list (the running game is found from its install folder).

## 0.2.2

- Guide + Menu (Batocera's hotkey + Start) now also closes Nexus Launcher and the game, next to View + Menu.
- After Nexus Launcher exits, anything it left running (its account service, a game's Wine) is closed, so EmulationStation isn't left waiting.
- xboxpc.log names the controllers the helper sees and the first press of View, Menu and Guide, to track down exit problems.

## 0.2.1

- Comes with its own carousel background: a neon motherboard with the author's own controller photo. A background in the share folder (`xboxpc-background.jpg`) still replaces it.

## 0.2.0

- Sign-in works on Batocera: Nexus Launcher needs a Secret Service password store, a D-Bus session bus and busctl, and Batocera has none of them. Xbox PC now starts a private session bus and its own small password store while Nexus Launcher runs, plus a busctl stand-in when the system has no busctl. A system that already has a password store keeps using its own.
- Your sign-in is saved in `keyring/secrets.json` (readable only by its owner; no wallet password, since Batocera has no login). Uninstalling keeps it; `--all` removes it.
- Bundles jeepney (MIT), a pure-Python D-Bus library, for the password store.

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
