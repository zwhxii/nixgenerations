{ j4-dmenu-desktop, kitty, lib, wmenu, writeShellScriptBin }:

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
  menuCommand = lib.escapeShellArgs [
    (lib.getExe wmenu)
    "-i"
    "-f" "JetBrainsMono Nerd Font 14px"
    "-N" (color "panel_bg")
    "-n" (color "panel_fg")
    "-S" (color "color7")
    "-s" (color "background")
  ];
in
writeShellScriptBin "wmenu-run" ''
  exec ${lib.getExe j4-dmenu-desktop} \
    --no-generic --use-xdg-de --term-mode=kitty \
    --term ${lib.getExe kitty} --dmenu ${lib.escapeShellArg menuCommand} "$@"
''
