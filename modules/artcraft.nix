{ pkgs, ... }:

# The launcher must install Craft apps as Flatpaks (Settings, "Install new apps as").
#   Its .deb and .rpm route cannot work on NixOS. Its in-app self-update cannot write the
#   Nix store; bump version and hash in pkgs/artcraft-launcher.nix.
{
  environment.systemPackages = [ (pkgs.callPackage ../pkgs/artcraft-launcher.nix { }) ];

  # Some Craft apps ship only as an AppImage.
  programs.appimage = {
    enable = true;
    binfmt = true;
  };
}
