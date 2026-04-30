# Caddy IP Restriction Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Restrict access to `https://litellm.m3llm.cafe` to IP `197.23.215.122`.

**Architecture:** Use Caddy's named matchers and `handle` blocks to allow specific traffic and deny everything else with a 403 response.

**Tech Stack:** Caddy (Caddyfile)

---

### Task 1: Update Caddyfile with IP Restriction

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/caddy/Caddyfile:5-7`

**Step 1: Modify the site block**

Replace:
```caddy
https://litellm.m3llm.cafe {
    reverse_proxy litellm:4000
}
```

With:
```caddy
https://litellm.m3llm.cafe {
    @allowed remote_ip 197.23.215.122
    handle @allowed {
        reverse_proxy litellm:4000
    }
    respond "Access Denied" 403
}
```

**Step 2: Validate Caddyfile (if possible)**

Run: `caddy validate --config /home/cyber/Desktop/m3llm/caddy/Caddyfile`
Expected: "Valid configuration" (Note: Skip if caddy is not in PATH)

**Step 3: Commit**

```bash
git add /home/cyber/Desktop/m3llm/caddy/Caddyfile
git commit -m "feat: restrict litellm access to 197.23.215.122"
```
