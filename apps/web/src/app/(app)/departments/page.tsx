"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { CheckCircle2, Search, ShieldCheck } from "lucide-react";
import { PageContainer } from "@/components/shell/app-shell";
import { PageHeader } from "@/components/ui/misc";
import { Badge } from "@/components/ui/badge";
import { AppStack } from "@/components/brand/app-logo";
import { packKey, packs } from "@/lib/mock/packs";
import { useApp } from "@/lib/store";

export default function DepartmentsPage() {
  const installed = useApp((s) => s.installedPacks);
  const [q, setQ] = useState("");
  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    if (!t) return packs;
    return packs.filter((p) => [p.name, p.tagline, p.description, ...p.buyers, ...p.frameworks, ...p.templates.map((x) => x.name)].some((s) => s.toLowerCase().includes(t)));
  }, [q]);
  const workers = packs.reduce((n, p) => n + p.templates.length, 0);

  return (
    <PageContainer>
      <PageHeader
        eyebrow="Hire a department"
        title="Departments"
        description={`${packs.length} ready-to-hire teams of AI Workers — ${workers} Workers with the connectors, guardrails, skills and test cases each function needs. Install a department to add its guardrails, then hire the Workers you want.`}
      />
      <div className="relative mt-6 max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search departments, Workers or frameworks (GST, HIPAA, SOC 2…)"
          aria-label="Search departments"
          className="h-10 w-full rounded-xl border border-border bg-card pl-9 pr-3 text-[13.5px] outline-none focus:border-primary/40"
        />
      </div>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {shown.map((p) => {
          const isInstalled = installed.includes(packKey(p.id));
          const apps = [...new Set(p.templates.flatMap((t) => t.apps))];
          return (
            <Link key={p.id} href={`/departments/${p.id}`} className="group flex flex-col rounded-2xl border border-border bg-card p-5 transition-all hover:border-primary/30 hover:shadow-soft">
              <div className="flex items-start justify-between">
                <span className="flex size-11 items-center justify-center rounded-xl text-2xl" style={{ background: p.color + "1f" }}>
                  {p.emoji}
                </span>
                {isInstalled ? (
                  <Badge variant="success">
                    <CheckCircle2 /> Installed
                  </Badge>
                ) : (
                  <Badge variant="outline">{p.templates.length} Workers</Badge>
                )}
              </div>
              <p className="mt-3 text-[15px] font-semibold">{p.name}</p>
              <p className="mt-1 flex-1 text-[13px] text-muted-foreground">{p.tagline}</p>
              <div className="mt-3 flex flex-wrap gap-1">
                {p.frameworks.slice(0, 3).map((f) => (
                  <Badge key={f} variant="default">
                    <ShieldCheck /> {f}
                  </Badge>
                ))}
              </div>
              <div className="mt-4 flex items-center justify-between">
                <AppStack apps={apps} size={20} max={5} />
                <span className="text-[12px] text-muted-foreground">{p.buyers.slice(0, 2).join(" · ")}</span>
              </div>
            </Link>
          );
        })}
      </div>
      {!shown.length && <p className="mt-10 text-center text-[13px] text-muted-foreground">No department matches “{q}”.</p>}
    </PageContainer>
  );
}
