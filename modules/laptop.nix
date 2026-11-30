{
  config,
  pkgs,
  ...
}:

{
  imports = [
    ./desktop.nix
    ./pinball.nix
  ];

  # TODO: power management (TLP), backlight and touchpad settings.
}
