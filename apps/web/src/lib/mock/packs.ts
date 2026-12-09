// Domain packs ("hire a department"), generated from the backend catalog:
//   (cd ../anvita-ai-worker-backend && npx tsx scripts/export-packs.ts) > src/lib/mock/packs.json
import type { AppDef, DomainPack, PackTemplate } from "../types";
import data from "./packs.json";

const raw = data as unknown as { apps: AppDef[]; packs: DomainPack[] };

export const packs: DomainPack[] = raw.packs;
export const packApps: AppDef[] = raw.apps;
export const packById = Object.fromEntries(packs.map((p) => [p.id, p])) as Record<string, DomainPack>;
export const packTemplates: PackTemplate[] = packs.flatMap((p) => p.templates);
export const packTemplateById = Object.fromEntries(packTemplates.map((t) => [t.id, t])) as Record<string, PackTemplate>;
export const packKey = (id: string) => `domain:${id}`;
export const packPolicyName = (p: DomainPack, name: string) => `${p.name}: ${name}`;
