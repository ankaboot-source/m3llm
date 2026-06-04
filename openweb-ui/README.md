# openweb-ui — Fork Overlay Files

Place files here mirroring the fork's repo structure to override them at exact paths in the open-webui source tree before building the Docker image.

## Path Mapping

| This path | → Overrides in fork |
|---|---|
| `openweb-ui/backend/...` | `$FORK_SRC/backend/...` |
| `openweb-ui/src/...` | `$FORK_SRC/src/...` (Svelte app source) |
| `openweb-ui/static/static/...` | `$FORK_SRC/static/static/...` (SvelteKit static assets) |

## How it works

`scripts/build_openwebui.sh` clones the fork, copies all files from `openweb-ui/` into the clone, then builds the Docker image. The copy uses `cp -r ./openweb-ui/* "$SRC/"`, so file paths here mirror the fork's repo structure exactly.
