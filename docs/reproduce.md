# Remeasure a client

## JSON output

`demo --json`, `replay DIRECTORY --json` and `run --client NAME --json` print one
`{"schema":"mcp-model-view/v1","rows":[...]}` object on stdout. Each row has a
`client`, a `version` and `cells`. Each cell supplies the measured `value`, its `state`
and a relative `source` path to the redacted request. Resolve it against the replay
directory, the capture root, or the bundled results. Do not combine SDK hosts with
native CLIs when computing the published counts.

An invalid capture or command exits 2. Run each new measurement in a fresh output
directory on a local filesystem that supports hard links. The index appears only after
the full staged capture passes offline replay.

## Measuring a client

`uv sync --locked` prepares the Python environment. [Client pins and install commands](clients.md) are separate, so `demo` never has to install a client. Pass the binary under the temporary install prefix to `run`; use `--out /path/to/empty-directory` for a new capture tree. Never pass a vendor API key. The only provider is the responder bound by the runner to `127.0.0.1`.

On macOS the runner uses `sandbox-exec`: its only outbound socket destination is the mock port; it denies access to data in the real home except the Python environment, probe package and Node executable. Install the client outside the real home, in a temporary prefix. This is a measurement setup for trusted, pinned clients, not a general sandbox for untrusted binaries.

On Linux, use a **disposable VM or container with no personal home, host sockets, host credentials or sensitive mounts**. A network namespace alone does not isolate a filesystem. Inside that disposable system, set `MODEL_VIEW_DISPOSABLE=1` to acknowledge this condition; the runner separately rejects a namespace with non-loopback interfaces. CI uses an ephemeral GitHub-hosted VM. For example, inside the VM, after installing Qwen in `$prefix`:

```sh
sudo unshare --net bash -ceu 'ip link set lo up; exec sudo -u "$1" env MODEL_VIEW_DISPOSABLE=1 PATH="$2" HOME="$3" .venv/bin/mcp-model-view run --client qwen --bin "$4"' _ "$(id -un)" "$PATH" "$HOME" "$prefix/node_modules/.bin/qwen"
```

A client cannot inherit the caller's tokens: the child environment starts with an allowlist and the adapter supplies only its local configuration. Each client's version is read inside the same isolation as its measurement. The suite bounds request size, tool listings, model turns and subprocess time. If a probe times out or cannot establish the boundary, it fails rather than publishing an inferred row. The captures use a fixed script, not a random seed or generated model answers.

Pinned CI installs the open-source CLIs and library hosts, then disables external networking for tests and measurements. It compares all cell values, not the dates or request fingerprints (temp paths and system instructions can vary). It also rebuilds README, CSV and Markdown from the committed captures and rejects changes.

The workflow's manual `latest` option measures only the open-source CLIs at their latest npm versions. It saves redacted records as an artifact without updating the matrix. Both modes reject a manifest with missing or extra clients. Claude Code runs locally only, never on a hosted runner.

There is no weekly trigger while the repository is private. Making it public does not turn one on: after publication, add `schedule: [{cron: '17 6 * * 1'}]` under `on:` in `.github/workflows/ci.yml` (Mondays at 06:17 UTC). The existing job guard permits scheduled work only for a public repository, and scheduled runs select latest clients and write only the redacted artifact.
