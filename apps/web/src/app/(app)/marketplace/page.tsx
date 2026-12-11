"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { Check, Download, Loader2, Trash2 } from "lucide-react";
import { PageContainer } from "@/components/shell/app-shell";
import { PageHeader } from "@/components/ui/misc";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { confirm } from "@/components/ui/confirm";
import { AppStack } from "@/components/brand/app-logo";
import { get, isLive, post } from "@/lib/api";
import { load } from "@/lib/backend";
import { cn } from "@/lib/utils";

interface Employee { id: string; name: string; emoji: string; description: string; apps: string[]; interaction: string }
interface Pack { id: string; name: string; emoji: string; description: string; notes: string | null; installed: boolean; employees: Employee[]; knowledge: string[]; policies: string[] }

/** Shown in demo mode (no API): the same departments, without installing. */
const DEMO: Pack[] = [
  ["finance", "Finance & Accounting", "📒", "Accounts payable, bank reconciliation, receivables, month-end close, expense audit and vendor onboarding.", ["Accounts Payable Clerk", "Bank Reconciliation Analyst", "Receivables & Cash Forecast", "Month-End Close Coordinator", "Expense Claim Auditor", "Vendor Onboarding & KYC"]],
  ["tax", "India Tax (GST, TDS, ITR)", "🏛️", "GSTR-2B reconciliation, TDS computation and challans, the statutory calendar and ITR preparation.", ["GST Reconciliation Specialist", "TDS Compliance Officer", "Statutory Compliance Calendar", "Income Tax Return Prep"]],
  ["audit", "Internal Audit", "🔎", "Journal entry testing with Benford analysis, statistical sampling and vendor master reviews.", ["Internal Auditor — Journal Entries", "Controls Testing (IFC / SOX)", "Vendor Master Audit"]],
  ["compliance", "Risk & Compliance", "⚖️", "DPDP privacy requests, policy attestations, regulatory watch and third-party risk.", ["Privacy Requests Officer (DPDP)", "Policy Attestation Tracker", "Regulatory Change Monitor", "Third-Party Risk Assessor"]],
  ["security", "Cyber Security", "🛡️", "Vulnerability triage, phishing response, access reviews, questionnaires and incident coordination.", ["Vulnerability Triage Analyst", "Phishing Response Analyst", "Quarterly Access Review", "Security Questionnaire Responder", "Incident Response Coordinator"]],
  ["hr", "HR & People", "🧑‍🤝‍🧑", "Onboarding, offboarding, payroll pre-checks, the HR helpdesk and recruiting.", ["Employee Offboarding", "Payroll Pre-check", "HR Policy Helpdesk", "Interview Scheduler"]],
  ["sales", "Sales", "🤝", "Lead research, deal desk approvals, call notes to CRM, CRM hygiene and renewals.", ["Deal Desk & Discount Approvals", "Sales Call Notes to CRM", "CRM Hygiene Agent", "Renewals & Expansion Agent"]],
  ["marketing", "Marketing", "📣", "Performance analysis, on-brand content, SEO briefs and competitor watch.", ["Marketing Performance Analyst", "Content Studio", "SEO Brief Writer", "Competitor Watch"]],
  ["healthcare", "Healthcare Administration", "🏥", "Appointments with emergency routing, pre-auth and claims, coding review and discharge drafts — admin only.", ["Patient Appointment Coordinator", "Insurance Pre-Auth & Claims Assistant", "Medical Coding Reviewer", "Discharge Summary Drafter"]],
  ["legal-ops", "Legal & Procurement", "📜", "Contract review against your playbook and purchase request approvals.", ["Contract Review Assistant", "Purchase Request Approver"]],
  ["support-it", "Customer Support & IT", "🎧", "Customer support, ticket triage and the IT helpdesk.", ["Customer Support Agent", "Ticket Triage", "IT Helpdesk"]],
  ["leadership", "Leadership", "☀️", "Morning briefing, weekly business report and standups.", ["Founder's Morning Briefing", "Weekly Business Report"]],
].map(([id, name, emoji, description, names]) => ({ id: id as string, name: name as string, emoji: emoji as string, description: description as string, notes: null, installed: false, knowledge: [], policies: [], employees: (names as string[]).map((n) => ({ id: n, name: n, emoji: "", description: "", apps: [], interaction: "" })) }));

export default function MarketplacePage() {
  const live = isLive();
  const [packs, setPacks] = useState<Pack[] | null>(live ? null : DEMO);
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const reload = () => get<{ data: Pack[] }>("/packs").then((r) => setPacks(r.data), () => setPacks([]));
  useEffect(() => {
    if (live) void reload();
  }, [live]);

  const act = async (p: Pack, action: "install" | "uninstall") => {
    if (!live) return toast("Installing packs is available when Anvita is connected to its API");
    if (action === "uninstall" && !(await confirm({ title: `Uninstall ${p.name}?`, description: "Draft Workers that were never published, untouched starter knowledge and the pack's policies are removed. Published Workers stay.", confirmLabel: "Uninstall", danger: true }))) return;
    setBusy(p.id);
    try {
      const r = await post<{ workers: number; knowledge?: number; documents?: number; policies: number; keptWorkers?: number }>(`/packs/${p.id}/${action}`);
      if (action === "install") toast.success(`${p.name} installed — ${r.workers} AI Employees added as drafts${r.knowledge ? `, ${r.knowledge} knowledge bases` : ""}${r.policies ? `, ${r.policies} policies` : ""}`);
      else toast(`${p.name} uninstalled — ${r.workers} drafts removed${r.keptWorkers ? `, ${r.keptWorkers} in use kept` : ""}`);
      await Promise.all([reload(), load.workers(), load.workspace(), load.knowledge(), load.policies()]);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <PageContainer>
      <PageHeader title="Marketplace" description="Install a whole department of AI Employees: ready-made Workers, the knowledge they use and their guardrails. Edit everything after installing." />
      {packs === null && <p className="mt-6 text-[13px] text-muted-foreground">Loading…</p>}
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        {packs?.map((p) => (
          <Card key={p.id} className={cn("flex flex-col p-5", p.installed && "border-primary/40")} data-testid={`pack-${p.id}`}>
            <div className="flex items-start gap-3">
              <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-subtle text-2xl">{p.emoji}</span>
              <div className="min-w-0 flex-1">
                <p className="flex items-center gap-2 text-[15px] font-semibold">
                  {p.name}
                  {p.installed && (
                    <Badge variant="success">
                      <Check /> Installed
                    </Badge>
                  )}
                </p>
                <p className="mt-0.5 text-[13px] text-muted-foreground">{p.description}</p>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-1.5">
              {p.employees.slice(0, open === p.id ? undefined : 4).map((e) => (
                <Badge key={e.id} variant="outline" title={e.description}>
                  {e.emoji} {e.name}
                </Badge>
              ))}
              {p.employees.length > 4 && open !== p.id && (
                <button type="button" className="cursor-pointer text-[12px] text-primary hover:underline" onClick={() => setOpen(p.id)}>
                  +{p.employees.length - 4} more
                </button>
              )}
            </div>
            {open === p.id && live && (
              <div className="mt-3 grid gap-2 border-t border-border pt-3">
                {p.employees.map((e) => (
                  <div key={e.id} className="flex items-start gap-2 text-[12.5px]">
                    <span>{e.emoji}</span>
                    <div className="min-w-0 flex-1">
                      <p className="font-medium">{e.name}</p>
                      <p className="text-muted-foreground">{e.description}</p>
                    </div>
                    <AppStack apps={e.apps} size={16} />
                  </div>
                ))}
                {(p.knowledge.length > 0 || p.policies.length > 0) && (
                  <p className="text-[12px] text-muted-foreground">
                    {p.knowledge.length > 0 && <>Knowledge: {p.knowledge.join(", ")}. </>}
                    {p.policies.length > 0 && <>Policies: {p.policies.join(", ")}.</>}
                  </p>
                )}
              </div>
            )}
            {p.notes && <p className="mt-3 rounded-lg bg-subtle px-3 py-2 text-[12px] text-muted-foreground">{p.notes}</p>}
            <div className="mt-auto flex items-center justify-between gap-2 pt-4">
              <button type="button" className="cursor-pointer text-[12.5px] text-muted-foreground hover:text-foreground" onClick={() => setOpen(open === p.id ? null : p.id)}>
                {open === p.id ? "Hide details" : `${p.employees.length} AI Employees · details`}
              </button>
              <div className="flex gap-2">
                {p.installed && (
                  <>
                    <Button size="sm" variant="ghost" asChild>
                      <Link href="/workers">Open Workers</Link>
                    </Button>
                    <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void act(p, "uninstall")} aria-label={`Uninstall ${p.name}`}>
                      <Trash2 />
                    </Button>
                  </>
                )}
                {!p.installed && (
                  <Button size="sm" disabled={busy !== null} onClick={() => void act(p, "install")}>
                    {busy === p.id ? <Loader2 className="animate-spin" /> : <Download />} Install
                  </Button>
                )}
              </div>
            </div>
          </Card>
        ))}
      </div>
    </PageContainer>
  );
}
