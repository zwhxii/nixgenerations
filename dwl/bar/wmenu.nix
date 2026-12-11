{ lib, wmenu, writeShellScriptBin }:

let
  palette = lib.splitString "\n" (
    builtins.readFile ./style.css + "\n" + builtins.readFile ./colors.css
  );
  color = name:
    let
      pattern = "@define-color[[:space:]]+${name}[[:space:]]+#([[:xdigit:]]{6}([[:xdigit:]]{2})?)[[:space:]]*;[[:space:]]*";
      matches = builtins.filter (match: match != null) (map (builtins.match pattern) palette);
    in
    if matches == [ ] then throw "wmenu: missing color ${name} in dwlbar CSS"
    else builtins.head (builtins.head matches);
in
writeShellScriptBin "wmenu-run" ''
  exec ${wmenu}/bin/wmenu-run \
    -f 'JetBrainsMono Nerd Font 14px' \
    -N ${color "panel_bg"} -n ${color "panel_fg"} \
    -S ${color "color7"} -s ${color "background"} \
    "$@"
''
