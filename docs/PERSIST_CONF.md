# 🔐 Persisting LiteLLM + OpenWebUI Configuration (Docker)

To ensure configuration persists across Docker restarts, environment variables must be properly defined and injected during deployment.

This setup uses:
- [.env.example](https://github.com/ankaboot-source/m3llm/blob/main/.env.example) → template file tracked in git
- `.env` → actual runtime file (generated during deployment)
- GitHub Secrets → for sensitive production values

---

## 📚 Where to find official environment variables

You can refer to the official documentation for full and updated variable lists:

### LiteLLM
- https://docs.litellm.ai/docs/proxy/config_settings


### OpenWebUI (OWUI)
- https://docs.openwebui.com/reference/env-configuration/

---

##  Adding environment variables

### Secrets

1- Add your secret variable to [.env.example](https://github.com/ankaboot-source/m3llm/blob/main/.env.example) (MUST HAVE `YOUR_` PREFIX)

Example:

`LITELLM_MASTER_KEY=YOUR_LITELLM_MASTER_KEY`

2- Add the secret value to GitHub secrets

3- Pass the secret to the [deployment workflow](https://github.com/ankaboot-source/m3llm/blob/main/.github/workflows/deploy.yml) (Follow the examples found in same workflow)

### Non secret variables

- Add the plain value of your variable directly to [.env.example](https://github.com/ankaboot-source/m3llm/blob/main/.env.example)

Example: 

`WEBUI_NAME=m3llm`
