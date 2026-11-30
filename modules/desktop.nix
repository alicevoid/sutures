{
  config,
  pkgs,
  ...
}:

{
  services.xserver.enable = true;
  services.displayManager.gdm.enable = true;
  services.desktopManager.gnome.enable = true;
  services.xserver.xkb = {
    layout = "us";
    variant = "";
  };

  # keyd runs command() as root, so systemd-run starts flameshot in alice's session.
  services.keyd = {
    enable = true;
    keyboards = {
      default = {
        ids = [ "*" ];
        settings = {
          main = {
            capslock = "escape";
            rightshift = "rightshift";
            rightcontrol = "rightcontrol";
            rightalt = "rightalt";
          };
          alt = {
            sysrq = "command(systemd-run --user --machine=alice@.host --collect -- ${pkgs.flameshot}/bin/flameshot gui)";
          };
        };
      };
    };
  };

  services.printing.enable = true;

  services.pulseaudio.enable = false;
  security.rtkit.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    alsa.support32Bit = true;
    pulse.enable = true;
  };

  services.flatpak.enable = true;
  gtk.iconCache.enable = true;

  # DoH asks a public resolver, gets the WAN IP and hangs on the NAT hairpin.
  #   Vault: homelab/networking/DNS-ROUTING.md.
  programs.firefox = {
    enable = true;
    policies.DNSOverHTTPS = {
      Enabled = false;
      Locked = true;
    };
  };

  environment.systemPackages = with pkgs; [
    age # secrets: age-keygen, and the key type sops uses
    filezilla
    grim
    obsidian
    sops # edit the encrypted files in sutures/secrets
    ssh-to-age # turn a host's SSH key into its age key
    vscode
    wireshark
    wl-clipboard
    zoom-us
  ];
}
