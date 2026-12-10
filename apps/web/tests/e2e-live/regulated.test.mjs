import { test } from "node:test";
import assert from "node:assert/strict";
import { apiCall, open, signup } from "./helpers.mjs";

test("regulated-data mode: switch it on, redaction is locked on, posture updates", async (t) => {
  const s = await signup();
  const { page, go, errors } = await open(t, s);
  await go("/settings/security");
  const card = page.getByTestId("compliance-mode");
  await card.getByText("Compliance posture").waitFor();
  await card.getByLabel("Regulated-data mode").selectOption("healthcare");
  await page.getByText("Regulated-data mode on").waitFor();
  await card.locator('[data-testid="check-approvals"][data-status="ok"]').waitFor();
  await card.getByLabel("Allow web search").waitFor();
  const off = await apiCall(s, "PATCH", "/workspace/settings", { "security.piiRedaction": false });
  assert.match(off.error.message, /stays on/);
  assert.deepEqual(errors, []);
});
