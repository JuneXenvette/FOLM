#!/bin/sh
# Starts FOLM inside its Flatpak.
#   flatpak run io.github.JuneXenvette.FOLM               the app
#   flatpak run io.github.JuneXenvette.FOLM --cli ARGS    the command-line tool (folm.py), e.g. --cli doctor
APP=/app/share/folm
if [ "$1" = "--cli" ]; then
  shift
  exec python3 -s -B "$APP/folm.py" "$@"
fi
exec python3 -s -B "$APP/folm_gui.py" "$@"
