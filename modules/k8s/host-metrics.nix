{
  config,
  lib,
  pkgs,
  ...
}:

# SMART and zpool facts for the cluster's node-exporter (textfile collector), hourly.
#   The newspaper's homelab panel reads them. If you move OUT in host-metrics.py, also change
#   --collector.textfile.directory in staples monitoring/kube-prometheus-stack/values.yaml.

{
  systemd.services.host-metrics = {
    description = "Write SMART and zpool metrics for node-exporter";
    path = [ pkgs.smartmontools ] ++ lib.optional config.boot.zfs.enabled config.boot.zfs.package;
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${pkgs.python3}/bin/python3 ${./host-metrics.py}";
      StateDirectory = "prometheus-node-exporter";
      StateDirectoryMode = "0755";
      ProtectSystem = "strict";
      ProtectHome = true;
      PrivateTmp = true;
      PrivateNetwork = true;
      NoNewPrivileges = true;
    };
  };
  systemd.timers.host-metrics = {
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnBootSec = "2min";
      OnUnitActiveSec = "1h";
    };
  };
}
