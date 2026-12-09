import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./helpers.mjs";

test("departments: browse, install guardrails, hire a Worker with its real graph", async (t) => {
  const { page, go, errors } = await open(t);
  await go("/departments");
  await page.getByRole("heading", { name: "Departments" }).waitFor();
  await page.getByRole("link", { name: /Healthcare/ }).first().click();
  await page.waitForURL(/\/departments\/healthcare/);

  await page.getByRole("button", { name: /Install department/ }).click();
  await page.getByRole("button", { name: /Installed/ }).waitFor();
  await go("/settings/policies");
  await page.getByText("Healthcare: Clinical notes need clinician approval").first().waitFor();

  await go("/departments/healthcare");
  await page.getByRole("button", { name: "Hire Clinical Documentation Assistant" }).click();
  await page.waitForURL(/\/workers\/(?!new)/);
  await page.locator(".react-flow__node").first().waitFor({ timeout: 10000 });
  assert.equal(await page.locator(".react-flow__node").count(), 5, "pack template graph is used as-is");

  await go("/departments");
  await page.getByLabel("Search departments").fill("HIPAA");
  await page.getByRole("link", { name: /Healthcare/ }).first().waitFor();
  assert.deepEqual(errors, []);
});
