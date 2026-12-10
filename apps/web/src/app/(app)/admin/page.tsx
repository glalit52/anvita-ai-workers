"use client";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, Ban, Building2, Eye, KeyRound, Loader2, LogOut, Megaphone, Plus, RefreshCw, Search, ShieldCheck, Trash2, UserRound } from "lucide-react";
import { PageContainer } from "@/components/shell/app-shell";
import { EmptyState, PageHeader, Stat } from "@/components/ui/misc";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Table, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { ask, confirm } from "@/components/ui/confirm";
import { Field } from "@/components/settings/field";
import { ApiError, del, get, isLive, patch, post, startSupportSession } from "@/lib/api";

// ─── Shapes returned by /v1/admin/* ───
interface Me { userId: string; email: string; name: string; role: "superadmin" | "support" | "billing" }
interface Overview { tenants: { total: number; byStatus: Record<string, number> }; plans: { plan: string; status: string; n: number }[]; mrr: number; arr: number; signups7d: number; activeTenants7d: number; runs24h: number; failedRuns24h: number; creditsUsed30d: number; jobsDue: number }
interface Balance { creditsTotal: number; creditsUsed: number; creditsRemaining?: number }
interface TenantRow { id: string; name: string; slug: string; plan: string; status: string; region: string; createdAt: string; owner: string | null; members: number; workers: number; runs30d: number; lastActivity: string | null; credits: Balance }
interface Grant { id: string; staffName: string; reason: string; status: string; hours: number; expiresAt: string | null; createdAt: string }
interface TenantDetail {
  id: string; name: string; slug: string; plan: string; status: string; statusReason: string | null; deletionScheduledAt: string | null; region: string; domains: string[]; createdAt: string;
  flags: Record<string, boolean>; notes: string; supportAccess: string; installedPacks: string[];
  subscription: { plan: string; interval: string; status: string; provider: string; currentPeriodEnd: string; trialEndsAt: string | null; cancelAtPeriodEnd: boolean };
  credits: Balance;
  members: { id: string; name: string; email: string; role: string; status: string; lastActiveAt: string | null }[];
  runs30d: Record<string, number>;
  connections: { appId: string; status: string; mode: string }[];
  invoices: { id: string; number: string; kind: string; status: string; total: number; issuedAt: string }[];
  supportGrants: Grant[];
  platformAudit: { id: string; actor: string | null; action: string; target: string; at: string }[];
}
interface UserRow { id: string; name: string; email: string; mfaEnabled: boolean; blocked: boolean; blockedReason: string | null; lastActiveAt: string | null; createdAt: string; activeSessions: number; workspaces: { id: string; name: string; role: string; status: string }[] }
interface Announcement { id: string; title: string; body: string; level: "info" | "warning" | "critical"; startsAt: string; endsAt: string | null; createdBy: string }
interface StaffRow { userId: string; role: string; name: string; email: string; mfaEnabled: boolean; createdAt: string; createdBy: string | null }
interface AuditRow { id: string | number; actorEmail: string | null; action: string; targetWorkspaceId: string | null; target: string; ip: string | null; createdAt: string }

const PLANS = ["starter", "growth", "business", "enterprise"] as const;
const inr = (n: number) => `₹${Math.round(n).toLocaleString("en-IN")}`;
const num = (n: number) => n.toLocaleString("en-IN");
const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—");
const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("en-IN", { dateStyle: "medium" }) : "—");
const statusTone = (s: string) => (s === "active" ? "success" : s === "suspended" ? "warning" : s === "pending_deletion" ? "danger" : "default") as "success" | "warning" | "danger" | "default";
const fail = (e: unknown) => toast.error((e as Error).message);

export default function AdminPage() {
  const live = isLive();
  const [me, setMe] = useState<Me | null | "denied">(null);
  const [tab, setTab] = useState("overview");
  const [tenant, setTenant] = useState<string | null>(null);

  useEffect(() => {
    if (!live) return setMe("denied");
    get<Me>("/admin/me").then(setMe, (e: ApiError) => {
      setMe("denied");
      if (e.code === "mfa_required") toast.error("Platform staff must sign in with 2-step verification. Set it up under Settings → Profile, then sign in again.");
    });
  }, [live]);

  if (me === null) return <PageContainer><p className="text-[13px] text-muted-foreground">Loading…</p></PageContainer>;
  if (me === "denied")
    return (
      <PageContainer>
        <EmptyState icon={<ShieldCheck />} title="Platform console" description={live ? "This area is for Anvita platform staff signed in with 2-step verification." : "The platform console needs Anvita's API."} />
      </PageContainer>
    );

  return (
    <PageContainer>
      <PageHeader eyebrow={<Badge variant="saffron">Anvita staff · {me.role}</Badge>} title="Platform console" description="Clients, plans, usage and support across every workspace. Everything you do here is audited." />
      {tenant ? (
        <TenantView id={tenant} me={me} onBack={() => setTenant(null)} />
      ) : (
        <Tabs value={tab} onValueChange={setTab} className="mt-6">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="tenants">Clients</TabsTrigger>
            <TabsTrigger value="users">Users</TabsTrigger>
            <TabsTrigger value="health">Health</TabsTrigger>
            <TabsTrigger value="announcements">Announcements</TabsTrigger>
            {me.role === "superadmin" && <TabsTrigger value="staff">Staff</TabsTrigger>}
            <TabsTrigger value="audit">Audit</TabsTrigger>
          </TabsList>
          <TabsContent value="overview"><OverviewTab /></TabsContent>
          <TabsContent value="tenants"><TenantsTab me={me} onOpen={setTenant} /></TabsContent>
          <TabsContent value="users"><UsersTab me={me} /></TabsContent>
          <TabsContent value="health"><HealthTab /></TabsContent>
          <TabsContent value="announcements"><AnnouncementsTab me={me} /></TabsContent>
          {me.role === "superadmin" && <TabsContent value="staff"><StaffTab me={me} /></TabsContent>}
          <TabsContent value="audit"><AuditTab /></TabsContent>
        </Tabs>
      )}
    </PageContainer>
  );
}

function useLoad<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const reload = useCallback(() => {
    if (path) return get<T>(path).then(setData, fail);
  }, [path]);
  useEffect(() => void reload(), [reload]);
  return [data, reload] as const;
}

// ─── Overview ───
function OverviewTab() {
  const [o] = useLoad<Overview>("/admin/overview");
  if (!o) return <p className="mt-4 text-[13px] text-muted-foreground">Loading…</p>;
  return (
    <div className="mt-4 grid gap-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Card className="p-4"><Stat label="Clients" value={num(o.tenants.total)} hint={`${o.tenants.byStatus.suspended ?? 0} suspended`} /></Card>
        <Card className="p-4"><Stat label="MRR (before GST)" value={inr(o.mrr)} hint={`ARR ${inr(o.arr)}`} /></Card>
        <Card className="p-4"><Stat label="Active clients · 7 days" value={num(o.activeTenants7d)} hint={`${o.signups7d} new sign-ups`} /></Card>
        <Card className="p-4"><Stat label="Runs · 24 h" value={num(o.runs24h)} hint={`${o.failedRuns24h} failed`} /></Card>
        <Card className="p-4"><Stat label="Credits used · 30 days" value={num(o.creditsUsed30d)} /></Card>
        <Card className="p-4"><Stat label="Jobs due now" value={num(o.jobsDue)} hint={o.jobsDue > 100 ? "Queue is backing up" : "Queue healthy"} /></Card>
      </div>
      <Card className="p-4">
        <p className="text-[13px] font-semibold">Subscriptions by plan</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {o.plans.map((p) => (
            <Badge key={`${p.plan}-${p.status}`} variant="outline">{p.plan} · {p.status}: {p.n}</Badge>
          ))}
        </div>
      </Card>
    </div>
  );
}

// ─── Clients ───
function TenantsTab({ me, onOpen }: { me: Me; onOpen: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [query, setQuery] = useState("/admin/tenants?limit=100");
  const [list, reload] = useLoad<{ data: TenantRow[]; total: number }>(query);
  const [creating, setCreating] = useState(false);
  const search = () => setQuery(`/admin/tenants?limit=100${q ? `&q=${encodeURIComponent(q)}` : ""}${status ? `&status=${status}` : ""}`);
  return (
    <div className="mt-4">
      <form className="flex flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); search(); }}>
        <div className="relative min-w-60 flex-1">
          <Search className="absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input className="pl-8" aria-label="Search clients" placeholder="Name, slug, domain or workspace id" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} className="w-44">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="pending_deletion">Pending deletion</option>
        </Select>
        <Button type="submit" variant="outline">Search</Button>
        {me.role === "superadmin" && <Button type="button" onClick={() => setCreating(true)}><Plus /> New client</Button>}
      </form>
      <Card className="mt-4 overflow-x-auto">
        <Table>
          <THead><TR><TH>Client</TH><TH>Plan</TH><TH>Status</TH><TH>Owner</TH><TH className="text-right">Members</TH><TH className="text-right">Workers</TH><TH className="text-right">Runs · 30d</TH><TH className="text-right">Credits left</TH><TH>Last activity</TH></TR></THead>
          <tbody>
            {list?.data.map((t) => (
              <TR key={t.id} className="cursor-pointer hover:bg-subtle" onClick={() => onOpen(t.id)} data-testid={`tenant-${t.id}`}>
                <TD><p className="font-medium">{t.name}</p><p className="text-[11.5px] text-muted-foreground">{t.id}</p></TD>
                <TD className="capitalize">{t.plan}</TD>
                <TD><Badge variant={statusTone(t.status)}>{t.status.replace("_", " ")}</Badge></TD>
                <TD className="text-[12.5px]">{t.owner ?? "—"}</TD>
                <TD className="text-right tabular-nums">{t.members}</TD>
                <TD className="text-right tabular-nums">{t.workers}</TD>
                <TD className="text-right tabular-nums">{num(t.runs30d)}</TD>
                <TD className="text-right tabular-nums">{num(t.credits.creditsTotal - t.credits.creditsUsed)}</TD>
                <TD className="text-[12.5px]">{t.lastActivity ? day(t.lastActivity) : "—"}</TD>
              </TR>
            ))}
          </tbody>
        </Table>
        {list && list.data.length === 0 && <p className="p-6 text-center text-[13px] text-muted-foreground">No clients match.</p>}
      </Card>
      {list && <p className="mt-2 text-[12px] text-muted-foreground">{list.total} clients</p>}
      <NewTenantDialog open={creating} onClose={() => setCreating(false)} onCreated={(id) => { void reload(); onOpen(id); }} />
    </div>
  );
}

const PACKS = ["finance", "tax", "audit", "compliance", "security", "hr", "sales", "marketing", "healthcare", "legal-ops", "support-it", "leadership"];

function NewTenantDialog({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (id: string) => void }) {
  const [f, setF] = useState({ name: "", ownerName: "", ownerEmail: "", plan: "business", trialDays: "14" });
  const [packs, setPacks] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const submit = async () => {
    setBusy(true);
    try {
      const r = await post<{ id: string; inviteLink: string | null; emailSent: boolean; existingUser: boolean }>("/admin/tenants", { name: f.name, ownerName: f.ownerName, ownerEmail: f.ownerEmail, plan: f.plan, ...(f.trialDays ? { trialDays: Number(f.trialDays) } : {}), packs });
      toast.success(r.existingUser ? `${f.name} created — ${f.ownerEmail} already had an account and is now its owner` : r.emailSent ? `${f.name} created — invite emailed to ${f.ownerEmail}` : `${f.name} created`);
      if (r.inviteLink && !r.emailSent) setLink(r.inviteLink);
      else { onClose(); onCreated(r.id); }
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && (setLink(null), onClose())}>
      <DialogContent className="max-w-lg">
        <DialogTitle>New client workspace</DialogTitle>
        <DialogDescription className="mt-1">The owner gets an invite to set a password. Packs install their AI Employees as drafts.</DialogDescription>
        {link ? (
          <div className="mt-4 grid gap-2">
            <p className="text-[13px]">Email isn&apos;t configured, so send the owner this invite link yourself:</p>
            <Input readOnly value={link} onFocus={(e) => e.currentTarget.select()} aria-label="Invite link" />
            <Button onClick={() => { void navigator.clipboard?.writeText(link); toast.success("Copied"); }}>Copy link</Button>
          </div>
        ) : (
          <div className="mt-4 grid gap-3">
            <Field label="Company / workspace name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} aria-label="Company name" /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Owner name"><Input value={f.ownerName} onChange={(e) => setF({ ...f, ownerName: e.target.value })} aria-label="Owner name" /></Field>
              <Field label="Owner email"><Input type="email" value={f.ownerEmail} onChange={(e) => setF({ ...f, ownerEmail: e.target.value })} aria-label="Owner email" /></Field>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Plan"><Select value={f.plan} onChange={(e) => setF({ ...f, plan: e.target.value })} aria-label="Plan">{PLANS.map((p) => <option key={p} value={p}>{p}</option>)}</Select></Field>
              <Field label="Trial days" hint="Blank = start billing now"><Input inputMode="numeric" value={f.trialDays} onChange={(e) => setF({ ...f, trialDays: e.target.value.replace(/\D/g, "") })} aria-label="Trial days" /></Field>
            </div>
            <Field label="Department packs">
              <div className="flex flex-wrap gap-1.5">
                {PACKS.map((p) => (
                  <button key={p} type="button" onClick={() => setPacks(packs.includes(p) ? packs.filter((x) => x !== p) : [...packs, p])} className={`cursor-pointer rounded-md border px-2 py-0.5 text-[12px] ${packs.includes(p) ? "border-primary bg-primary-soft text-primary-soft-foreground" : "border-border text-muted-foreground"}`} aria-pressed={packs.includes(p)}>
                    {p}
                  </button>
                ))}
              </div>
            </Field>
            <div className="mt-2 flex justify-end gap-2">
              <Button variant="ghost" onClick={onClose}>Cancel</Button>
              <Button disabled={busy || !f.name.trim() || !f.ownerName.trim() || !/^\S+@\S+\.\S+$/.test(f.ownerEmail)} onClick={() => void submit()}>{busy && <Loader2 className="animate-spin" />} Create client</Button>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function TenantView({ id, me, onBack }: { id: string; me: Me; onBack: () => void }) {
  const [t, reload] = useLoad<TenantDetail>(`/admin/tenants/${id}`);
  const [notes, setNotes] = useState<string | null>(null);
  const [flag, setFlag] = useState("");
  if (!t) return <p className="mt-6 text-[13px] text-muted-foreground">Loading…</p>;
  const isSuper = me.role === "superadmin";
  const canBill = me.role !== "support";
  const run = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      toast.success(ok);
      await reload();
    } catch (e) {
      fail(e);
    }
  };
  const reason = (title: string, description?: string, danger = false, confirmLabel = "Continue") => ask({ title, description, danger, confirmLabel, input: { label: "Reason (recorded in both audit logs)", minLength: 3 } });

  const credits = async () => {
    const amount = await ask({ title: `Adjust credits for ${t.name}`, description: "A positive number adds credits; a negative number removes them.", confirmLabel: "Continue", input: { label: "Credits", placeholder: "e.g. 5000 or -2000" } });
    if (!amount || !Number(amount)) return;
    const why = await reason("Why?");
    if (why) await run(() => post(`/admin/tenants/${t.id}/credits`, { credits: Math.trunc(Number(amount)), reason: why }), "Credits adjusted");
  };
  const support = async () => {
    const why = await ask({ title: `Request support access to ${t.name}`, description: t.supportAccess === "always" ? "This workspace has standing consent: access starts immediately, read-only." : "The workspace owner is notified and must approve. Access is read-only and time-boxed.", confirmLabel: "Continue", input: { label: "What are you investigating?", minLength: 10 } });
    if (why) await run(() => post(`/admin/tenants/${t.id}/support-access`, { reason: why, hours: 4 }), t.supportAccess === "always" ? "Access granted for 4 hours" : "Request sent to the owner");
  };
  const openSession = async (g: Grant) => {
    try {
      const s = await post<{ accessToken: string; workspaceId: string; expiresAt: string }>(`/admin/support-grants/${g.id}/session`);
      startSupportSession(s.accessToken, s.workspaceId, { workspaceName: t.name, expiresAt: s.expiresAt });
      window.location.href = "/home";
    } catch (e) {
      fail(e);
    }
  };

  const used = t.credits.creditsUsed, total = t.credits.creditsTotal;
  return (
    <div className="mt-6 grid gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft /> All clients</Button>
        <h2 className="text-lg font-semibold">{t.name}</h2>
        <Badge variant={statusTone(t.status)}>{t.status.replace("_", " ")}</Badge>
        <span className="text-[12px] text-muted-foreground">{t.id} · {t.region} · since {day(t.createdAt)}</span>
      </div>
      {t.status !== "active" && (
        <Card className="border-warning/40 bg-warning-soft p-3 text-[13px]">
          {t.status === "pending_deletion" ? `Deletion scheduled for ${day(t.deletionScheduledAt)}` : "Suspended"}{t.statusReason ? ` — ${t.statusReason}` : ""}. Members can&apos;t use the workspace and runs are held.
        </Card>
      )}
      <div className="flex flex-wrap gap-2">
        {canBill && <Button size="sm" variant="outline" onClick={() => void credits()}>Adjust credits</Button>}
        {canBill && (
          <Select aria-label="Change plan" className="w-40" value="" onChange={async (e) => {
            const plan = e.target.value;
            if (plan && (await confirm({ title: `Move ${t.name} to ${plan}?`, description: plan === "starter" ? "Downgrades now; extra Workers are paused." : "Starts a manually billed period on the new plan." }))) await run(() => patch(`/admin/tenants/${t.id}`, { plan }), `Plan changed to ${plan}`);
          }}>
            <option value="">Change plan…</option>
            {PLANS.filter((p) => p !== t.plan).map((p) => <option key={p} value={p}>{p}</option>)}
          </Select>
        )}
        {canBill && <Button size="sm" variant="outline" onClick={() => void run(() => patch(`/admin/tenants/${t.id}`, { extendTrialDays: 14 }), "Trial extended by 14 days")}>Extend trial 14 days</Button>}
        <Button size="sm" variant="outline" disabled={me.role === "billing" || t.supportAccess === "never"} onClick={() => void support()}><Eye /> Request support access</Button>
        {isSuper && t.status === "active" && (
          <Button size="sm" variant="outline" onClick={async () => { const r = await reason(`Suspend ${t.name}?`, "Members are locked out and runs are held until you reactivate.", true, "Suspend"); if (r) await run(() => post(`/admin/tenants/${t.id}/suspend`, { reason: r }), "Suspended"); }}><Ban /> Suspend</Button>
        )}
        {isSuper && t.status !== "active" && <Button size="sm" onClick={() => void run(() => post(`/admin/tenants/${t.id}/reactivate`), "Reactivated — held runs resumed")}><RefreshCw /> Reactivate</Button>}
        {isSuper && t.status !== "pending_deletion" && (
          <Button size="sm" variant="ghost" className="text-danger" onClick={async () => {
            const typed = await ask({ title: `Delete ${t.name}?`, description: "The workspace is locked now and permanently deleted after 30 days. You can restore it until then.", danger: true, confirmLabel: "Schedule deletion", input: { label: `Type “${t.name}” to confirm`, mustEqual: t.name } });
            if (!typed) return;
            const r = await reason("Why is it being deleted?", undefined, true);
            if (r) await run(() => post(`/admin/tenants/${t.id}/delete`, { reason: r, confirmName: typed }), "Deletion scheduled in 30 days");
          }}><Trash2 /> Delete</Button>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-4">
          <p className="text-[13px] font-semibold">Subscription</p>
          <dl className="mt-2 grid grid-cols-2 gap-y-1 text-[12.5px]">
            <dt className="text-muted-foreground">Plan</dt><dd className="capitalize">{t.subscription.plan} · {t.subscription.interval}</dd>
            <dt className="text-muted-foreground">Status</dt><dd>{t.subscription.status}{t.subscription.cancelAtPeriodEnd ? " (cancels)" : ""}</dd>
            <dt className="text-muted-foreground">Provider</dt><dd>{t.subscription.provider}</dd>
            <dt className="text-muted-foreground">{t.subscription.status === "trialing" ? "Trial ends" : "Renews"}</dt><dd>{day(t.subscription.trialEndsAt ?? t.subscription.currentPeriodEnd)}</dd>
            <dt className="text-muted-foreground">Credits</dt><dd>{num(total - used)} left of {num(total)}</dd>
          </dl>
        </Card>
        <Card className="p-4">
          <p className="text-[13px] font-semibold">Usage · 30 days</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(t.runs30d).map(([k, v]) => <Badge key={k} variant="outline">{k}: {v}</Badge>)}
            {Object.keys(t.runs30d).length === 0 && <span className="text-[12.5px] text-muted-foreground">No runs</span>}
          </div>
          <p className="mt-3 text-[12px] text-muted-foreground">Connections: {t.connections.map((c) => `${c.appId}${c.status === "error" ? " ⚠" : ""}`).join(", ") || "none"}</p>
          <p className="mt-1 text-[12px] text-muted-foreground">Packs: {t.installedPacks.join(", ") || "none"}</p>
        </Card>
        <Card className="p-4">
          <p className="text-[13px] font-semibold">Support access policy</p>
          <p className="mt-1 text-[12.5px] text-muted-foreground">{t.supportAccess === "never" ? "The client doesn't allow support access." : t.supportAccess === "always" ? "Standing consent: read-only access without asking." : "Owner approves each request."}</p>
          <div className="mt-2 grid gap-1.5">
            {t.supportGrants.map((g) => (
              <div key={g.id} className="flex items-center gap-2 text-[12px]">
                <Badge variant={g.status === "active" ? "success" : g.status === "requested" ? "warning" : "default"}>{g.status}</Badge>
                <span className="min-w-0 flex-1 truncate" title={g.reason}>{g.staffName}: {g.reason}</span>
                {g.status === "active" && g.expiresAt && new Date(g.expiresAt) > new Date() && g.staffName === me.name && <Button size="sm" variant="outline" onClick={() => void openSession(g)}>Open</Button>}
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="overflow-x-auto">
        <Table>
          <THead><TR><TH>Member</TH><TH>Role</TH><TH>Status</TH><TH>Last active</TH></TR></THead>
          <tbody>
            {t.members.map((m) => (
              <TR key={m.id}><TD><p className="font-medium">{m.name}</p><p className="text-[11.5px] text-muted-foreground">{m.email}</p></TD><TD>{m.role}</TD><TD>{m.status}</TD><TD className="text-[12.5px]">{when(m.lastActiveAt)}</TD></TR>
            ))}
          </tbody>
        </Table>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <p className="text-[13px] font-semibold">Internal notes</p>
          <Textarea className="mt-2" rows={4} aria-label="Internal notes" value={notes ?? t.notes} onChange={(e) => setNotes(e.target.value)} placeholder="Only Anvita staff see this" />
          <Button size="sm" className="mt-2" disabled={notes === null || notes === t.notes} onClick={() => void run(() => patch(`/admin/tenants/${t.id}`, { notes: notes ?? "" }), "Notes saved").then(() => setNotes(null))}>Save notes</Button>
        </Card>
        <Card className="p-4">
          <p className="text-[13px] font-semibold">Feature flags</p>
          <div className="mt-2 grid gap-2">
            {Object.entries(t.flags).map(([k, v]) => (
              <label key={k} className="flex items-center justify-between text-[12.5px]">
                <code>{k}</code>
                <Switch checked={v} disabled={!isSuper} onCheckedChange={(c) => void run(() => patch(`/admin/tenants/${t.id}`, { flags: { [k]: c } }), `${k} ${c ? "on" : "off"}`)} />
              </label>
            ))}
            {isSuper && (
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); const k = flag.trim().replace(/[^a-z0-9_.-]/gi, "_"); if (k) void run(() => patch(`/admin/tenants/${t.id}`, { flags: { [k]: true } }), `${k} on`).then(() => setFlag("")); }}>
                <Input value={flag} onChange={(e) => setFlag(e.target.value)} placeholder="new_flag_name" aria-label="New flag" />
                <Button size="sm" variant="outline" type="submit">Add</Button>
              </form>
            )}
          </div>
        </Card>
      </div>

      <Card className="p-4">
        <p className="text-[13px] font-semibold">Invoices</p>
        <div className="mt-2 grid gap-1 text-[12.5px]">
          {t.invoices.map((i) => <div key={i.id} className="flex justify-between"><span>{i.number} · {i.kind} · {day(i.issuedAt)}</span><span>{inr(i.total)} · {i.status}</span></div>)}
          {t.invoices.length === 0 && <span className="text-muted-foreground">No invoices</span>}
        </div>
      </Card>

      <Card className="p-4">
        <p className="text-[13px] font-semibold">Staff activity on this client</p>
        <div className="mt-2 grid gap-1 text-[12.5px]">
          {t.platformAudit.map((e) => <div key={e.id} className="flex gap-2"><span className="w-40 shrink-0 text-muted-foreground">{when(e.at)}</span><span className="font-medium">{e.action}</span><span className="truncate text-muted-foreground">{e.actor} · {e.target}</span></div>)}
        </div>
      </Card>
    </div>
  );
}

// ─── Users ───
function UsersTab({ me }: { me: Me }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<UserRow[] | null>(null);
  const search = () => q.trim().length >= 2 && get<{ data: UserRow[] }>(`/admin/users?q=${encodeURIComponent(q.trim())}`).then((r) => setRows(r.data), fail);
  const act = async (u: UserRow, action: "sign-out" | "reset-mfa" | "block" | "unblock", label: string) => {
    const reason = await ask({ title: `${label}: ${u.email}`, danger: action === "block", confirmLabel: label, input: { label: "Reason (audited)", minLength: 3 } });
    if (!reason) return;
    try {
      await post(`/admin/users/${u.id}/${action}`, { reason });
      toast.success(`${label} — done`);
      await search();
    } catch (e) {
      fail(e);
    }
  };
  return (
    <div className="mt-4">
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void search(); }}>
        <Input aria-label="Search users" placeholder="Email, name or user id" value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="submit" variant="outline"><Search /> Find</Button>
      </form>
      <div className="mt-4 grid gap-3">
        {rows?.map((u) => (
          <Card key={u.id} className="p-4" data-testid={`user-${u.id}`}>
            <div className="flex flex-wrap items-start gap-3">
              <UserRound className="mt-0.5 size-5 text-muted-foreground" />
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center gap-2 font-medium">
                  {u.name} <span className="text-[12.5px] font-normal text-muted-foreground">{u.email}</span>
                  {u.blocked && <Badge variant="danger">blocked</Badge>}
                  {u.mfaEnabled && <Badge variant="success">2-step</Badge>}
                </p>
                <p className="text-[12px] text-muted-foreground">Joined {day(u.createdAt)} · last active {when(u.lastActiveAt)} · {u.activeSessions} active sessions{u.blockedReason ? ` · blocked: ${u.blockedReason}` : ""}</p>
                <p className="mt-1 text-[12px]">{u.workspaces.map((w) => `${w.name} (${w.role}${w.status !== "active" ? `, ${w.status}` : ""})`).join(" · ") || "No workspaces"}</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {me.role !== "billing" && <Button size="sm" variant="outline" onClick={() => void act(u, "sign-out", "Sign out everywhere")}><LogOut /> Sign out</Button>}
                {me.role !== "billing" && u.mfaEnabled && <Button size="sm" variant="outline" onClick={() => void act(u, "reset-mfa", "Reset 2-step")}><KeyRound /> Reset 2-step</Button>}
                {me.role === "superadmin" && (u.blocked ? <Button size="sm" variant="outline" onClick={() => void act(u, "unblock", "Unblock")}>Unblock</Button> : <Button size="sm" variant="ghost" className="text-danger" onClick={() => void act(u, "block", "Block")}><Ban /> Block</Button>)}
              </div>
            </div>
          </Card>
        ))}
        {rows?.length === 0 && <p className="text-[13px] text-muted-foreground">No users match.</p>}
      </div>
    </div>
  );
}

// ─── Health ───
function HealthTab() {
  const [h, reload] = useLoad<{ jobs: { type: string; due: number; scheduled: number; running: number; failed_24h: number }[]; failedJobs: { id: string; type: string; error: string | null; at: string }[]; failedRunReasons: { error: string | null; n: number }[]; webhookDeliveries24h: Record<string, number>; connectorErrors: { appId: string; n: number }[] }>("/admin/health");
  if (!h) return <p className="mt-4 text-[13px] text-muted-foreground">Loading…</p>;
  return (
    <div className="mt-4 grid gap-4">
      <div className="flex justify-end"><Button size="sm" variant="ghost" onClick={() => void reload()}><RefreshCw /> Refresh</Button></div>
      <Card className="overflow-x-auto">
        <Table>
          <THead><TR><TH>Job queue</TH><TH className="text-right">Due</TH><TH className="text-right">Scheduled</TH><TH className="text-right">Running</TH><TH className="text-right">Failed · 24h</TH></TR></THead>
          <tbody>{h.jobs.map((j) => <TR key={j.type}><TD><code>{j.type}</code></TD><TD className="text-right">{j.due}</TD><TD className="text-right">{j.scheduled}</TD><TD className="text-right">{j.running}</TD><TD className={`text-right ${j.failed_24h ? "text-danger" : ""}`}>{j.failed_24h}</TD></TR>)}</tbody>
        </Table>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="p-4"><p className="text-[13px] font-semibold">Top run failures · 24h</p>{h.failedRunReasons.map((r, i) => <p key={i} className="mt-1 text-[12.5px]"><span className="font-medium">{r.n}×</span> {r.error ?? "unknown"}</p>)}{h.failedRunReasons.length === 0 && <p className="mt-1 text-[12.5px] text-muted-foreground">None</p>}</Card>
        <Card className="p-4"><p className="text-[13px] font-semibold">Webhook deliveries · 24h</p>{Object.entries(h.webhookDeliveries24h).map(([k, v]) => <p key={k} className="mt-1 text-[12.5px]">{k}: {v}</p>)}{Object.keys(h.webhookDeliveries24h).length === 0 && <p className="mt-1 text-[12.5px] text-muted-foreground">None</p>}</Card>
        <Card className="p-4"><p className="text-[13px] font-semibold">Connections in error</p>{h.connectorErrors.map((c) => <p key={c.appId} className="mt-1 text-[12.5px]">{c.appId}: {c.n}</p>)}{h.connectorErrors.length === 0 && <p className="mt-1 text-[12.5px] text-muted-foreground">None</p>}</Card>
      </div>
      {h.failedJobs.length > 0 && (
        <Card className="p-4"><p className="text-[13px] font-semibold">Recent failed jobs</p>{h.failedJobs.map((j) => <p key={j.id} className="mt-1 text-[12.5px]"><code>{j.type}</code> · {when(j.at)} · <span className="text-muted-foreground">{j.error}</span></p>)}</Card>
      )}
    </div>
  );
}

// ─── Announcements ───
function AnnouncementsTab({ me }: { me: Me }) {
  const [list, reload] = useLoad<{ data: Announcement[] }>("/admin/announcements");
  const [title, setTitle] = useState("");
  const [level, setLevel] = useState<Announcement["level"]>("info");
  const [hours, setHours] = useState("24");
  const create = async () => {
    try {
      await post("/admin/announcements", { title, level, ...(Number(hours) ? { endsAt: new Date(Date.now() + Number(hours) * 3_600_000).toISOString() } : {}) });
      toast.success("Announcement published to every workspace");
      setTitle("");
      await reload();
    } catch (e) {
      fail(e);
    }
  };
  return (
    <div className="mt-4 grid gap-4">
      {me.role === "superadmin" && (
        <Card className="grid gap-3 p-4 md:grid-cols-[1fr_auto_auto_auto] md:items-end">
          <Field label="Message shown at the top of the app"><Input value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Announcement" placeholder="Scheduled maintenance Sunday 02:00–03:00 IST" /></Field>
          <Field label="Level"><Select value={level} onChange={(e) => setLevel(e.target.value as Announcement["level"])} aria-label="Level"><option value="info">Info</option><option value="warning">Warning</option><option value="critical">Critical</option></Select></Field>
          <Field label="Show for (hours)"><Input className="w-24" inputMode="numeric" value={hours} onChange={(e) => setHours(e.target.value.replace(/\D/g, ""))} aria-label="Hours" /></Field>
          <Button disabled={title.trim().length < 3} onClick={() => void create()}><Megaphone /> Publish</Button>
        </Card>
      )}
      {list?.data.map((a) => {
        const liveNow = new Date(a.startsAt) <= new Date() && (!a.endsAt || new Date(a.endsAt) > new Date());
        return (
          <Card key={a.id} className="flex items-center gap-3 p-4">
            <Badge variant={a.level === "critical" ? "danger" : a.level === "warning" ? "warning" : "info"}>{a.level}</Badge>
            <div className="min-w-0 flex-1"><p className="font-medium">{a.title}</p><p className="text-[12px] text-muted-foreground">{liveNow ? "Showing now" : "Not showing"} · until {a.endsAt ? when(a.endsAt) : "removed"} · by {a.createdBy}</p></div>
            {me.role === "superadmin" && <Button size="sm" variant="ghost" aria-label={`Remove ${a.title}`} onClick={() => void del(`/admin/announcements/${a.id}`).then(() => reload(), fail)}><Trash2 /></Button>}
          </Card>
        );
      })}
      {list?.data.length === 0 && <p className="text-[13px] text-muted-foreground">No announcements.</p>}
    </div>
  );
}

// ─── Staff ───
function StaffTab({ me }: { me: Me }) {
  const [list, reload] = useLoad<{ data: StaffRow[] }>("/admin/staff");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("support");
  const add = async () => {
    try {
      await post("/admin/staff", { email, role });
      toast.success(`${email} is now ${role} staff — they need 2-step verification to use the console`);
      setEmail("");
      await reload();
    } catch (e) {
      fail(e);
    }
  };
  return (
    <div className="mt-4 grid gap-4">
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <Field label="Email of an existing Anvita account"><Input value={email} onChange={(e) => setEmail(e.target.value)} aria-label="Staff email" /></Field>
        <Field label="Role"><Select value={role} onChange={(e) => setRole(e.target.value)} aria-label="Staff role"><option value="support">Support — read, support sessions, sign-outs</option><option value="billing">Billing — plans, credits, trials</option><option value="superadmin">Super admin — everything</option></Select></Field>
        <Button disabled={!/^\S+@\S+\.\S+$/.test(email)} onClick={() => void add()}><Plus /> Add staff</Button>
      </Card>
      <Card className="overflow-x-auto">
        <Table>
          <THead><TR><TH>Person</TH><TH>Role</TH><TH>2-step</TH><TH>Added</TH><TH /></TR></THead>
          <tbody>
            {list?.data.map((s) => (
              <TR key={s.userId}>
                <TD><p className="font-medium">{s.name}</p><p className="text-[11.5px] text-muted-foreground">{s.email}</p></TD>
                <TD>{s.role}</TD>
                <TD>{s.mfaEnabled ? <Badge variant="success">on</Badge> : <Badge variant="warning">off</Badge>}</TD>
                <TD className="text-[12.5px]">{day(s.createdAt)}{s.createdBy ? ` · ${s.createdBy}` : ""}</TD>
                <TD className="text-right">{s.userId !== me.userId && <Button size="sm" variant="ghost" aria-label={`Remove ${s.email}`} onClick={async () => { if (await confirm({ title: `Remove ${s.email} from staff?`, danger: true, confirmLabel: "Remove" })) await del(`/admin/staff/${s.userId}`).then(() => reload(), fail); }}><Trash2 /></Button>}</TD>
              </TR>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  );
}

// ─── Audit ───
function AuditTab() {
  const [list] = useLoad<{ data: AuditRow[] }>("/admin/audit?limit=200");
  return (
    <Card className="mt-4 overflow-x-auto">
      <Table>
        <THead><TR><TH>When</TH><TH>Staff</TH><TH>Action</TH><TH>Client</TH><TH>Target</TH></TR></THead>
        <tbody>
          {list?.data.map((e) => (
            <TR key={e.id}><TD className="whitespace-nowrap text-[12.5px]">{when(e.createdAt)}</TD><TD className="text-[12.5px]">{e.actorEmail}</TD><TD><code className="text-[12px]">{e.action}</code></TD><TD className="text-[12px] text-muted-foreground">{e.targetWorkspaceId ?? "—"}</TD><TD className="max-w-80 truncate text-[12.5px]" title={e.target}>{e.target}</TD></TR>
          ))}
        </tbody>
      </Table>
      {list?.data.length === 0 && <p className="p-6 text-center text-[13px] text-muted-foreground"><Building2 className="mx-auto mb-2" />No staff activity yet.</p>}
    </Card>
  );
}
