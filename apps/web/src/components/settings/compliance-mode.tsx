"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { CircleCheck, CircleDashed, Info, ShieldAlert } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { SettingRow } from "@/components/settings-section";
import { get, patch } from "@/lib/api";
import { useApp } from "@/lib/store";

interface Check { id: string; label: string; status: "ok" | "warn" | "info"; detail: string }
interface Posture { mode: string; regulated: boolean; checks: Check[] }

/** Regulated-data mode (healthcare and similar) and the workspace's compliance posture. */
export function ComplianceMode() {
  const settings = useApp((s) => s.settings);
  const [posture, setPosture] = useState<Posture | null>(null);
  const reload = () => get<Posture>("/workspace/compliance").then(setPosture, () => {});
  useEffect(() => void reload(), []);
  const save = async (body: Record<string, string | boolean>, ok: string) => {
    try {
      const next = await patch<Record<string, string | number | boolean>>("/workspace/settings", body);
      useApp.setState({ settings: next });
      toast.success(ok);
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const mode = posture?.mode ?? String(settings["compliance.mode"] ?? "off");
  const regulated = mode === "healthcare" || mode === "regulated";
  return (
    <Card className="mt-6" data-testid="compliance-mode">
      <div className="flex items-center gap-2 border-b border-border px-5 py-3">
        <ShieldAlert className="size-4 text-muted-foreground" />
        <p className="text-[14px] font-semibold">Regulated data</p>
      </div>
      <SettingRow title="Regulated-data mode" description="For patient, financial or other sensitive data: PII redaction always on, a person approves everything sent outside Anvita, and web search is off.">
        <Select aria-label="Regulated-data mode" className="w-48" value={mode} onChange={(e) => void save({ "compliance.mode": e.target.value }, e.target.value === "off" ? "Regulated-data mode off" : "Regulated-data mode on")}>
          <option value="off">Off</option>
          <option value="healthcare">Healthcare</option>
          <option value="regulated">Other regulated data</option>
        </Select>
      </SettingRow>
      {regulated && (
        <SettingRow title="Allow web search" description="Prompts can contain sensitive data; keep this off unless your agents need public information.">
          <Switch aria-label="Allow web search" checked={settings["compliance.allowWeb"] === true} onCheckedChange={(v) => void save({ "compliance.allowWeb": v }, `Web search ${v ? "allowed" : "off"}`)} />
        </SettingRow>
      )}
      <div className="grid gap-1.5 px-5 py-4">
        <p className="text-[12.5px] font-medium">Compliance posture</p>
        {posture?.checks.map((c) => (
          <div key={c.id} className="flex items-start gap-2 text-[12.5px]" data-testid={`check-${c.id}`} data-status={c.status}>
            {c.status === "ok" ? <CircleCheck className="mt-0.5 size-4 text-success" /> : c.status === "warn" ? <CircleDashed className="mt-0.5 size-4 text-warning" /> : <Info className="mt-0.5 size-4 text-muted-foreground" />}
            <span>
              <span className="font-medium">{c.label}</span> <span className="text-muted-foreground">· {c.detail}</span>
            </span>
          </div>
        ))}
        <p className="mt-2 text-[11.5px] text-muted-foreground">These are controls Anvita enforces. They support HIPAA-, DPDP- and GDPR-style programmes but are not a certification — see Anvita&apos;s trust documentation for scope.</p>
      </div>
    </Card>
  );
}
