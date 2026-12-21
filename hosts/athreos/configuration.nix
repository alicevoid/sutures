{ config, pkgs, ... }:

let
  bladebro = pkgs.stdenv.mkDerivation rec {
    pname = "bladebro";
    version = "4.9.3";

    src = pkgs.fetchurl {
      url = "https://github.com/dondai44423/bladebro/releases/download/v${version}/bladebro-linux-x64";
      hash = "sha256-lPxTLjPPSaEuEfQoVRd5b+kV5ecal1egNF++wciHLjE=";
    };

    dontUnpack = true;

    nativeBuildInputs = [ pkgs.autoPatchelfHook ];
    buildInputs = [ pkgs.stdenv.cc.cc.lib ];

    installPhase = ''
      runHook preInstall
      install -Dm755 $src $out/bin/bladebro
      runHook postInstall
    '';

    meta = {
      description = "Agentic Chromium browser driver and MCP server";
      homepage = "https://github.com/dondai44423/bladebro";
      license = pkgs.lib.licenses.asl20;
      mainProgram = "bladebro";
      platforms = [ "x86_64-linux" ];
      sourceProvenance = [ pkgs.lib.sourceTypes.binaryNativeCode ];
    };
  };
in
{
  networking.hostName = "athreOS";

  # ephara's ZFS pool over NFS (Tailscale). Mounts on first access, unmounts after 10 idle minutes,
  #   so a laptop off the network never hangs on a stale mount.
  boot.supportedFilesystems = [ "nfs" ];
  fileSystems."/mnt/ephara" = {
    device = "100.75.158.9:/data";
    fsType = "nfs";
    options = [
      "nfsvers=4.2"
      "noauto"
      "x-systemd.automount"
      "x-systemd.idle-timeout=600"
      "x-systemd.mount-timeout=15"
      "nofail"
      "_netdev"
    ];
  };

  environment.systemPackages = with pkgs; [
    bladebro
    chromium
    opencode
    opencode-desktop
    xfwm4
  ];

  system.stateVersion = "25.05";
}

