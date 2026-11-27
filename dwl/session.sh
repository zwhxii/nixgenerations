# dwl sends status to stdin of its startup command. Drain it for the session.
exec 3<&0
cat <&3 >/dev/null &
exec 3<&-
children=("$!")

cleanup() {
    kill "${children[@]}" 2>/dev/null || true
    systemctl --user stop wlsunset.service
}
trap cleanup EXIT
trap 'exit 0' TERM INT HUP

@dbusUpdate@ --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XCURSOR_THEME XCURSOR_SIZE
systemctl --user start xdg-desktop-portal.service --ignore-dependencies
systemctl --user restart wlsunset.service

if [[ -r "$HOME/Pictures/mal01.png" ]]; then
    swaybg -i "$HOME/Pictures/mal01.png" -m fill &
    children+=("$!")
fi

waybar --config "@waybarDir@/config.jsonc" --style "@waybarDir@/style.css" &
children+=("$!")

easyeffects &
children+=("$!")
openrgb &
children+=("$!")

wait "${children[0]}"
