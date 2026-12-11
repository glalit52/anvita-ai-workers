"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { LifeBuoy } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/input";
import { SettingRow } from "@/components/settings-section";
import { get, patch, post } from "@/lib/api";
import { useApp } from "@/lib/store";

interface Grant { id: string; staffName: string; reason: string; hours: number; status: "requested" | "active" | "denied" | "revoked" | "expired"; decidedBy: string | null; expiresAt: string | null; createdAt: string }

const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—");

/** Whether and how Anvita support may look inside this workspace (always read-only, always audited). */
export function SupportAccess() {
  const settings = useApp((s) => s.settings);
  const role = useApp((s) => s.workspaceInfo.role);
  const [policy, setPolicy] = useState(String(settings["support.access"] ?? "ask"));
  const [grants, setGrants] = useState<Grant[] | null>(null);
  const reload = () => get<{ data: Grant[] }>("/workspace/support-access").then((r) => setGrants(r.data), () => setGrants([]));
  useEffect(() => void reload(), []);

  const savePolicy = async (v: string) => {
    const prev = policy;
    setPolicy(v);
    try {
      const next = await patch<Record<string, string | number | boolean>>("/workspace/settings", { "support.access": v });
      useApp.setState({ settings: next });
      toast.success("Support access policy updated");
    } catch (e) {
      setPolicy(prev);
      toast.error((e as Error).message);
    }
  };
  const act = async (g: Grant, action: "approve" | "deny" | "revoke") => {
    try {
      await post(`/workspace/support-access/${g.id}/${action}`);
      toast.success(action === "approve" ? `${g.staffName} has read-only access for ${g.hours} h` : action === "deny" ? "Request denied" : "Access revoked");
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Card className="mt-6" data-testid="support-access">
      <div className="flex items-center gap-2 border-b border-border px-5 py-3">
        <LifeBuoy className="size-4 text-muted-foreground" />
        <p className="text-[14px] font-semibold">Support access</p>
      </div>
      <SettingRow title="When Anvita support needs to look inside this workspace" description="Support sessions are read-only, expire on their own and are recorded in your audit log.">
        <Select aria-label="Support access policy" value={policy} onChange={(e) => void savePolicy(e.target.value)} className="w-56">
          <option value="ask">Ask an owner every time</option>
          <option value="always">Allow without asking</option>
          <option value="never">Never allow</option>
        </Select>
      </SettingRow>
      <div className="grid gap-2 px-5 pb-4">
        {grants?.map((g) => (
          <div key={g.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-border px-3 py-2 text-[12.5px]">
            <Badge variant={g.status === "active" ? "success" : g.status === "requested" ? "warning" : "default"}>{g.status}</Badge>
            <span className="min-w-0 flex-1">
              <span className="font-medium">{g.staffName}</span> · {g.hours} h · {g.reason}
              <span className="block text-muted-foreground">Asked {fmt(g.createdAt)}{g.decidedBy ? ` · decided by ${g.decidedBy}` : ""}{g.status === "active" ? ` · until ${fmt(g.expiresAt)}` : ""}</span>
            </span>
            {g.status === "requested" && (
              <>
                <Button size="sm" disabled={role !== "owner"} title={role !== "owner" ? "Only owners can approve" : undefined} onClick={() => void act(g, "approve")}>Approve</Button>
                <Button size="sm" variant="ghost" onClick={() => void act(g, "deny")}>Deny</Button>
              </>
            )}
            {g.status === "active" && <Button size="sm" variant="outline" onClick={() => void act(g, "revoke")}>Revoke now</Button>}
          </div>
        ))}
        {grants?.length === 0 && <p className="text-[12.5px] text-muted-foreground">No support requests yet.</p>}
      </div>
    </Card>
  );
}
