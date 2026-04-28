# Open WebUI Fork Trigger Workflow

To automate deployments when the UI fork is updated, add this file to your fork repository at `.github/workflows/trigger-m3llm.yml`.

**Prerequisite:** Add the `GH_PAT` secret to your fork repository.

```yaml
name: Trigger M3LLM Deployment

on:
  push:
    branches:
      - main

jobs:
  trigger:
    runs-on: ubuntu-latest
    steps:
      - name: Dispatch Event to M3LLM
        run: |
          curl -X POST \
            -H "Accept: application/vnd.github.v3+json" \
            -H "Authorization: token ${{ secrets.GH_PAT }}" \
            https://api.github.com/repos/ankaboot-source/m3llm/dispatches \
            -d '{"event_type": "ui-updated"}'
```
