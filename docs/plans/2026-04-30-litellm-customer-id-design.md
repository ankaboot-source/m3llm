# Design: LiteLLM Customer Tracking Configuration

**Date:** 2026-04-30
**Topic:** Passing User ID as x-litellm-customer-id in Open WebUI Header

## Overview
Open WebUI needs to forward the local `user_id` to LiteLLM to enable per-user tracking, auditing, and cost management. This is achieved by configuring Open WebUI to forward user information headers and customizing the header name for the User ID to match LiteLLM's expectation (`x-litellm-customer-id`).

## Requirements
- Forward Open WebUI `user_id` to upstream providers.
- Use the header name `x-litellm-customer-id` for this purpose.
- Ensure the configuration is preserved across deployments by updating template and orchestration files.

## Proposed Changes

### 1. Environment Configuration (`.env.example`)
Add the following variables to `.env.example`:
- `ENABLE_FORWARD_USER_INFO_HEADERS=True`: Enables the header forwarding feature globally in Open WebUI.
- `FORWARD_USER_INFO_HEADER_USER_ID=x-litellm-customer-id`: Overrides the default header name (`X-Open-WebUI-User-Id`) with the one required by LiteLLM.

### 2. Orchestration (`docker-compose.yml`)
Verify that the `open-webui` service correctly picks up these variables. Since `open-webui` typically uses an `env_file` or maps variables from the host, we will ensure it is configured to receive these new settings.

## Data Flow
1. User sends a chat message to Open WebUI.
2. Open WebUI identifies the user and prepares the request to LiteLLM.
3. Open WebUI injects `x-litellm-customer-id: <user_id>` into the request headers.
4. LiteLLM receives the request and tracks the activity against the provided customer ID.

## Verification
- Run `docker-compose config` to ensure variables are correctly mapped.
- Inspect outgoing network traffic from Open WebUI (if possible in dev environment) to verify the header presence.
