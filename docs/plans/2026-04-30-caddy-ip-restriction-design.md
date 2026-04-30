# Design: Caddy IP Restriction for LiteLLM

## Goal
Restrict access to `https://litellm.m3llm.cafe` to a specific IP address (197.23.215.122) to enhance security.

## Proposed Changes
- Modify `caddy/Caddyfile`
- Add a named matcher `@allowed` using `remote_ip`
- Wrap the `reverse_proxy` in a `handle @allowed` block
- Add a default `respond "Access Denied" 403` for all other traffic

## Verification
- Syntax check: `caddy validate --config caddy/Caddyfile` (if caddy is available locally)
- Manual verification by user from the specified IP.
