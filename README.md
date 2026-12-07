<img src="https://raw.githubusercontent.com/geerlingguy/mac-dev-playbook/master/files/Mac-Dev-Playbook-Logo.png" width="250" height="156" alt="Mac Dev Playbook Logo" />

# Mac Development Ansible Playbook

[![CI][badge-gh-actions]][link-gh-actions]

This playbook installs and configures the software, tools, and macOS settings I use on my Mac for homelab management, DevOps, and general personal use. Some things in macOS are difficult to automate, so a few manual steps remain — but they're documented here.


## 🚀 Quick Start (Bootstrap)

This repository includes a bootstrap script to fully provision a new macOS machine with all required tools, applications, dotfiles, and system configuration.

### 1. Run bootstrap script

Execute the following command to provision your machine:

```bash
curl -sSL https://raw.githubusercontent.com/dazzathewiz/mac-dev-playbook/master/bootstrap.sh | bash
```

> You may be prompted to complete the Xcode Command Line Tools installation on first run. If so, re-run the bootstrap script afterwards.

---

### What the bootstrap does

The bootstrap script will:

- Install Xcode Command Line Tools (if required)
- Install Homebrew (if not already installed)
- Install Ansible
- Clone required repositories into `~/code/`
  - `dotfiles`
  - `mac-dev-playbook`
  - Additional configured repositories
- Install Ansible Galaxy dependencies

---

### 2. Run the Ansible playbook

The playbook is run separately to allow review before applying system changes.

On a fresh machine, Homebrew won't be in your shell PATH yet — run the `eval` first so `ansible-playbook` can be found:

Some casks use `.pkg` installers that call `sudo` internally. macOS ties cached sudo credentials to the TTY, so Ansible's subprocess can't reuse them — a known limitation discussed in [geerlingguy/mac-dev-playbook#53](https://github.com/geerlingguy/mac-dev-playbook/issues/53). Grant temporary passwordless sudo before running the playbook and remove it immediately after:

```bash
eval "$(/opt/homebrew/bin/brew shellenv)"
cd ~/code/mac-dev-playbook

# Grant temporary passwordless sudo for pkg-based cask installs
echo "$(whoami) ALL=(ALL) NOPASSWD: ALL" | sudo tee /etc/sudoers.d/ansible-bootstrap

ansible-playbook main.yml -e @dazzathewiz.config.yml --ask-become-pass

# Remove passwordless sudo immediately after
sudo rm /etc/sudoers.d/ansible-bootstrap
```

> After the playbook installs your dotfiles, future terminal sessions will have Homebrew in PATH automatically.

---

### 3. Authenticate GitHub CLI

Once the playbook has installed `gh`, set up GitHub authentication so git operations work:

```bash
gh auth login
```

Alternatively, re-run the bootstrap script — it will detect `gh` is now installed and prompt for authentication automatically.

---

### Notes

- Some steps may require sudo privileges.
- Sign into the **Mac App Store** before running the playbook — `mas` requires an active App Store session to install apps.
- SSH keys and additional secure configuration are handled separately.
- OSX settings are handled by the `.osx` dotfile in the [dotfiles](https://github.com/dazzathewiz/dotfiles) repo.
- The bootstrap script assumes **Apple Silicon** (Homebrew at `/opt/homebrew`). It is not tested on Intel Macs.

---

## ⚙️ Manual Setup (Alternative)

If you prefer not to use the bootstrap script:

  1. Ensure Apple's command line tools are installed (`xcode-select --install` to launch the installer).
  2. [Install Ansible](https://docs.ansible.com/ansible/latest/installation_guide/index.html):

     1. Run the following command to add Python 3 to your $PATH: `export PATH="$HOME/Library/Python/3.9/bin:/opt/homebrew/bin:$PATH"`
     2. Upgrade Pip: `sudo pip3 install --upgrade pip`
     3. Install Ansible: `pip3 install ansible`

  3. Clone or download this repositories to your local drive:
     1. "https://github.com/dazzathewiz/mac-dev-playbook.git" "mac-dev-playbook"
     2. "https://github.com/dazzathewiz/dotfiles.git" "dotfiles"
  4. Run `ansible-galaxy install -r requirements.yml` inside this directory to install required Ansible roles.
  5. Run `ansible-playbook main.yml -e @dazzathewiz.config.yml --ask-become-pass` inside this directory. Enter your macOS account password when prompted for the 'BECOME' password.

> Note: If some Homebrew commands fail, you might need to agree to Xcode's license or fix some other Brew issue. Run `brew doctor` to see if this is the case.

---

## ✅ Post-Setup Checklist (Manual)

After running the playbook, optionally verify:

- Menu bar icons are arranged as desired
- VPN is configured and accessible
- Any required third-party apps are signed in
- Desktop / Spaces layout suits your workflow
- FileVault disk encryption is enabled (see below)
- Screen lock is set to **Immediately**: System Settings → Lock Screen → "Require password after screen saver begins or display is turned off"

> ⚠️ This is a personal macOS provisioning playbook tailored to my environment.  
> Some paths, applications, and repositories may need adjustment for other users.


## ⚠️ Not Managed by Ansible / `.osx`

The following macOS settings are **intentionally not automated**. These are either:

- user preference / low-value to codify
- brittle across macOS versions
- controlled by third-party apps
- or not reliably configurable via `defaults`

### 🔒 Screen Lock

The `.osx` dotfile attempts to set screen lock via `defaults write com.apple.screensaver askForPassword` but **macOS Sequoia no longer honours this setting** — it is silently overridden by System Settings.

The correct mechanism is `sysadminctl -screenLock immediate`, which requires admin privileges and is not yet wired into the `.osx` script as it needs further testing.

**Recommended approach:**
- Set manually: System Settings → Lock Screen → "Require password after screen saver begins or display is turned off" → **Immediately**

---

### 🔑 FileVault Disk Encryption

FileVault is **not automated** but should be enabled on first use of any machine.

**Reason:**
- Enabling FileVault requires generating a personal recovery key, which must be stored securely and cannot be handled non-interactively by a script
- Requires a reboot to complete encryption
- Running `fdesetup enable` in a playbook would require storing credentials in the repo

**Recommended approach:**
- Enable manually via System Settings → Privacy & Security → FileVault before or immediately after first run of the playbook
- Store the recovery key in 1Password

---

### 🍎 Menu Bar (Status Bar)

dotfiles `.osx` setting
Menu bar configuration is **not enforced**.

This includes:
- Visibility of system icons (Wi-Fi, Bluetooth, Battery, etc.)
- Ordering/position of icons
- Control Center modules (Focus, Now Playing, etc.)
- Third-party menu bar apps (e.g. VPN clients, utilities)

**Reason:**
- Apple does not provide stable automation interfaces
- Settings frequently change between macOS versions
- Third-party apps manage their own menu bar presence

**Recommended approach:**
- Configure manually via System Settings → Control Center
- Treat as personal preference

---

### 🔐 VPN Configuration

VPN setup is **not automated**.

This includes:
- VPN profiles (WireGuard, IPSec, etc.)
- Menu bar visibility for VPN
- Connection preferences

**Reason:**
- Credentials and secrets should not be stored in this repo
- VPN configuration is environment-specific
- Often managed by dedicated apps or MDM

**Recommended approach:**
- Configure manually or via the VPN client
- Ensure VPN menu bar icon is enabled if required

---

### 🧩 Third-Party Application Settings

Application-specific preferences are **not centrally managed**, including:

- Menu bar apps (e.g. 1Password, Tailscale, Rectangle)
- App-specific UI/UX preferences
- Login/startup behaviour (unless explicitly configured elsewhere)

**Reason:**
- Each app uses its own config mechanism
- Not all apps support CLI or idempotent configuration
- Better handled per-app if needed

---

### 🖥️ Desktop / Mission Control Layout

Not enforced:
- Number of desktops (Spaces)
- Assignment of apps to specific desktops
- Desktop wallpaper per Space

**Reason:**
- Highly personal workflow preference
- Dynamic by nature
- Not reliably scriptable

---

### ⌨️ Keyboard & Input Edge Cases

Not explicitly configured unless added manually:
- Key repeat rates
- Input sources / languages
- Modifier key remapping

**Reason:**
- Defaults are acceptable
- Preferences vary between users/devices

---

### 📸 Screenshot Location

dotfiles `.osx` setting.
Screenshot location is not set.

**Default behaviour:**
- Saves to Desktop

**Reason:**
- Low impact
- Easy to change if desired


## 🤖 Claude Desktop — GitHub MCP Server

The playbook provisions everything needed to run the [GitHub MCP server](https://github.com/github/github-mcp-server) for Claude Desktop, short of the secret itself:

- `github-mcp-server` is installed via Homebrew (`homebrew-core`, no tap required).
- A launch wrapper is installed to `~/.local/bin/github-mcp-claude`. It reads a GitHub PAT out of the macOS Keychain at launch and `exec`s the server — the token never sits in a config file or in this repo.
- The wrapper is registered as the `github` entry under `mcpServers` in `~/Library/Application Support/Claude/claude_desktop_config.json`, using its fully resolved absolute path — Claude Desktop does not expand `~` in `command`. This is a read-modify-write merge (`slurp` → `combine(recursive=True)` → `to_nice_json`), not a template — any other `mcpServers` entries and unrelated top-level keys (this file also holds live app state such as `coworkUserFilesPath` and browser allowlists, and Claude Desktop writes it routinely) are preserved. Confirmed by hand-testing, using the same read-merge-write shape this task automates, that this Claude Desktop version still honours a hand-edited `mcpServers` key.
- The write only happens when `mcpServers.github.command` doesn't already match the wrapper's path. Claude Desktop writes this file with 2-space indent in insertion order, while the merge's `to_nice_json` output is 4-space and alphabetised — comparing rendered bytes would make every run "changed" even with nothing to fix, and turn each run into a slurp-then-write-back race against the app. Once the `github` entry is correct, this task doesn't touch the file at all.

**Claude Desktop must be closed while the playbook runs** — the app also writes to this file, and a race between the two will clobber one side's changes. (The `command`-only convergence check above keeps steady-state runs from creating that race at all, but a run that actually needs to write — first-time setup, or the wrapper path changing — still writes the whole file.)

### One-time manual step: create the Keychain item (GitHub)

The PAT is a secret, and `security add-generic-password` is interactive, so it is deliberately **not** provisioned by the playbook. If it's missing when the wrapper runs, the wrapper prints the exact command instead of failing cryptically:

```bash
security add-generic-password -a "$USER" -s claude-github-mcp -w
```

Use a **classic** GitHub token with **`public_repo`** scope only.

If the tools don't appear, the JSON key is no longer honoured and the server likely needs registering as a `.mcpb` extension bundle via Settings → Extensions instead — which has no CLI path today, so it would stay a permanent manual step. Once this is confirmed either way, the playbook can be extended to automate registration too.

## 🤖 Claude Desktop — Proxmox MCP Server

The playbook provisions the Proxmox MCP server for Claude Desktop, short of the secret itself:

- `proxmox-mcp-server` is installed with `uv tool install proxmox-mcp-server[router]` (no Homebrew formula exists). Unpinned, same reasoning as the Homebrew packages above — `creates:` makes the install a no-op once present; upgrade deliberately with `uv tool upgrade proxmox-mcp-server`. The `[router]` extra collapses 200+ tool schemas down to 3 via semantic routing, at no security cost (`proxmox_api_raw` is in the full toolkit either way) but a large context saving per request.
- A launch wrapper is installed to `~/.local/bin/proxmox-mcp-claude`. It reads a Proxmox API token out of the macOS Keychain at launch and `exec`s the server.
- The wrapper is registered as the `proxmox` entry under `mcpServers`, using the same command-only, read-modify-write convergence check as the GitHub server above (see that section for why).

**This server has no read-only mode of its own** and exposes `proxmox_api_raw` (arbitrary API calls). The Keychain token is the *only* boundary — it must be a `claude-ro@pve` **PVEAuditor** token with privilege separation enabled, never `root@pam` (which is this server's own default). Verify the token 403s on a write before pointing anything at it.

`proxmox_mcp_host` is the node's FQDN, not its short name — the node carries a Let's Encrypt cert issued for the FQDN, which is what lets `PROXMOX_VERIFY_SSL` stay on with no CA bundle or Keychain import. This does pin the server to a single node.

### One-time manual step: create the Keychain item (Proxmox)

```bash
security add-generic-password -a "$USER" -s claude-proxmox-mcp -w
```

## 🤖 Claude Desktop — Unraid MCP Servers

The playbook provisions an Unraid MCP server (via the Unraid Management Agent plugin) for each host listed in `unraid_mcp_servers`, short of the secrets themselves. Unlike the other servers, **these do not run on the Mac** — each runs on its Unraid host and speaks HTTP on `:8043`. Claude Desktop's config is stdio-only (`command`, never `url`), so [`mcp-remote`](https://www.npmjs.com/package/mcp-remote) runs locally as the stdio↔HTTP bridge:

- `node` (providing `npm`) and the global `mcp-remote` package are installed via `homebrew_installed_packages` / `npm_packages`. `mcp-remote` is called by its resolved absolute path rather than via `npx` — resolving the package at every launch overran Claude Desktop's startup window and surfaced as "Server disconnected".
- Each server gets its own launch wrapper, `~/.local/bin/<name>-mcp-claude`, and its own Keychain item, so no bearer token is shared between hosts. The wrapper reads the token from Keychain at launch and execs `mcp-remote` against the server's `url` with `--allow-http`, which `mcp-remote` requires for a non-HTTPS URL.
- Each wrapper is registered under `mcpServers` using the entry's `name` as the key — which is also the tool prefix Claude sees, so pick names that can't be confused. Same command-only convergence check as the other servers.
- Keys listed in `unraid_mcp_legacy_keys` are removed from `mcpServers`, and files in `unraid_mcp_legacy_wrappers` are deleted, so a superseded registration can't linger alongside the current ones.

To add a server, append an entry (`name`, `url`, `keychain_service`) to `unraid_mcp_servers` and create its Keychain item. `unnas` keeps the service name its item was originally created under, `claude-unraid-mcp`, so it doesn't follow the `claude-<name>-mcp` pattern of the others.

Read-only is enforced **on each Unraid host** (`READ_ONLY=true` in the plugin config), not by anything in this repo — a server-side flag rather than a scoped credential, weaker than the Proxmox server's PVEAuditor token. Re-test the refusal on every host after any plugin update. After editing the plugin's config file by hand, restart the agent and confirm an unauthenticated request is refused (401) — an edit isn't applied until then.

### One-time manual step: create the Keychain items (Unraid)

One per server:

```bash
security add-generic-password -a "$USER" -s claude-unraid-mcp -w   # unnas
security add-generic-password -a "$USER" -s claude-unplay-mcp -w   # unplay
```

## 🤖 Claude Desktop — Kubernetes MCP Server

The playbook provisions the [Kubernetes MCP server](https://github.com/containers/kubernetes-mcp-server) for the k3s cluster, short of the credential itself:

- `kubernetes-mcp-server` is installed via Homebrew (`homebrew-core`, a native Go binary), not `npx`. The npm package is a node shim: it needs `node` on PATH, which Claude Desktop doesn't provide, and it `console.log`s to stdout (the MCP channel) when it gets a signal. Resolving it at launch would also repeat the startup-window overrun that hit `mcp-remote`.
- A launch wrapper is installed to `~/.local/bin/kubernetes-mcp-claude`. It exports `KUBECONFIG` and passes `--kubeconfig`, both pointing at a scoped file (`~/.kube/mcp-view.config`, resolved to an absolute path at play time). It then `exec`s the server with `--read-only --disable-multi-cluster --toolsets core`.
- The wrapper is registered as the `kubernetes` entry under `mcpServers`, using the same command-only convergence check as the other servers.

**Read-only is enforced in two independent layers**, unlike Proxmox, which relies on its token alone:

1. **Server.** `--read-only` exposes only tools annotated `readOnlyHint`. `--disable-multi-cluster` and `--toolsets core` remove the context and kubeconfig tools altogether.
2. **Credential.** The kubeconfig holds **exactly one context**: the `claude-mcp-view` ServiceAccount, bound to the built-in `view` ClusterRole plus a nodes-only read role. It's declared in the fluxcd repo (`infrastructure/configs/claude-mcp-view.yaml`). `view` excludes Secrets by design. The single context isn't tidiness. This server ships context-management tools, so if it could see the admin context, switching to it would be the escalation path, and that path never has to defeat `--read-only`. **Never point this at `~/.kube/config`, and never merge contexts into it.**

### One-time manual step: build the scoped kubeconfig (Kubernetes)

The token is a live credential, so the playbook deliberately **doesn't** build this file. It's a mode `0600` file, handled the same way as the admin kubeconfig rather than through Keychain. The playbook warns if the file is missing, and the wrapper refuses to start without it. Build it after the fluxcd ServiceAccount has reconciled, using your admin kubeconfig to *read* the token and the API endpoint:

```bash
SERVER="$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')"
TOKEN="$(kubectl -n mcp get secret claude-mcp-view-token -o jsonpath='{.data.token}' | base64 -d)"
CA="$(kubectl -n mcp get secret claude-mcp-view-token -o jsonpath='{.data.ca\.crt}')"
( umask 077; cat > ~/.kube/mcp-view.config <<EOF
apiVersion: v1
kind: Config
clusters:
- name: k3s
  cluster:
    server: ${SERVER}
    certificate-authority-data: ${CA}
users:
- name: claude-mcp-view
  user:
    token: ${TOKEN}
contexts:
- name: claude-mcp-view@k3s
  context: {cluster: k3s, user: claude-mcp-view}
current-context: claude-mcp-view@k3s
EOF
)
unset SERVER TOKEN CA
```

Then prove the credential layer on its own, before wiring anything up:

```bash
export KUBECONFIG=~/.kube/mcp-view.config
kubectl get nodes                                # succeeds
kubectl get secrets -A                           # Forbidden
kubectl -n <ns> scale deploy/<name> --replicas=1 # Forbidden
```

To rotate the token, delete the `claude-mcp-view-token` Secret. Flux recreates it with a fresh token. Then rebuild this file.

## 🤖 Claude Desktop — changedetection.io MCP Server

The playbook provisions a client for changedetection.io's built-in MCP server (0.70+), short of the secrets themselves. Like the Unraid servers it doesn't run on the Mac: the app serves MCP itself as stateless Streamable HTTP at `/mcp/v1` (JSON-RPC over POST only; GET returns 405), so `mcp-remote` bridges stdio to it.

- A launch wrapper is installed to `~/.local/bin/changedetection-mcp-claude`. It reads two Keychain items at launch and execs `mcp-remote` with `--transport http-only` (no SSE fallback — the endpoint has none) and two headers:
  - `Authorization: Basic …` for the reverse proxy's basic auth in front of the app.
  - `x-api-key: <MCP token>` for changedetection itself. The app reads `Authorization` only when it carries a Bearer token and otherwise falls back to `x-api-key`, so the two credentials don't collide.
- The wrapper exports `PATH` with the Homebrew prefix first. Claude Desktop doesn't pass the login shell's `PATH`, and `mcp-remote` starts through `#!/usr/bin/env node`.
- Registered as the `changedetection` entry under `mcpServers`, same command-only convergence check as the other servers.

What the connection can do is set on the token, in changedetection's **Settings → AI → MCP Server → Access tokens**. Appending `?readonly=1` to the URL caps a connection to read-only regardless of the token.

### One-time manual steps (changedetection)

1. In the app, enable the MCP server and create a named access token with the permissions you want. It's shown once.
2. Create both Keychain items. Each prompts for its value, so neither lands in shell history:

```bash
security add-generic-password -a "$USER" -s claude-changedetection-mcp -T /usr/bin/security -w        # the MCP token
security add-generic-password -a "$USER" -s claude-changedetection-basicauth -T /usr/bin/security -w  # user:password
```

`-T /usr/bin/security` puts the reading tool on the item's access list, so the wrapper reads it with no prompt — needed for unattended runs. To replace a value later, add `-U`.

Then check both credentials against the endpoint before restarting Claude Desktop — a JSON list of tools means both headers were accepted:

```bash
curl -s https://<host>/mcp/v1 \
  -u "$(security find-generic-password -s claude-changedetection-basicauth -w)" \
  -H "x-api-key: $(security find-generic-password -s claude-changedetection-mcp -w)" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## 🤖 Claude Desktop — Home Assistant MCP Server

The playbook provisions a client for **HA-MCP**, an MCP server that runs inside Home Assistant as an integration, short of the secret itself. It doesn't run on the Mac: HA-MCP serves stateless Streamable HTTP, so `mcp-remote` bridges stdio to it.

- A launch wrapper is installed to `~/.local/bin/homeassistant-mcp-claude`. It reads one Keychain item at launch, appends it to `homeassistant_mcp_base_url` as the URL path, and execs `mcp-remote` with `--transport http-only` and `--allow-http` (`mcp-remote` refuses a non-HTTPS URL without it).
- There's no auth header: the secret path segment is the credential, and a wrong path returns 404.
- The wrapper exports `PATH` with the Homebrew prefix first, as the changedetection wrapper does.
- Registered as the `homeassistant` entry under `mcpServers`, same command-only convergence check as the other servers.

The secret URL is admin-equivalent, by deliberate choice. Rotate it with **Regenerate connect secrets now** in the HA-MCP entry's options, then recreate the Keychain item.

### One-time manual steps (Home Assistant)

1. In Home Assistant, install **HA-MCP** from **Settings → Marketplace** and restart.
2. Create a dedicated, local-only **administrator** user for it.
3. Add the **HA-MCP Server** integration entry with that login. Set **Remote access** to **Disabled** and **Network access** to **Local network**.
4. In the entry's **Configure**, turn the **Conversation-agent LLM API** off.
5. Copy the entry's direct URL, then create the Keychain item from the clipboard. It holds only the `private_…` path segment, not the whole URL:

```bash
security add-generic-password -U -a "$USER" -s claude-homeassistant-mcp -T /usr/bin/security -w "$(pbpaste | sed -E 's#.*/(private_[^/?]+).*#\1#')"
```

Check it without printing the secret — this should print `private_`:

```bash
security find-generic-password -a "$USER" -s claude-homeassistant-mcp -w | cut -c1-8
```

Keychain gotchas:

- The interactive `-w` prompt truncates long values, which is why the command above passes the value inline from the clipboard.
- Editing the item in Keychain Access drops `/usr/bin/security` from its access list, and the wrapper then prompts or fails. Always (re)create the item with the CLI and `-T /usr/bin/security`.

## 🤖 Claude Desktop — n8n MCP Server

The playbook provisions a client for n8n's built-in instance-level MCP server, short of the secret itself. Like changedetection it doesn't run on the Mac: n8n serves MCP as Streamable HTTP at `/mcp-server/http`, so `mcp-remote` bridges stdio to it.

- A launch wrapper is installed to `~/.local/bin/n8n-mcp-claude`. It reads the `claude-n8n-mcp` Keychain item at launch and execs `mcp-remote` with `--transport http-only` and an `Authorization: Bearer <token>` header. Without the token the endpoint returns 401.
- The wrapper exports `PATH` with the Homebrew prefix first, as the changedetection wrapper does.
- Registered as the `n8n` entry under `mcpServers`, same command-only convergence check as the other servers.

Unlike the infrastructure servers, this token is write-capable, by deliberate choice.

### One-time manual step: create the Keychain item (n8n)

1. In n8n, enable the instance-level MCP server and copy its access token.
2. With the token on the clipboard, create the Keychain item:

```bash
security add-generic-password -a "$USER" -s claude-n8n-mcp -T /usr/bin/security -w "$(pbpaste)"
```

Two gotchas:

- **Don't let `-w` prompt for this token.** `security add-generic-password … -w` with an interactive prompt truncates long tokens. Pass it as `-w "$(pbpaste)"` instead.
- **Don't edit the item in Keychain Access.** Editing it there removes `/usr/bin/security` from its access list, and every read then prompts for the login password. To change it, delete and recreate it with the CLI command above, keeping `-T /usr/bin/security` (or add `-U` to replace the value in place).

Then check the token against the endpoint before restarting Claude Desktop — a JSON list of tools means it was accepted:

```bash
curl -s https://<host>/mcp-server/http \
  -H "Authorization: Bearer $(security find-generic-password -s claude-n8n-mcp -w)" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## 🧠 Local Model Server (Ollama)

`tasks/local-llm.yml` installs and runs a local model server:

- **Ollama** from Homebrew, run by its own LaunchAgent (`com.dazzathewiz.ollama`). The agent is managed with `launchctl bootstrap`/`bootout`, never `brew services`.
- **Models** from `local_llm_models`. A model is pulled only if it's missing and is never re-pulled, so models change only when you edit that list and re-run the playbook. Removing a model from the list doesn't delete it.
- **Weekly upgrade** (`com.dazzathewiz.ollama-upgrade`, Sundays): `~/.local/bin/ollama-upgrade.sh` runs `brew upgrade ollama`, restarts the server if the version changed, then smoke-tests it: `/api/version` responds, a `think:false` chat with `local_llm_triage_model` returns parseable JSON, and `/api/ps` shows that model on the `mlx` runner. Results go to `~/Library/Logs/ollama/upgrade.log`. A failure also raises a macOS notification. There's no automatic rollback.
- **PR-triage check-in client** at `~/.local/share/pr-triage/pr_triage_checkin.py`. Its agent (`com.dazzathewiz.pr-triage`) is installed only when `pr_triage_enabled: true`. While it's `false`, the agent is booted out and its plist removed.

Never run `ollama signin`.

### One-time manual step: create the Keychain item (PR triage)

Needed only when enabling triage. Copy the token to the clipboard first, then create the item from it. Create or recreate the item only with this command, never by editing it in Keychain Access (see the Keychain gotchas under [Home Assistant](#one-time-manual-steps-home-assistant)):

```bash
security add-generic-password -a "$USER" -s pr-triage-n8n -T /usr/bin/security -w "$(pbpaste)"
```

Then set `pr_triage_n8n_url` and `pr_triage_enabled: true`, and re-run the playbook.

### PR-triage check-in agent

The agent is **on**: `dazzathewiz.config.yml` sets `pr_triage_enabled: true` and `pr_triage_n8n_url` to the n8n triage webhook base URL (the client appends `/claim`, `/heartbeat` and `/result`). The URL is committed alongside the other service URLs in that file, and the play fails if the agent is enabled while it's empty or still a placeholder. The agent needs the [`pr-triage-n8n` Keychain item](#one-time-manual-step-create-the-keychain-item-pr-triage); without it each run logs `skip: no token in Keychain` and exits.

Every 15 minutes the client claims up to 3 jobs, runs them on `local_llm_triage_model`, and submits results. It pre-validates each result the same way n8n does (same markdown normalisation, evidence length and substring checks, reason-code format, at most 3 reasons, exact body keys), so it doesn't send results n8n would reject. Every skip path (battery, memory pressure, no model server, n8n unreachable) exits 0 without doing anything.

Check it:

```bash
launchctl print gui/$(id -u)/com.dazzathewiz.pr-triage
```

```bash
tail -n 50 ~/Library/Logs/pr-triage/checkin.log
```

`launchctl print` should show the agent loaded with `TRIAGE_N8N_URL` in its environment. The log shows one line per posted job with n8n's `accepted=`/`reason=` reply, and never the payload or the token. Run the client's tests with `python3 tests/pr_triage_checkin_test.py`.

---

## Reconfiguring Settings

Refer to the [upstream geerlingguy/mac-dev-playbook README](https://github.com/geerlingguy/mac-dev-playbook) for advanced usage:

- Running against a remote Mac
- Running specific tagged tasks only
- Overriding default configuration values



## Included Applications / Configuration (Default)

Dock (pinned apps, in order):

  1. Mission Control
  2. Safari
  3. Messages
  4. Google Chrome
  5. System Settings
  6. 1Password
  7. App Store
  8. Terminal

Dock (removed):

  - Launchpad
  - Mail
  - Maps
  - Photos
  - FaceTime
  - Calendar
  - Contacts
  - Reminders
  - Notes
  - TV
  - Music
  - Games
  - iPhone Mirroring

Applications (installed with Homebrew Cask):

  - [1Password](https://1password.com/) + CLI
  - [Adobe Acrobat Reader](https://www.adobe.com/acrobat/pdf-reader.html)
  - [balenaEtcher](https://etcher.balena.io/)
  - [Citrix Workspace](https://www.citrix.com/products/receiver/)
  - [Discord](https://discord.com/)
  - [Dropbox](https://www.dropbox.com/)
  - [Google Chrome](https://www.google.com/chrome/)
  - [Home Assistant](https://www.home-assistant.io/)
  - [Lens](https://k8slens.dev/) (Kubernetes IDE)
  - [Logitech G Hub](https://www.logitechg.com/en-au/innovation/g-hub.html)
  - [macFUSE](https://macfuse.github.io/)
  - [Microsoft Office](https://www.microsoft.com/en-au/microsoft-365/mac/microsoft-365-for-mac)
  - [Microsoft Teams](https://www.microsoft.com/en-au/microsoft-teams/group-chat-software)
  - [Mos](https://mos.caldis.me/) (smooth scrolling)
  - [MQTT Explorer](https://mqtt-explorer.com/)
  - [Plex](https://www.plex.tv/)
  - [Slack](https://slack.com/)
  - [Spotify](https://www.spotify.com/)
  - [Visual Studio Code](https://code.visualstudio.com/)
  - [VLC](https://www.videolan.org/vlc/)
  - [Webex Meetings](https://www.webex.com/)
  - [Zoom](https://zoom.us/)

Packages (installed with Homebrew):

  - age
  - ansible
  - balena-cli
  - flux
  - gh
  - git
  - helm
  - kubernetes-cli
  - mas
  - sops
  - sshpass
  - starship
  - telnet
  - unar

Homebrew taps:

  - datreeio/datree
  - fluxcd/tap
  - hudochenkov/sshpass

My [dotfiles](https://github.com/dazzathewiz/dotfiles) are also installed into the current user's home directory, including the `.osx` dotfile for configuring many aspects of macOS for better performance and ease of use. You can disable dotfiles management by setting `configure_dotfiles: no` in your configuration.

Dotfiles installed:

  - `.zshrc`
  - `.gitconfig`
  - `.profile`
  - `.config/starship.toml`
  - `.osx`


## Author

This project was forked from the creator [Jeff Geerling](https://www.jeffgeerling.com/) (originally inspired by [MWGriffin/ansible-playbooks](https://github.com/MWGriffin/ansible-playbooks)).
