{ config, pkgs, ... }:

# The newspaper's daily run (literate-invention paper/daily.py, vault DAILY_RUN): every 10 minutes
#   a tick builds the paper once a day and prints it when the printer is on and ready. The times
#   live in the script (`bin/paper daily set time=8:15`), so changing them needs no rebuild.
#   It runs the clone at `clone`, which pulls origin/main before each build (`update` setting).

let
  clone = "/home/alice/paper-daily";
in
{
  systemd.services.paper-daily = {
    description = "Newspaper daily run: one tick";
    # bin/paper enters the repo's dev shell with nix; git pulls over ssh; the CUPS tools print and ask the printer.
    path = [
      config.nix.package
      pkgs.git
      pkgs.openssh
      pkgs.bash
      config.services.printing.package
    ];
    # Harmless before the clone exists: the tick is skipped, not failed.
    unitConfig.ConditionPathExists = "${clone}/bin/paper";
    serviceConfig = {
      Type = "oneshot";
      User = "alice";
      Group = "users";
      WorkingDirectory = clone;
      ExecStart = "${clone}/bin/paper daily tick";
      # A build takes about 3 minutes; a print may wait up to `cancel_after` (15) for the printer.
      TimeoutStartSec = "40min";
      Nice = 10;
    };
  };
  systemd.timers.paper-daily = {
    wantedBy = [ "timers.target" ];
    # No catch-up after downtime: a missed tick must never print late. The next tick covers it.
    timerConfig = {
      OnCalendar = "*:0/10";
      Persistent = false;
    };
  };
}
