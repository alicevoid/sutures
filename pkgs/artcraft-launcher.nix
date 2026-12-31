{
  lib,
  appimageTools,
  fetchurl,
}:

# The release AppImage. Upstream's Nix flake does not build in the sandbox: its build script
#   downloads the app catalog, and its Cargo.toml patches crates that Nix vendoring leaves out.
let
  pname = "artcraft-launcher";
  version = "0.21.3";

  src = fetchurl {
    url = "https://github.com/storytold/craft-launcher/releases/download/v${version}/artcraft-launcher-${version}-linux-x86_64.AppImage";
    # Matches the release's SHA256SUMS.txt.
    hash = "sha256-/U74ur++oGg+9l9KD4mVjdH6wvht8KjHw9P8ILBDlSA=";
  };

  contents = appimageTools.extractType2 { inherit pname version src; };
in
appimageTools.wrapType2 {
  inherit pname version src;

  extraInstallCommands = ''
    install -Dm444 ${contents}/ai.storyteller.artcraft-launcher.desktop -t $out/share/applications
    cp -r ${contents}/usr/share/icons $out/share
  '';

  meta = {
    description = "Installer and updater for the Craft App Suite";
    homepage = "https://github.com/storytold/craft-launcher";
    license = with lib.licenses; [
      asl20
      mit
    ];
    mainProgram = "artcraft-launcher";
    platforms = [ "x86_64-linux" ];
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
  };
}
