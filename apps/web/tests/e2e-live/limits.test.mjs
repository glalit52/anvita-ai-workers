import { test } from "node:test";
import assert from "node:assert/strict";
import { apiCall, open, signup } from "./helpers.mjs";

test("spend limits: set in Billing, enforced by the API", async (t) => {
  const s = await signup();
  const { page, go, errors } = await open(t, s);
  await go("/settings/billing");
  await page.getByText("Monthly spend limit (credits)").waitFor();
  await page.getByLabel("Monthly cap").fill("1");
  await page.getByLabel("Ask above").fill("400");
  await page.getByRole("button", { name: "Save budgets" }).click();
  await page.getByText("Spend limits saved").waitFor();
  const limits = await apiCall(s, "GET", "/billing/limits");
  assert.equal(limits.monthlyCap, 1);
  assert.equal(limits.runCap, 400);

  // A cap of 1 credit refuses new tasks (every task needs more than that).
  const r = await apiCall(s, "POST", "/threads", { text: "hello" });
  assert.equal(r.error.code, "spend_cap_reached");

  // The values survive a reload.
  await go("/settings/billing");
  assert.equal(await page.getByLabel("Monthly cap").inputValue(), "1");
  assert.deepEqual(errors, []);
});
