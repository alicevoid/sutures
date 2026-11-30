{
  config,
  pkgs,
  ...
}:

# activate:   sudo /run/current-system/specialisation/gaming/bin/switch-to-configuration switch
# deactivate: sudo /nix/var/nix/profiles/system/bin/switch-to-configuration switch
{
  specialisation.gaming.configuration = {
    programs.steam.enable = true;
    hardware.graphics.enable32Bit = true;

    environment.systemPackages = with pkgs; [
      obs-studio
    ];
  };
}
