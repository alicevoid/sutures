{
  config,
  pkgs,
  ...
}:

{
  imports = [
    ./agents-browser.nix
    ./artcraft.nix
    ./desktop.nix
    ./pinball.nix
  ];

  # TODO: power management (TLP), backlight and touchpad settings.
}
