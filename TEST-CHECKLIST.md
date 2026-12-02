# Xbox PC 0.1.0: test checklist

Tick each one and note anything odd. Logs are in `/userdata/system/logs`.

## Install
- [ ] `bash install.sh` finishes and says "Done"
- [ ] `xboxpc-install.log` shows "Installed ... (SHA-512 checked)" for Nexus Launcher
- [ ] After restarting EmulationStation, Xbox PC is in the carousel under Microsoft, with its logo
- [ ] F1 > Applications has Xbox PC and Xbox PC Uninstaller (Batocera)
- [ ] With your background in `custom/xboxpc-background.jpg` and the installer run again: it shows in the carousel

## Nexus Launcher
- [ ] Nexus Launcher opens from the Xbox PC list
- [ ] Sign-in works, and you stay signed in after closing and reopening (**the big one**)
- [ ] Settings > Nexus Runtime installs
- [ ] The controller moves around Nexus Launcher's screens
- [ ] Settings shows launcher updates (and can install one)

## Games
- [ ] Install a game, close Nexus Launcher: it appears in the Xbox PC list with its cover
- [ ] Starting it from the list opens straight into the game
- [ ] Holding View + Menu for 2 s closes the game and Nexus Launcher; EmulationStation comes back
- [ ] Holding LB + RB + LT + RT in a game hides it from the list (shows after closing); again brings it back
- [ ] `"game_list_3d": true` in config.json, then open and close Nexus Launcher: 3D boxes appear

## Launch Single Game (Batocera, if chosen)
- [ ] With no games listed: picking Xbox PC opens Nexus Launcher; closing it returns to the carousel

## Reboot and uninstall
- [ ] After a reboot: F1 shortcuts and carousel logo are still there
- [ ] Xbox PC Uninstaller removes the system, shortcuts and logo; your games stay in `/userdata/system/Games`

## HippOS
- [ ] Install, launch and sign in as above
- [ ] Shortcuts are in the desktop applications menu
