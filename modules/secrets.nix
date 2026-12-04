{ ... }:

# sops-nix: decrypts sutures/secrets/* at activation into /run/secrets (tmpfs, root 0400 by default).
#   Each host decrypts with its post-quantum age key, and with its SSH host key until the move ends.
#   Rules for who can open what: .sops.yaml. Edit a file on athreos: sops secrets/<file>.yaml

{
  # Activation fails if this file is missing. host-pq-key.sh in mindvirus homelab/security/PQC-2026-12.md creates it.
  sops.age.keyFile = "/var/lib/sops-nix/key.txt";
  # Remove once every file opens with the post-quantum keys (PQC-2026-12 chunk 8).
  sops.age.sshKeyPaths = [ "/etc/ssh/ssh_host_ed25519_key" ];
  # Proves the host reads keyFile: only post-quantum keys open this file. Remove in chunk 8.
  sops.secrets.pq-canary.sopsFile = ../secrets/pq-canary.yaml;
  sops.gnupg.sshKeyPaths = [ ];
  sops.defaultSopsFile = ../secrets/hosts.yaml;
}
