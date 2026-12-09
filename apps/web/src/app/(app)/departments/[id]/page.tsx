"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { ArrowLeft, CheckCircle2, Lock, Plug, ShieldCheck, Sparkles, UserPlus } from "lucide-react";
import { PageContainer } from "@/components/shell/app-shell";
import { EmptyState, PageHeader } from "@/components/ui/misc";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AppLogo, AppStack } from "@/components/brand/app-logo";
import { InteractionBadge } from "@/components/workers/meta";
import { workerFromTemplate } from "@/components/workers/factory";
import { confirm } from "@/components/ui/confirm";
import { appById } from "@/lib/mock/apps";
import { packById, packKey } from "@/lib/mock/packs";
import { useApp } from "@/lib/store";

const effectVariant = { allow: "success", approve: "warning", deny: "danger" } as const;

export default function DepartmentPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const pack = packById[id];
  const installed = useApp((s) => s.installedPacks.includes(packKey(id)));
  const install = useApp((s) => s.installDomainPack);
  const uninstall = useApp((s) => s.uninstallDomainPack);
  const addWorker = useApp((s) => s.addWorker);
  const setEvalCases = useApp((s) => s.setEvalCases);
  const owner = useApp((s) => s.profile.name);
  const connections = useApp((s) => s.connections);
  const workers = useApp((s) => s.workers);

  if (!pack) {
    return (
      <PageContainer>
        <EmptyState icon={<Sparkles />} title="Department not found" description="It may have been renamed." action={<Button onClick={() => router.push("/departments")}>All departments</Button>} />
      </PageContainer>
    );
  }

  const apps = [...new Set(pack.templates.flatMap((t) => t.apps))];
  const connected = new Set(connections.filter((c) => c.status !== "error").map((c) => c.appId));

  const hire = (tplId: string) => {
    const t = pack.templates.find((x) => x.id === tplId)!;
    const w = workerFromTemplate(t, owner);
    addWorker(w);
    if (t.evals.length) setEvalCases(w.id, t.evals.map((c, i) => ({ id: `${w.id}-ev${i}`, input: c.input, expected: c.expected, category: c.category ?? "general", score: 0, pass: false, ms: 0 })));
    const missing = t.apps.filter((a) => !connected.has(a) && a !== "sandbox" && a !== "web");
    toast.success(`Hired “${w.name}” as a draft`, { description: missing.length ? `Connect ${missing.map((a) => appById[a]?.name ?? a).join(", ")} before publishing.` : "Run the tests, then publish." });
    router.push(`/workers/${w.id}?template=${t.id}`);
  };

  return (
    <PageContainer>
      <Link href="/departments" className="inline-flex items-center gap-1 text-[13px] text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-3.5" /> Departments
      </Link>
      <div className="mt-3">
        <PageHeader
          eyebrow={
            <span className="inline-flex items-center gap-2">
              <span className="text-lg">{pack.emoji}</span> Department
            </span>
          }
          title={pack.name}
          description={pack.description}
          actions={
            installed ? (
              <Button
                variant="outline"
                onClick={async () => {
                  if (await confirm({ title: `Uninstall ${pack.name}?`, description: "Its guardrail policies and skills are removed. Workers you hired stay.", confirmLabel: "Uninstall", danger: true })) {
                    uninstall(pack.id);
                    toast(`${pack.name} uninstalled`);
                  }
                }}
              >
                <CheckCircle2 /> Installed
              </Button>
            ) : (
              <Button
                onClick={() => {
                  const r = install(pack.id);
                  toast.success(`${pack.name} installed`, { description: `${r.policiesAdded} guardrail policies and ${r.skillsAdded} skills added.` });
                }}
              >
                <ShieldCheck /> Install department
              </Button>
            )
          }
        />
      </div>

      <div className="mt-5 flex flex-wrap gap-1.5">
        {pack.frameworks.map((f) => (
          <Badge key={f} variant="primary">
            <ShieldCheck /> {f}
          </Badge>
        ))}
        {pack.buyers.map((b) => (
          <Badge key={b} variant="outline">
            {b}
          </Badge>
        ))}
      </div>

      <section className="mt-8">
        <h2 className="text-[15px] font-semibold">AI Workers in this department</h2>
        <p className="mt-0.5 text-[13px] text-muted-foreground">Each one is a tested, executable workflow. Hiring creates a draft you can tune in Studio.</p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {pack.templates.map((t) => {
            const hired = workers.some((w) => w.name === t.name);
            return (
              <div key={t.id} className="flex flex-col rounded-2xl border border-border bg-card p-5" data-testid={`tpl-${t.id}`}>
                <div className="flex items-start justify-between gap-3">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-xl text-xl" style={{ background: t.color + "1f" }}>
                    {t.emoji}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {t.evals.length > 0 && <Badge variant="info">{t.evals.length} test cases</Badge>}
                    <InteractionBadge type={t.interaction} />
                  </div>
                </div>
                <p className="mt-3 text-[14.5px] font-semibold">{t.name}</p>
                <p className="mt-1 flex-1 text-[13px] text-muted-foreground">{t.description}</p>
                <p className="mt-3 text-[12px] text-muted-foreground">
                  {t.trigger} · {t.nodes.length} steps
                </p>
                <div className="mt-4 flex items-center justify-between">
                  <AppStack apps={t.apps} size={20} max={5} />
                  <Button size="sm" variant={hired ? "outline" : "default"} onClick={() => hire(t.id)} aria-label={`Hire ${t.name}`}>
                    <UserPlus /> {hired ? "Hire another" : "Hire"}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <section>
          <h2 className="text-[15px] font-semibold">Guardrails</h2>
          <ul className="mt-3 space-y-2">
            {pack.guardrails.map((g) => (
              <li key={g} className="flex gap-2 rounded-xl border border-border bg-card p-3 text-[13px]">
                <Lock className="mt-0.5 size-3.5 shrink-0 text-primary" /> {g}
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h2 className="text-[15px] font-semibold">Apps</h2>
          <ul className="mt-3 space-y-2">
            {apps.map((a) => (
              <li key={a} className="flex items-center justify-between rounded-xl border border-border bg-card p-3 text-[13px]">
                <span className="flex items-center gap-2.5">
                  <AppLogo appId={a} size={22} />
                  <span>
                    <span className="font-medium">{appById[a]?.name ?? a}</span>
                    <span className="block text-[12px] text-muted-foreground">{appById[a]?.description}</span>
                  </span>
                </span>
                {connected.has(a) || a === "sandbox" || a === "web" ? (
                  <Badge variant="success">Connected</Badge>
                ) : (
                  <Link href="/integrations" className="inline-flex items-center gap-1 text-[12.5px] font-medium text-primary hover:underline">
                    <Plug className="size-3.5" /> Connect
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="mt-10">
        <h2 className="text-[15px] font-semibold">Policies installed with this department</h2>
        <div className="mt-3 overflow-x-auto rounded-2xl border border-border bg-card">
          <table className="w-full min-w-[640px] text-left text-[13px]">
            <thead className="text-[12px] text-muted-foreground">
              <tr className="border-b border-border">
                <th className="px-4 py-2.5 font-medium">Policy</th>
                <th className="px-4 py-2.5 font-medium">Applies to</th>
                <th className="px-4 py-2.5 font-medium">When</th>
                <th className="px-4 py-2.5 font-medium">Effect</th>
              </tr>
            </thead>
            <tbody>
              {pack.policies.map((p) => (
                <tr key={p.name} className="border-b border-border last:border-0 align-top">
                  <td className="px-4 py-3">
                    <p className="font-medium">{p.name}</p>
                    <p className="mt-0.5 text-[12px] text-muted-foreground">{p.why}</p>
                  </td>
                  <td className="px-4 py-3 font-mono text-[12px]">{p.appliesTo}</td>
                  <td className="px-4 py-3 font-mono text-[12px]">{p.condition}</td>
                  <td className="px-4 py-3">
                    <Badge variant={effectVariant[p.effect]}>{p.effect}</Badge>
                    {p.approvers && <p className="mt-1 text-[12px] text-muted-foreground">{p.approvers}</p>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {pack.skills.length > 0 && (
        <section className="mt-10">
          <h2 className="text-[15px] font-semibold">Skills</h2>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            {pack.skills.map((s) => (
              <div key={s.name} className="rounded-xl border border-border bg-card p-4">
                <p className="text-[13.5px] font-medium">{s.name}</p>
                <p className="mt-1 text-[12.5px] text-muted-foreground">{s.description}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </PageContainer>
  );
}
