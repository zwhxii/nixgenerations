{ dwlPackage, pkgs, ... }:

{
  services.displayManager.sessionPackages = [ dwlPackage ];
  services.graphical-desktop.enable = true;
  security.polkit.enable = true;
  programs.xwayland.enable = true;

  environment.sessionVariables.NIXOS_OZONE_WL = "1";

  environment.systemPackages = with pkgs; [
    dwlPackage
    dwlPackage.panel
    (callPackage ./dwl/bar/wmenu.nix { })
    kitty
    grim
    slurp
    swaybg
    yazi
    wl-clipboard
    playerctl
    brightnessctl
    wayfreeze
  ];

  xdg.portal = {
    enable = true;
    wlr.enable = true;
    extraPortals = [ pkgs.xdg-desktop-portal-gtk ];
    config.dwl = {
      default = [ "gtk" ];
      "org.freedesktop.impl.portal.ScreenCast" = [ "wlr" ];
      "org.freedesktop.impl.portal.Screenshot" = [ "wlr" ];
    };
  };

  fonts.packages = [ pkgs.nerd-fonts.jetbrains-mono ];
}
