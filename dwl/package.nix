{
  dwl,
  makeWrapper,
  python3,
  dbus,
  writeShellScript,
  writeText,
  callPackage,
}:

let
  panel = callPackage ./bar/package.nix { };
  session = writeShellScript "dwl-session" (
    builtins.replaceStrings
      [ "@dwlbar@" "@dbusUpdate@" ]
      [ "${panel}/bin/dwlbar" "${dbus}/bin/dbus-update-activation-environment" ]
      (builtins.readFile ./session.sh)
  );
  snip = writeShellScript "dwl-snip" (builtins.readFile ./snip.sh);
  screenshot = writeShellScript "dwl-screenshot" ''
    exec wayfreeze --after-freeze-cmd '${snip}; status=$?; pkill -x wayfreeze; exit "$status"'
  '';
  desktop = writeText "dwl.desktop" ''
    [Desktop Entry]
    Name=dwl
    Comment=Dynamic window manager for Wayland
    Exec=dwl
    Type=Application
    DesktopNames=dwl
  '';
in
assert dwl.version == "0.9";
dwl.overrideAttrs (old: {
  nativeBuildInputs = old.nativeBuildInputs ++ [ makeWrapper python3 ];

  postPatch = (old.postPatch or "") + ''
    cp ${./layouts.h} layouts.h
    cp ${./desktop.h} desktop.h
    cp ${./ipc.h} ipc.h
    substitute ${./bindings.h} bindings.h \
      --replace-fail '@screenshot@' '${screenshot}'
    python3 ${./customize.py}
    wayland-scanner server-header ${./ipc.xml} dwl-ipc-server.h
    wayland-scanner private-code ${./ipc.xml} dwl-ipc-code.h
    printf '\n#include "dwl-ipc-code.h"\n' >> dwl.c
  '';

  postInstall = (old.postInstall or "") + ''
    install -Dm644 ${desktop} "$out/share/wayland-sessions/dwl.desktop"
    wrapProgram "$out/bin/dwl" \
      --set XDG_CURRENT_DESKTOP dwl \
      --set XDG_SESSION_TYPE wayland \
      --set XCURSOR_THEME aosp-cursors \
      --set XCURSOR_SIZE 24 \
      --add-flags '-s "exec ${session}"'
  '';

  passthru = (old.passthru or { }) // {
    providedSessions = [ "dwl" ];
    inherit panel;
  };
})
