# LiteLLM Customer ID Tracking Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Enable Open WebUI to pass the local `user_id` to LiteLLM via the `x-litellm-customer-id` header for better tracking and auditing.

**Architecture:** We will enable Open WebUI's header forwarding feature and customize the User ID header name. This will be done by adding environment variables to `.env.example` and the active `.env` file. Since `docker-compose.yml` already uses `env_file: .env` for the `open-webui` service, no changes are strictly required there, but we will verify it.

**Tech Stack:** Docker Compose, Open WebUI, LiteLLM

---

### Task 1: Update `.env.example`

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/.env.example`

**Step 1: Add LiteLLM tracking variables**
Add the following to the end of the file:
```env
# ---- LITELLM CUSTOMER TRACKING ----
# Enable forwarding user/session info to upstream providers
ENABLE_FORWARD_USER_INFO_HEADERS=True
# Customize the header name for the User ID (LiteLLM specific)
FORWARD_USER_INFO_HEADER_USER_ID=x-litellm-customer-id
```

**Step 2: Commit**
```bash
git add .env.example
git commit -m "feat: add litellm tracking vars to .env.example"
```

---

### Task 2: Update `.env`

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/.env`

**Step 1: Add LiteLLM tracking variables**
Add the following to the end of the file:
```env
# ---- LITELLM CUSTOMER TRACKING ----
ENABLE_FORWARD_USER_INFO_HEADERS=True
FORWARD_USER_INFO_HEADER_USER_ID=x-litellm-customer-id
```

**Step 2: No commit for .env**
(Note: `.env` is typically gitignored)

---

### Task 3: Verify Docker Compose Configuration

**Step 1: Run docker-compose config**
Run: `docker-compose config | grep -E "ENABLE_FORWARD_USER_INFO_HEADERS|FORWARD_USER_INFO_HEADER_USER_ID"`
Expected: Output showing the values from `.env`.

---

### Task 4: Restart Services (Optional/Recommendation)
Inform the user that a restart is required to apply changes.
Run: `docker-compose up -d`
