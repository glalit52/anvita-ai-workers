import { test } from "node:test";
import assert from "node:assert/strict";
import { apiCall, open, signup } from "./helpers.mjs";

test("marketplace: install a department pack, find its AI Employees, uninstall", async (t) => {
  const s = await signup();
  const { page, go, errors } = await open(t, s);
  await go("/marketplace");
  const pack = page.getByTestId("pack-security");
  await pack.getByText("Cyber Security").waitFor();
  await pack.getByRole("button", { name: /details/ }).click();
  await pack.getByText("Vulnerability Triage Analyst").first().waitFor();
  await pack.getByRole("button", { name: "Install" }).click();
  await page.getByText(/Cyber Security installed — 5 AI Employees/).waitFor({ timeout: 15000 });
  await pack.getByText("Installed").waitFor();

  // The Workers page lists them, and the template grid filters by department.
  await go("/workers");
  await page.getByText("Phishing Response Analyst").first().waitFor();
  await page.getByRole("button", { name: /^Templates/ }).click();
  await page.getByRole("button", { name: /^Healthcare \d+/ }).click();
  await page.getByText("Patient Appointment Coordinator").waitFor();
  assert.equal(await page.getByText("Customer Support Agent").count(), 0);
  await page.getByLabel("Search templates").fill("GSTR");
  await page.getByRole("button", { name: /^All/ }).click();
  await page.getByText("GST Reconciliation Specialist").waitFor();

  await go("/marketplace");
  await page.getByRole("button", { name: "Uninstall Cyber Security" }).click();
  await page.getByRole("button", { name: "Uninstall", exact: true }).click();
  await page.getByText(/Cyber Security uninstalled — 5 drafts removed/).waitFor();
  const workers = await apiCall(s, "GET", "/workers");
  assert.equal(workers.data.filter((w) => w.name === "Phishing Response Analyst").length, 0);
  assert.deepEqual(errors, []);
});
