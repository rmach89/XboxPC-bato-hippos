#!/bin/bash
# Uninstaller for Xbox PC. The real one is kept with the installed files:
#     bash /userdata/system/add-ons/xboxpc/uninstall.sh
# --all also removes Nexus Launcher, its sign-in and Xbox PC's settings.
if [ ! -f /userdata/system/add-ons/xboxpc/uninstall.sh ]; then
    echo "Xbox PC doesn't seem to be installed (/userdata/system/add-ons/xboxpc/uninstall.sh not found)."
    exit 1
fi
exec bash /userdata/system/add-ons/xboxpc/uninstall.sh "$@"
