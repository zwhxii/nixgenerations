# Edit this configuration file to define what should be installed on
# your system. Help is available in the configuration.nix(5) man page, on
# https://search.nixos.org/options and in the NixOS manual (`nixos-help`).

{ config, lib, pkgs, ... }:

{


  hardware.graphics = {
    enable = true;
    enable32Bit = true;
    extraPackages = with pkgs; [
      libva-vdpau-driver
      libvdpau-va-gl
      rocmPackages.clr.icd
    ];
  };

  fileSystems."/mnt/onetera" = {
    device = "/dev/disk/by-uuid/d13d31f6-02d1-4d07-967f-303bc9f1aa31";
    fsType = "ext4";
    options = [ "defaults" ];
  };

  imports =
    [ 
      ./hardware-configuration.nix
      ./dwl.nix
    ];

  nix.settings.experimental-features = [ "nix-command" "flakes" ];

  # Easy Anti-Cheat launches a native Linux installer on the host outside Proton.
  programs.nix-ld.enable = true;
  systemd.tmpfiles.rules = [
    "d /usr/local/bin 0755 root root -"
    "d /usr/lib/systemd/system 0755 root root -"
  ];

  nixpkgs.overlays = [
    (final: prev: {
      openldap = prev.openldap.overrideAttrs (_: { doCheck = false; });
    })
  ];

  boot.loader.systemd-boot.enable = false;
  boot.loader.efi.canTouchEfiVariables = true;
  boot.lanzaboote = {
    enable = true;
    pkiBundle = "/var/lib/sbctl";
    autoGenerateKeys.enable = true;
    autoEnrollKeys = {
      enable = true;
      includeMicrosoftKeys = true;
      includeFirmwareBuiltinKeys = true;
    };
  };
  boot.initrd.kernelModules = [ "dm_mod" "cryptd" "aesni_intel" "amdgpu" ];
  services.xserver.videoDrivers = [ "amdgpu" ];

  #boot.kernelPackages = pkgs.linuxPackages_latest; # KERNEL LAST VERSION

  boot.kernelPackages = pkgs.linuxPackages_7_3;

  networking.hostName = "NixOSMachine";
 
  networking.networkmanager.enable = true;

  time.timeZone = "Asia/Almaty";

  # networking.proxy.default = "http://user:password@proxy:port/";
  # networking.proxy.noProxy = "127.0.0.1,localhost,internal.domain";

  i18n.defaultLocale = "en_US.UTF-8";
  # console.keymap = "us";
   console = {
     font = "Lat2-Terminus16";
     keyMap = "us";
     #useXkbConfig = true; # use xkb.options in tty.
   };

  #services.xserver.enable = true;

  services.xserver.xkb.layout = "us";
  services.xserver.xkb.options = "caps:escape";

#  services.printing.enable = true;
#  services.avahi = {
#    enable = true;
#    nssmdns4 = true;
#    openFirewall = true;
#  };


  # services.pulseaudio.enable = true;

   services.pipewire = {
     enable = true;
     alsa.enable = true;
     alsa.support32Bit = true;
     pulse.enable = true;
   };
   security.rtkit.enable = true;

  # services.libinput.enable = true;

   users.users.whixie = {
     isNormalUser = true;
     extraGroups = [ "wheel" "input" ]; 
     home = "/home/whixie";
     shell = pkgs.zsh;
     packages = with pkgs; [
       tree
     ];
   };
#
  #programs.firefox.enable = true;
   programs.steam.enable = true;
   hardware.bluetooth.enable = true;

   environment.systemPackages = with pkgs; [
     vim
     wget
     git
     htop
     nvtopPackages.amd
     discord
     fastfetch
     python3
     librewolf
     net-tools
     unar
     lutris
     openrgb-with-all-plugins
     easyeffects
     vulkan-tools
     prismlauncher
     spotify
     tldr
     ani-cli
     pavucontrol
     qpwgraph
     codex
     heroic
     sbctl
     #libva-utils
     #obs-studio
   ];

#  virtualisation.waydroid.enable = true;
#  networking.nftables.enable = true;
#  networking.firewall.trustedInterfaces = [ "waydroid0" ];
#  boot.kernel.sysctl."net.ipv4.ip_forward" = 1;


  programs.throne = {
    enable = true;
    tunMode.enable = true;
  };

  programs.zsh = {
    enable = true;
    enableCompletion = true;
    autosuggestions.enable = false;
    shellAliases = {
      ff = "fastfetch --logo ~/Pictures/malologo.png";
      ffs = "fastfetch";
      susp = "systemctl suspend";
      shut = "shutdown -P now";
      bton = "bluetoothctl power on";
      btoff = "bluetoothctl power off";
      ser = "ssh -t whixie@192.168.0.101";
      config = "sudo vim ~/.config/mango/config.conf";
      _ = "sudo ";
    };
    
    ohMyZsh = {
      enable = true;
      theme = "nicoulaj";
    };
    
    histSize = 10000;
    histFile = "$HOME/.zsh_history";
    setOptions = [
      "HIST_IGNORE_ALL_DUPS"
    ];
  };

  services.flatpak.enable = true;

  services.hardware.openrgb.enable = true;

   nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) ["steam" "steam-unwrapped" "discord" "discord-unwrapped" "spotify"];

   programs.mtr.enable = true;
   programs.gnupg.agent = {
     enable = true;
     enableSSHSupport = true;
   };

   services.openssh = {
     enable = true;
     settings = {
       PermitRootLogin = "no";
       PasswordAuthentication = false;
     };
   };

  #services.zerotierone.enable = true;
  #systemd.services.zerotierone.wantedBy = lib.mkForce [];

   networking.firewall = {
     enable = true;
     allowedTCPPorts = [ 2080 ]; #порт прокси
     #allowedUDPPorts = [ 27015 26900 ]; #Half-Life
     #allowedTCPPorts = [ 6672 61455 61456 61457 61458 ]; #GTA Online и RDO?
     #allowedUDPPorts = [ 6672 61455 61456 61457 61458 ];
   };

  networking.extraHosts = ''
    127.0.0.1 paradise-s1.battleye.com
    127.0.0.1 test-s1.battleye.com
    127.0.0.1 paradiseenhanced-s1.battleye.com
  '';

  system.copySystemConfiguration = false;

  system.stateVersion = "25.11"; # Did you read the comment?

}

