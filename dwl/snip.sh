set -euo pipefail
region=$(slurp) || exit 0
grim -l 0 -g "$region" - | wl-copy
