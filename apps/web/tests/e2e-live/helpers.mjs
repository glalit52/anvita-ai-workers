import { chromium } from "playwright";

export const BASE = process.env.BASE_URL ?? "http://localhost:3100";
export const API = process.env.API_URL ?? "http://localhost:4000";

/** Create a fresh workspace through the API (isolates each test). */
export async function signup(name = "Live Tester") {
  const email = `live${Math.random().toString(36).slice(2, 10)}@livetest.in`;
  const res = await fetch(`${API}/v1/auth/signup`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name, email, password: "live-test-password", workspaceName: "Live Co" }) });
  if (!res.ok) throw new Error(`signup failed: ${await res.text()}`);
  const b = await res.json();
  return { email, accessToken: b.accessToken, refreshToken: b.refreshToken, workspaceId: b.workspaceId };
}

export async function apiCall(session, method, path, body) {
  const res = await fetch(`${API}/v1${path}`, { method, headers: { authorization: `Bearer ${session.accessToken}`, ...(body ? { "content-type": "application/json" } : {}) }, body: body ? JSON.stringify(body) : undefined });
  return res.status === 204 ? null : res.json();
}

/** Browser page; with `session` the app starts signed in. */
export async function open(t, session) {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  if (session) {
    const value = JSON.stringify({ accessToken: session.accessToken, refreshToken: session.refreshToken, workspaceId: session.workspaceId });
    // Seed once per context, so sessions the app itself switches to (support sessions) survive reloads.
    await context.addInitScript((v) => {
      if (!sessionStorage.getItem("e2e-seeded")) {
        localStorage.setItem("anvita-session-v1", v);
        sessionStorage.setItem("e2e-seeded", "1");
      }
    }, value);
  }
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message + (process.env.E2E_DEBUG ? ` @ ${page.url()}` : "")));
  t.after(async () => browser.close());
  const go = async (path) => {
    await page.goto(BASE + path, { waitUntil: "networkidle" });
    await page.waitForTimeout(300);
  };
  return { page, go, errors };
}

/** RFC 6238 TOTP for tests (SHA-1, 6 digits, 30 s). */
export async function totp(secret) {
  const { createHmac } = await import("node:crypto");
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = 0, value = 0;
  const bytes = [];
  for (const c of secret.replace(/=+$/, "")) {
    value = (value << 5) | A.indexOf(c);
    bits += 5;
    if (bits >= 8) bytes.push((value >>> (bits -= 8)) & 255);
  }
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const h = createHmac("sha1", Buffer.from(bytes)).update(counter).digest();
  const o = h[h.length - 1] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1000000).padStart(6, "0");
}

/**
 * The platform super admin used by the console tests. Start the API with
 * PLATFORM_ADMIN_EMAILS=e2e-root@livetest-staff.in. The account (with 2-step verification) is created
 * on first use and its secret kept in tests/e2e-live/.staff.json for later runs against the same database.
 */
export const STAFF_EMAIL = "e2e-root@livetest-staff.in";
export async function staffSession() {
  const { readFile, writeFile } = await import("node:fs/promises");
  const file = new URL("./.staff.json", import.meta.url);
  const post = async (path, body, token) => {
    const res = await fetch(`${API}/v1${path}`, { method: "POST", headers: { "content-type": "application/json", ...(token ? { authorization: `Bearer ${token}` } : {}) }, body: JSON.stringify(body) });
    return { status: res.status, body: await res.json() };
  };
  const saved = await readFile(file, "utf8").then(JSON.parse, () => null);
  if (saved) {
    const l = await post("/auth/login", { email: STAFF_EMAIL, password: "live-test-password" });
    for (let i = 0; i < 3; i++) {
      const m = await post("/auth/mfa", { mfaToken: l.body.mfaToken, code: await totp(saved.secret) });
      if (m.status === 200) return { email: STAFF_EMAIL, accessToken: m.body.accessToken, refreshToken: m.body.refreshToken, workspaceId: m.body.workspaces[0]?.id };
      await new Promise((r) => setTimeout(r, 31_000 - (Date.now() % 30_000))); // a used code: wait for the next one
    }
    throw new Error("staff sign-in failed");
  }
  const s = await post("/auth/signup", { name: "E2E Root", email: STAFF_EMAIL, password: "live-test-password", workspaceName: "Anvita Ops" });
  if (s.status !== 201 && s.status !== 200) throw new Error(`staff signup failed (${s.status}) — reset the database or delete the account`);
  const setup = await post("/me/mfa/setup", {}, s.body.accessToken);
  const en = await post("/me/mfa/enable", { code: await totp(setup.body.secret) }, s.body.accessToken);
  await writeFile(file, JSON.stringify({ secret: setup.body.secret }));
  return { email: STAFF_EMAIL, accessToken: en.body.accessToken, refreshToken: en.body.refreshToken, workspaceId: s.body.workspaceId };
}
