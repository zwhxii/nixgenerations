{
  stdenv,
  pkg-config,
  wayland,
  wayland-scanner,
  gtk3,
  gtk-layer-shell,
  libdbusmenu-gtk3,
  gobject-introspection,
  wrapGAppsHook3,
  python3,
}:

stdenv.mkDerivation {
  pname = "dwlbar";
  version = "1";
  src = ./.;

  nativeBuildInputs = [
    pkg-config
    wayland-scanner
    gobject-introspection
    wrapGAppsHook3
  ];

  buildInputs = [
    wayland
    gtk3
    gtk-layer-shell
    libdbusmenu-gtk3
  ];

  buildPhase = ''
    runHook preBuild
    wayland-scanner client-header ${../ipc.xml} dwl-ipc-client.h
    wayland-scanner private-code ${../ipc.xml} dwl-ipc-code.c
    $CC -Wall -Wextra -Wno-unused-parameter -fPIC -shared \
      $(pkg-config --cflags gdk-wayland-3.0 wayland-client) \
      ipc.c dwl-ipc-code.c -o ipc.so \
      $(pkg-config --libs gdk-wayland-3.0 wayland-client)
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p "$out/bin" "$out/share/dwlbar"
    install -m644 panel.py tray.py colors.css style.css ipc.so "$out/share/dwlbar/"
    makeWrapper ${python3.withPackages (p: [ p.pygobject3 ])}/bin/python3 "$out/bin/dwlbar" \
      --set GDK_BACKEND wayland \
      --add-flags "$out/share/dwlbar/panel.py"
    runHook postInstall
  '';

  meta.mainProgram = "dwlbar";
}
