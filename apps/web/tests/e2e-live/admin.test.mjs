import { test } from "node:test";
import assert from "node:assert/strict";
import { apiCall, open, signup, staffSession } from "./helpers.mjs";

test("platform console: staff manage a client; the owner approves read-only support access", async (t) => {
  const client = await signup("Client Owner");
  await apiCall(client, "POST", "/threads", { title: "GST mismatch question" });
  const staff = await staffSession();

  // Tenants never see the console.
  const tenant = await open(t, client);
  await tenant.go("/admin");
  await tenant.page.getByText("This area is for Anvita platform staff").waitFor();
  assert.equal(await tenant.page.getByRole("link", { name: "Platform console" }).count(), 0);

  const { page, go, errors } = await open(t, staff);
  await go("/admin");
  await page.getByRole("heading", { name: "Platform console" }).waitFor();
  await page.getByText("MRR (before GST)").waitFor();
  await page.getByRole("link", { name: "Platform console" }).waitFor();

  // Find the client and open it.
  await page.getByRole("tab", { name: "Clients" }).click();
  await page.getByLabel("Search clients", { exact: true }).fill(client.workspaceId);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByTestId(`tenant-${client.workspaceId}`).click();
  await page.getByText("Support access policy").waitFor();

  // Credits.
  await page.getByRole("button", { name: "Adjust credits" }).click();
  await page.getByLabel("Credits", { exact: true }).fill("2500");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Reason (recorded in both audit logs)", { exact: true }).fill("Goodwill for the outage");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByText("Credits adjusted").waitFor();

  // Suspend: the client is locked out; reactivate.
  await page.getByRole("button", { name: "Suspend" }).click();
  await page.getByLabel("Reason (recorded in both audit logs)", { exact: true }).fill("Unpaid invoices");
  await page.getByRole("button", { name: "Suspend" }).last().click();
  await page.getByText(/Members can.t use the workspace/).waitFor();
  assert.equal((await apiCall(client, "GET", "/threads")).error.code, "workspace_suspended");
  await page.getByRole("button", { name: "Reactivate" }).click();
  await page.getByText(/Reactivated/).waitFor();

  // Ask for support access; the owner approves in Settings → Security.
  await page.getByRole("button", { name: "Request support access" }).click();
  await page.getByLabel("What are you investigating?", { exact: true }).fill("Client reports a GST mismatch in their thread");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByText("Request sent to the owner").waitFor();

  await tenant.go("/settings/security");
  const card = tenant.page.getByTestId("support-access");
  await card.getByText("Client reports a GST mismatch").waitFor();
  await card.getByRole("button", { name: "Approve" }).click();
  await tenant.page.getByText(/has read-only access for 4 h/).waitFor();

  // Staff open the read-only session and see the client's data.
  await page.reload({ waitUntil: "networkidle" });
  await page.getByRole("tab", { name: "Clients" }).click();
  await page.getByLabel("Search clients", { exact: true }).fill(client.workspaceId);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByTestId(`tenant-${client.workspaceId}`).click();
  await page.getByRole("button", { name: "Open" }).click();
  await page.getByTestId("support-banner").waitFor({ timeout: 15000 });
  await go("/chat");
  await page.getByText("GST mismatch question").first().waitFor();
  await page.getByRole("button", { name: "End support session" }).click();
  await page.getByRole("heading", { name: "Platform console" }).waitFor();

  // The owner sees it all in the audit log.
  const audit = (await apiCall(client, "GET", "/audit")).data.map((e) => e.action);
  for (const a of ["billing.credits_adjusted", "workspace.suspended", "workspace.reactivated", "support.access_requested", "support.access_approved", "support.session_started"]) assert.ok(audit.includes(a), a);

  // Announcements reach every workspace.
  await page.getByRole("tab", { name: "Announcements" }).click();
  const title = `Maintenance window ${Date.now()}`;
  await page.getByLabel("Announcement", { exact: true }).fill(title);
  await page.getByRole("button", { name: "Publish" }).click();
  await page.getByText("Announcement published").waitFor();
  await tenant.go("/home");
  await tenant.page.getByText(title).waitFor();
  await page.getByRole("button", { name: `Remove ${title}` }).click();

  assert.deepEqual(errors, []);
  assert.deepEqual(tenant.errors, []);
});
