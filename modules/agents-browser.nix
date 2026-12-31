{
  lib,
  pkgs,
  ...
}:

# Kept off the servers: an agent that reads web pages there could be steered into the
#   kubeconfig and sops keys. Vault: homelab/bearings/IDEA-25-SERVER-BROWSER.md.
let
  bladebro = pkgs.callPackage ../pkgs/bladebro.nix { };
in
{
  environment.systemPackages = with pkgs; [
    bladebro
    chromium
    opencode-desktop
    # BladeBro's Xvfb browser gets normal window geometry only under a window manager.
    xfwm4
  ];

  home-manager.users.alice.programs.opencode.settings.mcp.servers.bladebro = {
    type = "local";
    command = [
      (lib.getExe bladebro)
      "mcp"
    ];
    environment = {
      CHROME_PATH = lib.getExe pkgs.chromium;
      # Nix owns BladeBro updates. Bump version and hash in pkgs/bladebro.nix.
      BLADE_NO_UPDATE_CHECK = "1";
    };
    codemode = false;
  };
}
