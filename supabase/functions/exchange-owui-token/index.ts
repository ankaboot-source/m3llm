// exchange-owui-token — exchanged the Supabase magic-link token for a
// passwordless OWUI session.
//
// POST {token_hash, type} -> {token, message} | {error}
// OPTIONS -> CORS preflight (204)
//
// Flow:
//   1. Verify the Supabase OTP (token_hash + type) and read back the email.
//   2. Look up the most recent non-expired pending_signups row for that email.
//   3. Admin sign in to OWUI, list users, find the one matching the email.
//        - if missing: create a new OWUI user with a random password
//        - if present: rotate the password, then sign in
//   4. Mark the pending_signups row as `consumed` and store the OWUI JWT.
//   5. Return {token, message} to the caller (the /auth/callback page).
//
// Env vars:
//   SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY
//   OWUI_URL                e.g. https://m3llm.cafe
//   OWUI_ADMIN_EMAIL, OWUI_ADMIN_PASSWORD

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SUPABASE_SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
const SUPABASE_ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
const OWUI_URL = (Deno.env.get("OWUI_URL") ?? "https://m3llm.cafe").replace(/\/+$/, "");
const OWUI_ADMIN_EMAIL = Deno.env.get("OWUI_ADMIN_EMAIL") ?? "";
const OWUI_ADMIN_PASSWORD = Deno.env.get("OWUI_ADMIN_PASSWORD") ?? "";

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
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

async function verifySupabaseOtp(
  tokenHash: string,
  type: string,
): Promise<{ email: string; accessToken: string }> {
  const res = await fetch(`${SUPABASE_URL}/auth/v1/verify`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_ANON_KEY,
    },
    body: JSON.stringify({ token_hash: tokenHash, type }),
  });
  if (!res.ok) {
    throw Object.assign(new Error("invalid or expired token"), { status: 401 });
  }
  const data = await res.json() as {
    access_token?: string;
    user?: { email?: string | null };
  };
  const email = data.user?.email;
  if (!email || !data.access_token) {
    throw Object.assign(new Error("invalid or expired token"), { status: 401 });
  }
  return { email, accessToken: data.access_token };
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
  owuiToken: string,
): Promise<void> {
  const url = `${SUPABASE_URL}/rest/v1/pending_signups?id=eq.${encodeURIComponent(id)}`;
  const res = await fetch(url, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_SERVICE_ROLE_KEY,
      "Authorization": `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`,
      "Prefer": "return=minimal",
    },
    body: JSON.stringify({ status: "consumed", owui_token: owuiToken }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`pending_signups update failed (${res.status}): ${text}`);
  }
}

interface OwuiAdminToken { token: string }

async function owuiAdminSignIn(): Promise<string> {
  const res = await fetch(`${OWUI_URL}/api/v1/auths/signin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: OWUI_ADMIN_EMAIL,
      password: OWUI_ADMIN_PASSWORD,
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
  return await res.json() as OwuiUser[];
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

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  if (req.method !== "POST") {
    return jsonResponse({ error: "method not allowed" }, 405);
  }

  if (
    !SUPABASE_URL || !SUPABASE_SERVICE_ROLE_KEY || !SUPABASE_ANON_KEY ||
    !OWUI_ADMIN_EMAIL || !OWUI_ADMIN_PASSWORD
  ) {
    return jsonResponse({ error: "missing configuration" }, 500);
  }

  let payload: { token_hash?: unknown; type?: unknown };
  try {
    payload = await req.json();
  } catch {
    return jsonResponse({ error: "invalid JSON body" }, 400);
  }

  const tokenHash = typeof payload.token_hash === "string" ? payload.token_hash : "";
  const type = typeof payload.type === "string" ? payload.type : "";
  if (!tokenHash || !type) {
    return jsonResponse({ error: "token_hash and type are required" }, 400);
  }

  try {
    // 1. Verify the OTP and recover the email.
    const { email } = await verifySupabaseOtp(tokenHash, type);

    // 2. Find the pending_signups row for this email.
    const row = await fetchPendingSignup(email);
    if (!row) {
      return jsonResponse(
        { error: "pending signup not found or expired" },
        410,
      );
    }

    // 3. Admin sign-in to OWUI, then locate (or create) the user.
    const adminJwt = await owuiAdminSignIn();
    const users = await owuiListUsers(adminJwt);
    const existing = users.find((u) => u.email === email);

    const randomPassword = generateRandomPassword();
    let userJwt: string;
    if (existing) {
      await owuiUpdateUserPassword(adminJwt, existing.id, randomPassword);
      userJwt = await owuiSignInAsUser(email, randomPassword);
    } else {
      const created = await owuiCreateUser(adminJwt, email, randomPassword);
      userJwt = created.token;
    }

    // 4. Persist the consumed row + token.
    await markPendingSignupConsumed(row.id, userJwt);

    // 5. Hand the JWT + the original message back to the callback page.
    return jsonResponse({ token: userJwt, message: row.message }, 200);
  } catch (err) {
    const status = (err as { status?: number })?.status;
    if (status === 401) {
      return jsonResponse({ error: "invalid or expired token" }, 401);
    }
    console.error("exchange-owui-token error:", err);
    const message = err instanceof Error ? err.message : "internal error";
    return jsonResponse({ error: message }, 500);
  }
});
