// auth-magic-link — accepts {email, message}, persists the pending signup row,
// and triggers a Supabase Auth magic link (OTP) to the user.
//
// POST {email, message} -> {ok: true} | {error}
// OPTIONS -> CORS preflight (204)
//
// Env vars:
//   SUPABASE_URL             e.g. http://supabase-kong:8000
//   SUPABASE_SERVICE_ROLE_KEY (bypasses RLS, used for the DB insert)
//   SUPABASE_ANON_KEY         (used for the /auth/v1/otp call)
//
// The 15-minute `expires_at` is intentionally shorter than the auth-magic-link
// rate-limit window (1h) so a row never outlives the link that created it.

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SUPABASE_SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
const SUPABASE_ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
const AUTH_CALLBACK_URL = "https://m3llm.cafe/auth/callback";

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "https://m3llm.cafe",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization",
  "Access-Control-Max-Age": "86400",
};

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const MAX_MESSAGE_LEN = 2000;
const MAX_EMAIL_LEN = 320;
const ROW_TTL_MINUTES = 15;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...CORS_HEADERS },
  });
}

function badRequest(message: string): Response {
  return jsonResponse({ error: message }, 400);
}

function methodNotAllowed(): Response {
  // HTTP spec: a 405 response MUST include an Allow header listing the valid
  // methods. This also makes the failure mode self-documenting when the
  // function is reached with the wrong verb (e.g. a GET health probe).
  return new Response(JSON.stringify({ error: "method not allowed" }), {
    status: 405,
    headers: {
      "Content-Type": "application/json",
      "Allow": "POST, OPTIONS",
      ...CORS_HEADERS,
    },
  });
}

function serverError(message: string): Response {
  return jsonResponse({ error: message }, 500);
}

async function insertPendingSignup(
  email: string,
  message: string,
): Promise<void> {
  const expiresAt = new Date(Date.now() + ROW_TTL_MINUTES * 60_000).toISOString();
  const res = await fetch(`${SUPABASE_URL}/rest/v1/pending_signups`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_SERVICE_ROLE_KEY,
      "Authorization": `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`,
      "Prefer": "return=minimal",
    },
    body: JSON.stringify({
      email,
      message,
      status: "pending",
      expires_at: expiresAt,
    }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`pending_signups insert failed (${res.status}): ${text}`);
  }
}

async function sendMagicLinkOtp(email: string): Promise<void> {
  // GoTrue reads redirect_to from query params, NOT from the JSON body.
  // OtpParams / MagicLinkParams / SignupParams structs have no redirect_to field,
  // so putting it in the body is silently dropped. The Supabase JS client
  // sends it as a query param automatically; our raw fetch must do the same.
  const url = new URL(`${SUPABASE_URL}/auth/v1/otp`);
  url.searchParams.set("redirect_to", AUTH_CALLBACK_URL);
  const res = await fetch(url.toString(), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "apikey": SUPABASE_ANON_KEY,
    },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Supabase OTP request failed (${res.status}): ${text}`);
  }
}

serve(async (req) => {
  // CORS preflight.
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  if (req.method !== "POST") {
    return methodNotAllowed();
  }

  if (!SUPABASE_URL || !SUPABASE_SERVICE_ROLE_KEY || !SUPABASE_ANON_KEY) {
    return serverError("missing Supabase configuration");
  }

  let payload: { email?: unknown; message?: unknown };
  try {
    payload = await req.json();
  } catch {
    return badRequest("invalid JSON body");
  }

  const emailRaw = typeof payload.email === "string" ? payload.email.trim() : "";
  const messageRaw = typeof payload.message === "string" ? payload.message : "";

  if (!emailRaw) return badRequest("email is required");
  if (emailRaw.length > MAX_EMAIL_LEN) return badRequest("email is too long");
  if (!EMAIL_REGEX.test(emailRaw)) return badRequest("email is not valid");
  if (!messageRaw) return badRequest("message is required");
  if (messageRaw.length > MAX_MESSAGE_LEN) {
    return badRequest(`message exceeds ${MAX_MESSAGE_LEN} characters`);
  }

  try {
    // 1. Persist the pending signup row first. If this fails we never send an
    //    email to the user, so they won't click a link that has nothing to
    //    resolve on the callback.
    await insertPendingSignup(emailRaw, messageRaw);

    // 2. Trigger the Supabase magic-link email.
    await sendMagicLinkOtp(emailRaw);

    return jsonResponse({ ok: true }, 200);
  } catch (err) {
    console.error("auth-magic-link error:", err);
    const message = err instanceof Error ? err.message : "internal error";
    return serverError(message);
  }
});
