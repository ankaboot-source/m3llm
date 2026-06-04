# openweb-ui — Fork Overlay Files

Place files here mirroring the fork's repo structure to override them at exact paths inside the container.

Examples:
- `openweb-ui/backend/main.py` → overlays `/app/backend/main.py`
- `openweb-ui/static/static/x.png` → overlays `/app/static/static/x.png`

See `Dockerfile.openwebui` and `scripts/sync_openwebui.sh` for how these are applied.
