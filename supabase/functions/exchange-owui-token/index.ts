// exchange-owui-token — exchanged the Supabase magic-link token for a
// passwordless OWUI session.
//
// POST {access_token} -> {token, message} | {error}
// OPTIONS -> CORS preflight (204)
//
// Flow:
//   1. Call Supabase /auth/v1/user with the access_token to get the email.
//   2. Look up the most recent non-expired pending_signups row for that email.
//   3. Admin sign in to OWUI, list users, find the one matching the email.
//        - if missing: create a new OWUI user with a random password
//        - if present: rotate the password, then sign in
//   4. Mark the pending_signups row as `consumed`.
//   5. Return {token, message} to the caller (the /auth/callback page).
//
// Env vars:
//   SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY
//   OWUI_URL                e.g. https://m3llm.cafe
//
// OWUI admin credentials (OWUI_ADMIN_EMAIL, OWUI_ADMIN_PASSWORD) are stored in
// the Supabase vault by the deploy workflow and read at runtime via the
// public.get_vault_secret RPC — they are NOT available as Deno env vars in the
// self-hosted edge-runtime container.

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SUPABASE_SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
const SUPABASE_ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
const OWUI_URL = (Deno.env.get("OWUI_URL") ?? "https://m3llm.cafe").replace(/\/+$/, "");

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "https://m3llm.cafe",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization",
  "Access-Control-Max-Age": "86400",
};

interface PendingRow {
  id: string;
  email: string;
  message: string;
  status: string;
  expires_at: string;
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...CORS_HEADERS },
  });
}

function generateRandomPassword(): string {
  // 32 random bytes, base64-encoded. The user never sees this password — OWUI
  // stores it internally and we immediately exchange it for a session token.
  const buf = new Uint8Array(32);
  crypto.getRandomValues(buf);
  let bin = "";
  for (const b of buf) bin += String.fromCharCode(b);
  return btoa(bin);
}

async function getVaultSecret(name: string): Promise<string> {
  // The deploy workflow writes OWUI admin credentials to the Supabase vault
  // (vault.secrets), which are NOT exposed as Deno env vars in the self-hosted
  // edge-runtime. Read them at runtime via the public.get_vault_secret RPC
  // using the service_role key.
  const res = await fetch(`${SUPABASE_URL}/rest/v1/rpc/get_vault_secret`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_SERVICE_ROLE_KEY,
      "Authorization": `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`,
    },
    body: JSON.stringify({ secret_name: name }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`vault secret "${name}" lookup failed (${res.status}): ${text}`);
  }
  const value = await res.json() as string | null;
  return value ?? "";
}

async function getUserFromAccessToken(
  accessToken: string,
): Promise<{ email: string }> {
  // GoTrue's GET /auth/v1/verify already consumed the token and redirected
  // to /auth/callback#access_token=... — we use the access_token to fetch
  // the user's email via /auth/v1/user.
  const res = await fetch(`${SUPABASE_URL}/auth/v1/user`, {
    headers: {
      "apikey": SUPABASE_ANON_KEY,
      "Authorization": `Bearer ${accessToken}`,
    },
  });
  if (!res.ok) {
    throw Object.assign(new Error("invalid or expired access token"), { status: 401 });
  }
  const data = await res.json() as {
    email?: string | null;
  };
  const email = data.email;
  if (!email) {
    throw Object.assign(new Error("no email found in user record"), { status: 401 });
  }
  return { email };
}

async function fetchPendingSignup(email: string): Promise<PendingRow | null> {
  const url =
    `${SUPABASE_URL}/rest/v1/pending_signups`
    + `?email=eq.${encodeURIComponent(email)}`
    + `&status=eq.pending`
    + `&expires_at=gt.${encodeURIComponent(new Date().toISOString())}`
    + `&order=created_at.desc`
    + `&limit=1`;
  const res = await fetch(url, {
    headers: {
      "apikey": SUPABASE_SERVICE_ROLE_KEY,
      "Authorization": `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`,
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`pending_signups lookup failed (${res.status}): ${text}`);
  }
  const rows = await res.json() as PendingRow[];
  return rows[0] ?? null;
}

async function markPendingSignupConsumed(
  id: string,
): Promise<void> {
  // Filter by both id AND status=pending so two concurrent requests for the
  // same email cannot both consume the same row (defense-in-depth on top of
  // the single-use OTP verification that already prevents the race in
  // practice).
  const url =
    `${SUPABASE_URL}/rest/v1/pending_signups`
    + `?id=eq.${encodeURIComponent(id)}`
    + `&status=eq.pending`;
  const res = await fetch(url, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_SERVICE_ROLE_KEY,
      "Authorization": `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`,
      "Prefer": "return=minimal",
    },
    body: JSON.stringify({ status: "consumed" }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`pending_signups update failed (${res.status}): ${text}`);
  }
}

interface OwuiAdminToken { token: string }

async function owuiAdminSignIn(): Promise<string> {
  // Admin credentials live in the Supabase vault, not in env vars — fetch them
  // at runtime on every request (cheap RPC, and avoids caching secrets in
  // module scope across worker invocations).
  const [adminEmail, adminPassword] = await Promise.all([
    getVaultSecret("owui_admin_email"),
    getVaultSecret("owui_admin_password"),
  ]);
  if (!adminEmail || !adminPassword) {
    throw Object.assign(
      new Error("OWUI admin credentials not found in vault"),
      { status: 500 },
    );
  }
  const res = await fetch(`${OWUI_URL}/api/v1/auths/signin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: adminEmail,
      password: adminPassword,
    }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`OWUI admin signin failed (${res.status}): ${text}`);
  }
  const data = await res.json() as OwuiAdminToken;
  if (!data.token) {
    throw new Error("OWUI admin signin returned no token");
  }
  return data.token;
}

interface OwuiUser { id: string; email: string; role?: string }

async function owuiListUsers(adminJwt: string): Promise<OwuiUser[]> {
  const res = await fetch(`${OWUI_URL}/api/v1/users/`, {
    headers: { "Authorization": `Bearer ${adminJwt}` },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`OWUI list users failed (${res.status}): ${text}`);
  }
  // OWUI /api/v1/users/ returns { users: [...], total: N }, not a bare array.
  const data = await res.json() as { users?: OwuiUser[] } | OwuiUser[];
  return Array.isArray(data) ? data : (data.users ?? []);
}

/**
 * Paginate through ALL OWUI users to find one by email.
 *
 * /api/v1/users/ is paginated (default page size ~50). A plain list+find
 * misses users on later pages, causing the handler to try createUser on an
 * email that already exists → 400 "already registered". This walks every
 * page until the email is found or the list is exhausted.
 *
 * Email comparison is case-insensitive (Google may return a different case
 * than the one stored by OWUI's email/password signup).
 */
async function owuiFindUserByEmail(
  adminJwt: string,
  email: string,
): Promise<OwuiUser | null> {
  const pageSize = 100;
  const target = email.toLowerCase();
  let page = 1;
  while (true) {
    const res = await fetch(
      `${OWUI_URL}/api/v1/users/?page=${page}&limit=${pageSize}`,
      { headers: { "Authorization": `Bearer ${adminJwt}` } },
    );
    if (!res.ok) {
      const text = await res.text();
      throw new Error(`OWUI list users failed (${res.status}): ${text}`);
    }
    const data = await res.json() as { users?: OwuiUser[] } | OwuiUser[];
    const users = Array.isArray(data) ? data : (data.users ?? []);
    const found = users.find((u) => u.email?.toLowerCase() === target);
    if (found) return found;
    if (users.length < pageSize) return null; // last page exhausted
    page++;
  }
}

async function owuiCreateUser(
  adminJwt: string,
  email: string,
  password: string,
): Promise<OwuiAdminToken> {
  const res = await fetch(`${OWUI_URL}/api/v1/auths/add`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${adminJwt}`,
    },
    body: JSON.stringify({
      name: email,
      email,
      password,
      role: "user",
    }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`OWUI create user failed (${res.status}): ${text}`);
  }
  const data = await res.json() as OwuiAdminToken;
  if (!data.token) {
    throw new Error("OWUI create user returned no token");
  }
  return data;
}

async function owuiUpdateUserPassword(
  adminJwt: string,
  userId: string,
  password: string,
): Promise<void> {
  const res = await fetch(
    `${OWUI_URL}/api/v1/users/${encodeURIComponent(userId)}/update`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${adminJwt}`,
      },
      body: JSON.stringify({ password }),
    },
  );
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`OWUI update user failed (${res.status}): ${text}`);
  }
}

async function owuiSignInAsUser(
  email: string,
  password: string,
): Promise<string> {
  const res = await fetch(`${OWUI_URL}/api/v1/auths/signin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`OWUI user signin failed (${res.status}): ${text}`);
  }
  const data = await res.json() as OwuiAdminToken;
  if (!data.token) {
    throw new Error("OWUI user signin returned no token");
  }
  return data.token;
}

// Exported for unit tests (test_unit.ts). The handler contains all request
// processing logic; `serve()` below wires it to the edge-runtime HTTP server.
export async function handler(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  if (req.method !== "POST") {
    return jsonResponse({ error: "method not allowed" }, 405);
  }

  if (
    !SUPABASE_URL || !SUPABASE_SERVICE_ROLE_KEY || !SUPABASE_ANON_KEY
  ) {
    return jsonResponse({ error: "missing configuration" }, 500);
  }

  let payload: { access_token?: unknown };
  try {
    payload = await req.json();
  } catch {
    return jsonResponse({ error: "invalid JSON body" }, 400);
  }

  const accessToken = typeof payload.access_token === "string" ? payload.access_token : "";
  if (!accessToken) {
    return jsonResponse({ error: "access_token is required" }, 400);
  }

  try {
    // 1. Get the user's email from the access token.
    const { email } = await getUserFromAccessToken(accessToken);

    // 2. Find the pending_signups row for this email. Magic-link signups have
    //    a row (carrying the user's pre-typed message); OAuth (Facebook) SSO
    //    signups do NOT — they arrive here without a pending_signups row, so
    //    we fall back to a default welcome message and skip row consumption.
    const row = await fetchPendingSignup(email);
    const message = row ? row.message : "Connecté. Pose ta question à m3llm.";

    // 3. Admin sign-in to OWUI, then locate (or create) the user.
    const adminJwt = await owuiAdminSignIn();
    const existing = await owuiFindUserByEmail(adminJwt, email);

    const randomPassword = generateRandomPassword();
    let userJwt: string;
    if (existing) {
      await owuiUpdateUserPassword(adminJwt, existing.id, randomPassword);
      userJwt = await owuiSignInAsUser(email, randomPassword);
    } else {
      try {
        const created = await owuiCreateUser(adminJwt, email, randomPassword);
        userJwt = created.token;
      } catch (createErr) {
        // Race / pagination miss: the email is already registered but was not
        // returned by the paginated list (e.g. created concurrently, or the
        // list endpoint is eventually consistent). Recover by re-searching and
        // falling back to the update-password + sign-in path.
        const msg = createErr instanceof Error ? createErr.message : String(createErr);
        if (/already registered/i.test(msg)) {
          const existingNow = await owuiFindUserByEmail(adminJwt, email);
          if (existingNow) {
            await owuiUpdateUserPassword(adminJwt, existingNow.id, randomPassword);
            userJwt = await owuiSignInAsUser(email, randomPassword);
          } else {
            throw createErr;
          }
        } else {
          throw createErr;
        }
      }
    }

    // 4. Mark the pending_signups row as consumed (magic-link flow only).
    //    The OWUI JWT is returned to the callback page via the HTTP response
    //    and is NOT persisted in the database (no bearer-token retention).
    if (row) {
      await markPendingSignupConsumed(row.id);
    }

    // 5. Hand the JWT + the message back to the callback page.
    return jsonResponse({ token: userJwt, message }, 200);
  } catch (err) {
    const status = (err as { status?: number })?.status;
    if (status === 401) {
      return jsonResponse({ error: "invalid or expired token" }, 401);
    }
    console.error("exchange-owui-token error:", err);
    const message = err instanceof Error ? err.message : "internal error";
    return jsonResponse({ error: message }, 500);
  }
}

// Only start the HTTP server when NOT imported by a test. The Supabase edge
// runtime loads this module as the function entry point and expects `serve()`
// to register the handler. In Deno tests, DENO_TESTING=1 is set before the
// dynamic import (see test_unit.ts), so `serve()` is skipped and tests can
// call `handler()` directly with mock Request objects.
if (Deno.env.get("DENO_TESTING") !== "1") {
  serve(async (req) => handler(req));
}
