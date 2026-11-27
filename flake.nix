{
  description = "nix snezhinki";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    nixpkgs-old-lo.url = "github:NixOS/nixpkgs/044bfe75bfe4c7bbe043dc17b5e42ea823b84a09";
    home-manager = {
      url = "github:nix-community/home-manager/master";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { self, nixpkgs, home-manager, nixpkgs-old-lo, ... }:
  let
    system = "x86_64-linux";
  in {
    packages.${system}.dwl =
      (nixpkgs.legacyPackages.${system}.callPackage ./dwl/package.nix { }).overrideAttrs (old: {
        postPatch = old.postPatch + ''
          substituteInPlace desktop.h \
            --replace-fail '|| !c || !c->mon' '|| !c || c->isfloating || !c->mon'
        '';
      });

    nixosConfigurations.NixOSMachine = nixpkgs.lib.nixosSystem {
      inherit system;
      specialArgs.dwlPackage = self.packages.${system}.dwl;
      modules = [
        ./configuration.nix
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.users.whixie = ./home.nix;
        }
        {
          environment.systemPackages = [
            nixpkgs-old-lo.legacyPackages.x86_64-linux.libreoffice-fresh
          ];
        }
      ];
    };
  };
}
