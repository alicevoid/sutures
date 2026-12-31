{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
}:

stdenv.mkDerivation rec {
  pname = "bladebro";
  version = "4.9.3";

  src = fetchurl {
    url = "https://github.com/dondai44423/bladebro/releases/download/v${version}/bladebro-linux-x64";
    hash = "sha256-lPxTLjPPSaEuEfQoVRd5b+kV5ecal1egNF++wciHLjE=";
  };

  dontUnpack = true;

  nativeBuildInputs = [ autoPatchelfHook ];
  buildInputs = [ stdenv.cc.cc.lib ];

  installPhase = ''
    runHook preInstall
    install -Dm755 $src $out/bin/bladebro
    runHook postInstall
  '';

  meta = {
    description = "Agentic Chromium browser driver and MCP server";
    homepage = "https://github.com/dondai44423/bladebro";
    license = lib.licenses.asl20;
    mainProgram = "bladebro";
    platforms = [ "x86_64-linux" ];
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
  };
}
