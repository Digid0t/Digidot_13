#!/usr/bin/env bash
# Spiegelt den Linux-Desktop auf den Acer C110.
# Beenden: Strg+C.
#
# Anpassbar:
#   AUFLOESUNG=854x480   # native; 1280x720 wird beamer-seitig skaliert
#   FPS=15               # 15 reicht fuer Folien
#   QUELLE=:0.0          # X11-Display; bei mehreren Monitoren ggf. :0.0+1920,0
#                          fuer Offset-Kombi

set -eu

AUFLOESUNG="${AUFLOESUNG:-854x480}"
FPS="${FPS:-15}"
QUELLE="${QUELLE:-:0.0}"

if ! command -v am7xxx-play >/dev/null; then
    echo "FEHLER: am7xxx-play nicht im PATH. Siehe test_pattern.sh fuer Install-Hinweise."
    exit 1
fi

# Wayland-Erkennung -- x11grab funktioniert dort nicht
if [[ -n "${WAYLAND_DISPLAY:-}" && -z "${DISPLAY:-}" ]]; then
    cat <<EOF
WARNUNG: Wayland-Session erkannt -- x11grab wird nicht funktionieren.
         Optionen:
           a) Auf X11/Xorg umloggen (zur Anmeldemaske -> Zahnrad -> "Auf Xorg")
           b) FFmpeg >= 7 mit pipewiregrab nutzen:
              am7xxx-play -f lavfi -i "movie=filename=/dev/stdin:f=pipewiregrab"
              (komplexer, dist-abhaengig -- siehe SETUP.txt)
EOF
    exit 1
fi

echo "Spiegele \$DISPLAY=$QUELLE @ $AUFLOESUNG @ ${FPS}fps an Beamer (Strg+C zum Beenden) ..."
am7xxx-play -f x11grab -F image2 -o "framerate=$FPS,video_size=$AUFLOESUNG" -i "$QUELLE"
