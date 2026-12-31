{ ... }:

# Web search goes through the Claude Code login. On a new host run `claude auth login`,
#   then `opencode auth login claude-agent`. The browser tools are in agents-browser.nix.
{
  home-manager.users.alice.programs.opencode = {
    enable = true;
    # OpenCode writes opencode.json and cli.json itself (/models, /connect).
    #   This config loads as a layer on top, through session variables set at login.
    mutableSettings = true;

    settings = {
      username = "Amelia";
      model = "opencode-go/kimi-k3.1-pro";
      # Snapshots keep an internal git object database.
      snapshots = false;
      websearch.provider = "claude-agent";
    };

    cli = {
      theme = {
        name = "system";
        mode = "system";
      };
      animations = true;
      mouse = true;
      prompt = {
        paste = "compact";
        image_preview = true;
        hints = true;
      };
      session = {
        sidebar = "auto";
        scrollbar = true;
        thinking = "hide";
        image_preview = true;
        markdown = "rendered";
        permissions = "prompt";
      };
      tabs = {
        mode = "auto";
        scope = "cwd";
        layout = "horizontal";
        indicators = "status";
      };
      attention = {
        notifications = true;
        sound = false;
      };
      terminal = {
        title = true;
        copy = "select";
      };
    };
  };
}
