{ ... }:

{
  imports = [
    ./node.nix
    ./host-metrics.nix
    ./k3s.nix
    ./cilium.nix
    ./argocd.nix
    ./secrets.nix
  ];
}
