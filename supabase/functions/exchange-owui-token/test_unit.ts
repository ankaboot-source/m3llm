// Unit tests for exchange-owui-token Edge Function.
//
// Covers the two behavior contracts added/changed by issue #235 (Facebook SSO):
//   TC-FB-005 — no pending_signups row → 200 + default message, no consumption.
//   TC-ML-001 — row present → 200 + row.message, markPendingSignupConsumed called.
//
// Run:  DENO_TESTING=1 deno test --allow-env supabase/functions/exchange-owui-token/test_unit.ts
//
// The DENO_TESTING=1 env var is read by index.ts to skip the `serve()` call so
// the module can be imported as a pure handler without binding a port.

import { assert, assertEquals, assertStringIncludes } from "jsr:@std/assert@1";

// --- Test environment setup -------------------------------------------------

const ENV = {
  SUPABASE_URL: "https://db.test.local",
  SUPABASE_SERVICE_ROLE_KEY: "svc-test-key",
  SUPABASE_ANON_KEY: "anon-test-key",
  OWUI_URL: "https://owui.test.local",
  DENO_TESTING: "1",
};

// Apply env BEFORE importing the handler so module-scope reads pick them up.
for (const [k, v] of Object.entries(ENV)) Deno.env.set(k, v);

const { handler } = await import("./index.ts");

// --- Fetch mock infrastructure ----------------------------------------------

/**
 * Routes a mocked fetch call to a handler keyed by URL substring. Each handler
 * returns a { status, body } pair. Captures calls so tests can assert which
 * endpoints were hit (and which were NOT).
 */
type FetchHandler = { status: number; body: unknown };
type RouteHandler = (url: string, init?: RequestInit) => FetchHandler;
type RouteMap = Map<string, RouteHandler>;

const calls: { url: string; method: string }[] = [];
let routes: RouteMap = new Map();

function installFetchMock() {
  const realFetch = globalThis.fetch;
  globalThis.fetch = ((input: string | URL | Request, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
    const method = (init?.method ?? (typeof input !== "string" && !(input instanceof URL) ? input.method : "GET")).toUpperCase();
    calls.push({ url, method });
    for (const [pattern, fn] of routes) {
      if (url.includes(pattern)) {
        const { status, body } = fn(url, init);
        return Promise.resolve(
          new Response(JSON.stringify(body), {
            status,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
    }
    // Unrouted call → fail loudly so tests notice missing mocks.
    return Promise.resolve(
      new Response(JSON.stringify({ error: `no mock for ${url}` }), { status: 599 }),
    );
  }) as typeof globalThis.fetch;
  return () => {
    globalThis.fetch = realFetch;
  };
}

function resetCalls() {
  calls.length = 0;
}

function setRoutes(next: RouteMap) {
  routes = next;
}

/** Assert that a fetch call to a URL containing `pattern` was made. */
function assertCalled(pattern: string) {
  const hit = calls.some((c) => c.url.includes(pattern));
  assert(hit, `expected fetch to be called with URL containing "${pattern}". Calls: ${JSON.stringify(calls)}`);
}

/** Assert that NO fetch call to a URL containing `pattern` was made. */
function assertNotCalled(pattern: string) {
  const hit = calls.some((c) => c.url.includes(pattern));
  assert(!hit, `expected fetch NOT to be called with URL containing "${pattern}". Calls: ${JSON.stringify(calls)}`);
}

// --- Shared route builders --------------------------------------------------

/** GoTrue /auth/v1/user → returns the user's email. */
function userRoute(email: string): RouteHandler {
  return () => ({ status: 200, body: { email } });
}

/** Supabase vault RPC get_vault_secret → returns OWUI admin creds. */
function vaultRoute(email = "admin@test.local", password = "admin-pw"): RouteHandler {
  return (url) => {
    // get_vault_secret is a POST to /rest/v1/rpc/get_vault_secret; the secret
    // name is in the JSON body. We return the matching value.
    return { status: 200, body: url.includes("get_vault_secret") ? password : email };
  };
}

/** OWUI admin signin → returns an admin JWT. */
function owuiAdminSigninRoute(): RouteHandler {
  return () => ({ status: 200, body: { token: "admin-jwt-test" } });
}

/** OWUI list users → returns a users array (empty = new user). */
function owuiListUsersRoute(users: { id: string; email: string }[] = []): RouteHandler {
  return () => ({ status: 200, body: { users, total: users.length } });
}

/** OWUI create user → returns a user JWT (new-user path). */
function owuiCreateUserRoute(): RouteHandler {
  return () => ({ status: 200, body: { token: "user-jwt-new" } });
}

/** OWUI update password → 200 no body (existing-user path). */
function owuiUpdatePasswordRoute(): RouteHandler {
  return () => ({ status: 200, body: {} });
}

/** OWUI user signin → returns a user JWT (existing-user path). */
function owuiUserSigninRoute(): RouteHandler {
  return () => ({ status: 200, body: { token: "user-jwt-existing" } });
}

/** pending_signups lookup → returns the given rows (empty = no row). */
function pendingSignupsRoute(rows: unknown[]): RouteHandler {
  return () => ({ status: 200, body: rows });
}

/** pending_signups PATCH (markPendingSignupConsumed) → 200 no body. */
function pendingSignupConsumeRoute(): RouteHandler {
  return () => ({ status: 200, body: {} });
}

// --- Test cases -------------------------------------------------------------

Deno.test("TC-FB-005: no pending_signups row → 200 + default message, no consumption", async () => {
  const restore = installFetchMock();
  resetCalls();
  try {
    setRoutes(new Map([
      ["/auth/v1/user", userRoute("fb-user@test.local")],
      ["/rest/v1/pending_signups", pendingSignupsRoute([])], // empty → no row
      ["/rpc/get_vault_secret", vaultRoute()],
      ["/api/v1/auths/signin", owuiAdminSigninRoute()],
      ["/api/v1/users/", owuiListUsersRoute([])], // no existing OWUI user
      ["/api/v1/auths/add", owuiCreateUserRoute()],
    ]));

    const res = await handler(
      new Request("https://edge.test/functions/v1/exchange-owui-token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: "valid-fb-token" }),
      }),
    );

    assertEquals(res.status, 200, "expected 200 for Facebook SSO (no pending row)");
    const body = await res.json();
    assertEquals(body.token, "user-jwt-new", "expected a user JWT in the response");
    assertEquals(
      body.message,
      "Connecté. Pose ta question à m3llm.",
      "expected the default French welcome message when no pending_signups row",
    );

    // The pending_signups PATCH (markPendingSignupConsumed) must NOT be called.
    // The only pending_signups call should be the GET lookup (which also uses
    // status=eq.pending as a filter param, so we check the HTTP method, not the
    // URL substring).
    const patchCalls = calls.filter((c) => c.url.includes("/rest/v1/pending_signups") && c.method === "PATCH");
    assertEquals(patchCalls.length, 0, "markPendingSignupConsumed must NOT be called when no row exists");

    // Sanity: the GET lookup WAS called.
    const getCalls = calls.filter((c) => c.url.includes("/rest/v1/pending_signups") && c.method === "GET");
    assertEquals(getCalls.length, 1, "fetchPendingSignup GET must be called once");
  } finally {
    restore();
  }
});

Deno.test("TC-ML-001: pending_signups row present → 200 + row.message, markPendingSignupConsumed called", async () => {
  const restore = installFetchMock();
  resetCalls();
  try {
    const row = {
      id: "row-uuid-123",
      email: "magic-link@test.local",
      message: "Quelle est la recette du couscous ?",
      status: "pending",
      expires_at: new Date(Date.now() + 600_000).toISOString(),
    };
    setRoutes(new Map([
      ["/auth/v1/user", userRoute(row.email)],
      ["/rest/v1/pending_signups", (url: string, init?: RequestInit) => {
        // GET → return the row; PATCH → consume it.
        if (init?.method === "PATCH") return pendingSignupConsumeRoute()(url, init);
        return pendingSignupsRoute([row])(url, init);
      }],
      ["/rpc/get_vault_secret", vaultRoute()],
      ["/api/v1/auths/signin", (url: string, init?: RequestInit) => {
        // Disambiguate admin vs user signin by the email in the JSON body.
        // Admin uses the vault email; user uses the row email.
        const body = init?.body ? JSON.parse(init.body as string) : {};
        const isAdmin = body.email === "admin@test.local";
        return { status: 200, body: { token: isAdmin ? "admin-jwt-test" : "user-jwt-existing" } };
      }],
      ["/api/v1/users/", owuiListUsersRoute([{ id: "owui-user-1", email: row.email }])], // existing user
      ["/api/v1/users/owui-user-1/update", owuiUpdatePasswordRoute()],
    ]));

    const res = await handler(
      new Request("https://edge.test/functions/v1/exchange-owui-token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: "valid-ml-token" }),
      }),
    );

    assertEquals(res.status, 200, "expected 200 for magic-link flow (row present)");
    const body = await res.json();
    assertEquals(body.token, "user-jwt-existing", "expected the existing-user JWT");
    assertEquals(
      body.message,
      row.message,
      "expected the pending_signups row.message (pre-typed user message), not the default",
    );

    // markPendingSignupConsumed MUST be called (PATCH on pending_signups).
    const patchCalls = calls.filter((c) => c.url.includes("/rest/v1/pending_signups") && c.method === "PATCH");
    assertEquals(patchCalls.length, 1, "markPendingSignupConsumed must be called once when a row exists");
    assertStringIncludes(
      patchCalls[0].url,
      "id=eq.row-uuid-123",
      "PATCH must target the specific row id",
    );
    assertStringIncludes(
      patchCalls[0].url,
      "status=eq.pending",
      "PATCH must filter by status=pending (concurrency guard)",
    );
  } finally {
    restore();
  }
});

Deno.test("TC-EDGE: invalid access_token → 401", async () => {
  const restore = installFetchMock();
  resetCalls();
  try {
    setRoutes(new Map([
      ["/auth/v1/user", () => ({ status: 401, body: { error: "invalid_token" } })],
    ]));

    const res = await handler(
      new Request("https://edge.test/functions/v1/exchange-owui-token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_token: "expired-token" }),
      }),
    );

    assertEquals(res.status, 401, "expected 401 for an invalid/expired access token");
    const body = await res.json();
    assertStringIncludes(body.error, "invalid or expired", "expected the 401 error message");
  } finally {
    restore();
  }
});

Deno.test("TC-EDGE: missing access_token → 400", async () => {
  const restore = installFetchMock();
  resetCalls();
  try {
    const res = await handler(
      new Request("https://edge.test/functions/v1/exchange-owui-token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      }),
    );
    assertEquals(res.status, 400, "expected 400 when access_token is missing");
    const body = await res.json();
    assertStringIncludes(body.error, "access_token is required", "expected the missing-token error message");
  } finally {
    restore();
  }
});

Deno.test("TC-EDGE: OPTIONS preflight → 204", async () => {
  const res = await handler(new Request("https://edge.test/functions/v1/exchange-owui-token", { method: "OPTIONS" }));
  assertEquals(res.status, 204, "expected 204 for CORS preflight");
});

Deno.test("TC-EDGE: non-POST method → 405", async () => {
  const res = await handler(new Request("https://edge.test/functions/v1/exchange-owui-token", { method: "GET" }));
  assertEquals(res.status, 405, "expected 405 for non-POST methods");
  const body = await res.json();
  assertStringIncludes(body.error, "method not allowed", "expected the method-not-allowed error message");
});