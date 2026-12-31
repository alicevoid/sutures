{
  pkgs,
  ...
}:

# Usage: pinball [table]
#        pinball --calibrate [--force] [table... | all]
# Force a monitor: VPX_LAYOUT_OUTPUT=eDP-1 pinball
let
  flake = "github:haylinmoore/pinball.nix";
  frameTimer = pkgs.runCommandCC "vpx-frametimer.so" { } ''
    $CC -shared -fPIC -O2 -Wall ${./vpx-frametimer.c} -o $out -ldl
  '';
in
{
  environment.systemPackages = [
    (pkgs.writeShellApplication {
      name = "pinball";
      runtimeInputs = with pkgs; [
        python3
        xrandr
        # pw-dump and wpctl mute the calibration runs.
        pipewire
        wireplumber
      ];
      text = ''
        if [[ "''${1:-}" == --calibrate ]]; then
          shift
          export PINBALL_FLAKE=${flake} VPX_LAYOUT=${./vpx-layout.py} VPX_FRAMETIMER=${frameTimer}
          exec python3 ${./vpx-calibrate.py} "$@"
        fi
        exec python3 ${./vpx-layout.py} \
          nix --extra-experimental-features 'nix-command flakes' \
          run ${flake} -- "$@"
      '';
    })
  ];
}
