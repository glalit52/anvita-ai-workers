# Feature Parity & Vertical Benchmarks — December 2026

> Research date: 2026-12-09. This document **extends** the October 2026 teardowns
> ([viktor.md](viktor.md), [ema.md](ema.md)) and does not repeat them. viktor.com, ema.ai,
> builder.ema.ai and most third-party review sites could not be fetched from the research
> environment (network policy), so the findings come from web-search result snippets of those pages
> plus news coverage. Tags used: **[vendor]** = the vendor's own page or changelog, seen only as a
> search snippet; **[press]** = news coverage; **[3rd-party, unverified]** = review or aggregator
> sites, or claims we could not trace to a primary source. Check every exact date against the live
> changelogs before quoting it externally.

---

## 1. What changed, October to December 2026

### 1.1 Viktor

| Date (2026) | Change | Source / confidence |
|---|---|---|
| Oct 15 | Web app: **interactive widgets** inside chat replies. | [vendor] changelog snippet |
| Oct 24 | Web app: link previews for Spaces and Gmail links. | [vendor] changelog snippet |
| ~Nov 5 | **Email channel.** Anyone can email `viktor@viktor.com` and get their own AI employee, free to start. CC Viktor on a thread to have it book a meeting. Viktor now markets "Slack, Teams & Email". | [vendor] CEO post on X; [3rd-party] AGI Hunt, aiagentslist |
| Nov 9 | The Free plan now includes email as a channel alongside Slack and Teams. List prices unchanged. | [3rd-party] PricingSaaS diff 2026W46 |
| ~Nov 10 | **MCP sign-in with a Viktor account (OAuth)** instead of an API key, so Claude and other MCP clients connect without a key. | [3rd-party, unverified] review summarising the changelog |
| ~Nov 14 | Per-task **credit breakdown** in the UI. Addresses the old complaint that spend was hard to predict. | [3rd-party, unverified] |
| Nov 17 | New GPT-6.2 models ("Astra", "Sol") added to the **model picker**. Viktor is now explicitly multi-model and user-selectable, no longer tied to one provider. | [vendor] changelog snippet |
| Nov (9 releases) | Find-in-chat (Cmd+F), GitHub PR hover cards (state, author, diff size), and other web-app polish. | [vendor] changelog snippet |
| Nov 30 – Dec 6 | **Approval cards in Slack now show the payload being approved** (the email, message, event or sheet change itself). Also a better video viewer and X-post previews. | [vendor] changelog snippet |
| Dec 4 – 9 | **Pipedream supply-chain incident.** Pipedream (one of Viktor's integration aggregators) was breached: an attacker reached its dev environment, abused a workspace-invitation flaw and stole static end-user API keys. Pipedream went fully offline on Dec 4. Viktor's status page shows "partial outage – some integrations unavailable due to a security incident". Viktor says Pipedream told it that Viktor's account and users were not affected by the compromised keys. Viktor is moving many apps to **direct connections** (users click "Reconnect"). Perplexity, another Pipedream customer, reported leaked Slack keys. | [vendor] status.viktor.com snippet; [press] StepSecurity, i10x, FourWeekMBA |
| Dec 7 | **$100M Series B at a $2B valuation**, led by DST Global (Accel and others also listed). The Series A in May 2026 was at a $450M post-money valuation. Reported metrics: **~$50M ARR** (reached in September) and **80,000+ teams signed up** with about 50 staff. | [press] SiliconANGLE, TNW, Tech Funding News, Reworked |
| Dec 7 | **Viktor Jobs.** You give Viktor an outcome, a deadline and boundaries (e.g. "convert these leads") instead of a task. It plans, executes and pulls in teammates, for weeks if needed. Built-in guardrails: it asks before spending money, taking irreversible actions or speaking externally on your behalf, and sign-ins, codes and payments always go back to the human. **No separate price**; Jobs runs on workspace credits. No outcome metrics published yet. | [press] Reworked, TNW, magica |

**Pricing and plans.** The Team plan has settled at **$100/mo for 40k shared credits**. The $50/20k tier
seen in early September appears to be gone [3rd-party]. The Free plan includes up to $100 of
non-expiring credits. Enterprise pricing is custom.

**Security and compliance, as stated by Viktor.** SOC 2 **Type I** done, **Type II in progress**,
**ISO 27001 in progress**. Hosting is US by default, with "EU data residency on Enterprise contracts",
but the help center still says "coming soon" and the Slack listing says US only, so the sources
conflict. The SOC 2 report is NDA-gated for Enterprise customers [vendor security page; ColdIQ, Dec
2026]. **Correction to viktor.md:** third parties who wrote "SOC 2" meant Type I, not Type II. We still
found no public RBAC or per-user OAuth documentation.

Viktor also positions itself on *security due diligence for AI employees* (a blog post) and runs a
promotion ("$10K cash or $15K credits, enter by 15 Dec") [vendor].

### 1.2 Ema

| Date (2026) | Change | Source / confidence |
|---|---|---|
| Sep 1 *(missing from ema.md)* | **HR, IT and Finance Hubs**: packaged prebuilt AI Employees. HR covers onboarding, benefits, coaching and headcount planning. IT covers asset, access and identity management plus ticketing. Finance covers payroll, timesheets, expenses and benefits. Named systems: Workday, ServiceNow, SAP / S/4HANA, ADP. | [press] TechIntelPro (GlobeNewswire), Enterprise DNA |
| Sep | **Custom MCP servers GA.** When you register a server, Ema discovers its tools automatically, and the server sits in "Pending review" until an admin activates it. This is admin-gated MCP onboarding. | [vendor] release notes / MCP docs snippet |
| Oct | Release: **bulk evaluation of Orchestrator AIEs** (Ema generates test datasets from a stated goal and grades both the answer *and* the route taken), **custom metrics charts** per AIE or per workspace, and a smarter Autopilot. Ema's blog: evals **simulate integration calls**, so no records are created or messages sent, and failed cases go to Autopilot for suggested fixes. | [vendor] release-notes index; Ema blog "Prove your AI Employees work" |
| Oct 20 | **Josh Bersin Company partnership**: the Galileo HR research and advisory agent is plugged into Ema's HR AIEs for manager coaching, benchmarks and skills taxonomies. | [press] capital.com / TechIntelPro |
| Nov | Release: **Ema-native integrations**, **upgraded MCP servers**, the **HR Hub**, and **"fast decisions without an LLM"** (likely deterministic routing / rule nodes; the details are not visible in snippets). | [vendor] release-notes nav snippet |
| Dec 1 | Release: **evaluations for every AIE type** (Orchestrator, Chat, Dashboard). **Autopilot memory**: cross-session, and users can view, edit and delete what it learned under Account settings. **Ema-built integrations now 250+.** **Custom Events**: define a business event, emit it from the workflow and chart it on the Metrics tab. Custom Events are the measurement layer behind outcome pricing. | [vendor] release-notes snippet |
| Dec 4 | Reworked feature: Ema positions itself as an orchestration layer over Workday and ServiceNow, while those vendors ship their own agents (competitive pressure). | [press] Reworked |

Points that correct or sharpen ema.md:
- **Voice is still Beta, and the docs describe it as inbound calls only.** The October teardown said
  "inbound and outbound". Voice AIEs can call workflows as Tools mid-call [vendor docs snippet].
- **No FedRAMP.** Ema's own comparison page grants that Moveworks GovCloud holds FedRAMP Moderate and
  offers customer-cloud, on-prem and air-gapped deployment as Ema's alternative [vendor].
- **Pricing** is still outcome-based (e.g. per ticket resolved, onboarding completed or call handled)
  with no published rates. Sources conflict on whether a free trial exists (`try.ema.ai`) [vendor vs
  3rd-party].
- **Integration count:** 250+ "Ema-built" connectors per Ema's homepage, G2 and the December notes,
  while other Ema pages still say 200+ or 100+.
- **No new funding** since the $77M Series B (Sep 23). A third-party aggregator claims Ema was a
  "Microsoft Partner of the Year 2026 finalist" (Nov 11), but we could not confirm it on Microsoft's
  lists. Treat it as **unverified**.

### 1.3 What the changes mean for Anvita
1. **The two products are converging.** Viktor added outcome-oriented autonomy (Jobs), approval
   payload previews, credit transparency and a model picker. Ema added memory, evals for every AIE,
   outcome telemetry and admin-gated MCP. The parity bar now includes *both* "ambient generalist" and
   "governed workflow" features.
2. **Integration supply chain is now a security issue buyers will ask about.** The Pipedream breach
   turned "3,000+ integrations via aggregators" into a liability. Buyers will ask who holds the tokens.
3. **Email as a channel** is table stakes for reaching people outside Slack.
4. **Evals that simulate side effects** (Ema) and **approval previews** (Viktor) are now the
   expected safety UX.

---

## 2. Feature-parity checklist

Legend: ✅ has it · ◐ partial / beta / enterprise-only · ✗ not found · **V** = Viktor, **E** = Ema.
Priority = what Anvita needs for credible parity. **P0** = needed to win the first design partners,
**P1** = needed within about two quarters for enterprise deals, **P2** = later or a differentiator.

| Group | Capability | V | E | Anvita priority |
|---|---|---|---|---|
| **Channels** | Slack app (mentions, DMs, threads, multiplayer) | ✅ | ✅ | P0 |
| | Microsoft Teams | ✅ | ✅ | P0 |
| | Google Chat | ✗ | ✅ | P2 |
| | Discord | ✅ | ✗ | P2 |
| | Web app chat (history, search, widgets, previews) | ✅ | ✅ | P0 |
| | **Email channel** (own address, CC to delegate) | ✅ (Nov) | ◐ (`send_email` node only) | P0 |
| | Embeddable web chat SDK | ✗ | ✅ | P1 |
| | Dashboard / batch work-queue interaction | ✗ | ✅ | P1 |
| | Document interaction (doc-in / doc-out processing) | ◐ | ✅ | P1 |
| | Voice / phone (SIP, numbers) | ✗ | ◐ (beta, inbound) | P2 (P1 for healthcare/support verticals) |
| | WhatsApp | ✗ | ✗ | P1 (India) |
| **Execution / sandbox** | Persistent per-workspace code sandbox | ✅ | ✗ | P0 |
| | Artifact outputs (PDF, XLSX, charts, dashboards) | ✅ | ◐ | P0 |
| | Hosted web apps from chat | ✅ | ✗ | P2 |
| | Image/video generation | ✅ | ✗ | P2 |
| | Scheduled tasks (cron) and event triggers | ✅ | ✅ | P0 |
| | Long-horizon, goal-based runs (**Viktor Jobs**: goal + deadline + boundaries) | ✅ (Dec) | ◐ (orchestrator AIEs) | P1 |
| | Model picker / multi-model | ✅ (Nov) | ✅ (EmaFusion router) | P1 (router), P0 (at least 2 providers) |
| | Deterministic, LLM-free decision/transform steps | ✗ | ✅ ("fast decisions", transform nodes) | P0 |
| **Integrations** | Large aggregator catalog (Pipedream / Composio / Zapier) | ✅ (3,000+) | ◐ (Composio, Paragon, Workato) | P1, with **token custody we control** |
| | First-party / native connectors | ◐ (expanding after the breach) | ✅ (250+) | P0 for the top ~30 apps |
| | MCP client (call customer MCP servers) | ✅ | ✅ (admin-review gate) | P0 |
| | MCP server (expose agent to Claude/Cursor), OAuth | ✅ | ✅ | P1 |
| | In-chat connect cards (OAuth, resume conversation) | ✅ | ◐ | P0 |
| | Private/shared per-user connections | ✅ | ◐ | P0 |
| | Multi-account per integration | ✅ | ? | P1 |
| **Memory / skills** | Workspace memory | ✅ | ◐ | P0 |
| | User-visible, editable, deletable memory | ◐ | ✅ (Autopilot memory, Dec) | P0 |
| | Skills (learned procedures) and skill marketplace | ✅ | ◐ (templates/hubs) | P1 |
| | Proactive onboarding (reads channels, proposes tasks) | ✅ | ✗ | P1 |
| **Workflow builder** | Visual DAG builder with typed nodes | ✗ | ✅ | P0 (promote chat work → Worker) |
| | Conversational builder (Autopilot) | ✗ | ✅ | P0 |
| | Composition (Worker calls Worker) | ✗ | ✅ | P1 |
| | Versioning and publish | ✗ | ✅ | P0 |
| | Evals: test sets, simulated side effects, route grading | ✗ | ✅ (all AIE types, Dec) | P0 |
| | Prebuilt vertical templates/hubs (HR/IT/Finance) | ◐ (Skills toolkits) | ✅ | P1 |
| | Outcome telemetry (Custom Events, metrics) | ◐ (credit breakdown) | ✅ | P1 |
| **Knowledge** | Knowledge bases with ingestion and citations | ✗ | ✅ | P0 |
| | Per-Worker KB scoping and permission-aware retrieval | ✗ | ✅ (per AIE) | P0 |
| | Third-party expert content packs (e.g. Galileo) | ✗ | ✅ | P2 |
| **Voice** | Inbound phone agent, human escalation | ✗ | ◐ | P2 |
| | Outbound calling | ✗ | ✗ (docs say inbound only) | P2 |
| | Indic-language voice (Hindi and regional) | ✗ | ✗ | P2 (differentiator) |
| **Governance / security** | Per-tool/action approval rules | ✅ | ✅ (HITL on agent node) | P0 |
| | Approval cards showing the exact payload | ✅ (Dec) | ◐ | P0 |
| | "Ask before spend / irreversible / external speech" defaults | ✅ (Jobs) | ◐ | P0 |
| | RBAC | ◐ (not documented) | ✅ | P0 |
| | Per-user OAuth / act-as-user identity | ◐ | ✅ | P0 |
| | Audit logs (UI and API) | ◐ (Enterprise) | ✅ | P0 |
| | SAML SSO / SCIM | ◐ (Enterprise) | ✅ | P1 |
| | Per-user spend limits / budgets | ◐ (Enterprise) | ? | P1 |
| | Data residency (EU / India) | ◐ (EU on Enterprise, conflicting) | ✅ (VPC/on-prem) | P1 (India region P0 for India BFSI/health) |
| | Private VPC / on-prem / air-gapped | ✗ | ✅ [3rd-party] | P2 |
| | Admin-gated MCP server activation | ✗ | ✅ | P1 |
| | Integration supply-chain controls (token vault, no static keys, rotation, blast-radius isolation) | ◐ (shown wanting by Pipedream) | ? | **P0** |
| **Compliance certs** | SOC 2 Type I | ✅ | ✅ | P1 |
| | SOC 2 Type II | ◐ (in progress) | ✅ | P1 |
| | ISO 27001 | ◐ (in progress) | ✅ | P1 |
| | ISO 27017 / 27701 | ✗ | ✅ | P2 |
| | ISO 42001 (AI management) | ✗ | ✅ | P2 |
| | HIPAA (BAA) | ✗ | ◐ ("aligned") | P2 (P1 if targeting US health) |
| | GDPR / CCPA | ✅ | ✅ | P0 |
| | India DPDP readiness (consent notices, breach notice, DPB) | ✗ | ✗ | P0 for India |
| | CERT-In 6-hour incident reporting playbook | ✗ | ✗ | P0 for India |
| | FedRAMP | ✗ | ✗ | Not planned |
| **Developer platform** | Public REST API | ✅ (OpenAI-compatible) | ✅ | P1 |
| | Webhooks / event triggers in | ✅ | ✅ | P0 |
| | Public docs and changelog | ✅ | ✅ | P0 |
| | Partner/SI management | ✗ | ✅ | P2 |
| | SDK for custom tools | ◐ | ◐ | P1 |
| **Pricing model** | Free tier with credits | ✅ ($100 credits) | ✗/◐ | P0 |
| | Self-serve credit plan per workspace (not per seat) | ✅ ($100/40k) | ✗ | P0 |
| | Spend transparency per task | ✅ (Nov) | n/a | P0 |
| | Outcome-based enterprise pricing | ✗ (Jobs billed in credits) | ✅ | P1 |
| | Annual enterprise contracts | ✅ | ✅ | P1 |

---

## 3. Vertical agent benchmarks

For each vertical: the **jobs** best-in-class agents perform, the **integrations** they need, the
**human approvals** that must stay, and the **guardrails**. Vendor performance numbers are vendor
claims unless stated otherwise.

### 3.1 Cybersecurity (SOC triage, vulnerability management, phishing)

Reference products: Microsoft Security Copilot agents (the Phishing Triage Agent, renamed and widened
to a **Security Alert Triage Agent** covering identity and cloud alerts; a Vulnerability Remediation
Agent in Intune/Defender VM, which **does not apply patches itself**), Google SecOps Alert Triage &
Investigation Agent, Dropzone AI, Prophet Security, Torq, Stellar Cyber. Microsoft claims phishing
triage is 78% faster with 6.5x more malicious emails caught [vendor, unverified].

| # | Job | Detail |
|---|---|---|
| 1 | Tier-1 alert triage | Enrich the alert (asset, user, geo, threat intel), check related alerts, give a verdict (TP / FP / benign-TP) with an evidence trail, then close or escalate. |
| 2 | User-reported phishing triage | Parse headers, detonate URLs and attachments in a sandbox, find look-alike domains, cluster the campaign, then purge matching mail org-wide (with approval). |
| 3 | Investigation narrative and case write-up | Timeline, MITRE ATT&CK mapping, and a draft incident report. |
| 4 | Vulnerability prioritisation | Correlate CVEs with EPSS/KEV, asset criticality and exposure. Produce a ranked remediation list with owners and open Jira/ServiceNow tickets. |
| 5 | Patch/config remediation orchestration | Stage patches by ring and track SLA breaches. Execution stays with endpoint management tools behind approval. |
| 6 | Threat hunting from hypotheses | Turn a hypothesis into KQL/SPL/YARA-L queries, run them and summarise the results. |
| 7 | Identity response | Suspicious sign-in leads to a session revoke or MFA re-prompt (approval or a pre-authorised playbook). |
| 8 | Regulatory incident clock | In India, draft the CERT-In report within **6 hours**, and SEBI CSCRF / RBI notices where they apply. |

- **Integrations:** SIEM (Sentinel, Splunk, Chronicle, Elastic), EDR/XDR (Defender, CrowdStrike, SentinelOne), email security (M365, Google Workspace, Proofpoint), IdP (Entra, Okta), threat intel (VirusTotal, MISP), vulnerability scanners (Tenable, Qualys, Wiz), ITSM (ServiceNow, Jira), sandbox detonation.
- **Human approvals:** host isolation, account disable or session revoke outside pre-approved playbooks, org-wide mail purge, firewall/WAF blocks on production, patch deployment, and any external or regulatory notification.
- **Guardrails:** read-only by default. Graduated autonomy per playbook. Every verdict ships with its evidence. Suppressions must be reversible. The agent's own actions go to an immutable audit trail. Treat email and attachment content as prompt-injection-hostile and never execute instructions found inside it. CERT-In's 2022 directions require **6-hour reporting** and 180-day log retention in India, and CERT-In's May 2026 AI blueprint repeats the 6-hour rule and adds shadow-AI inventory guidance [press: Mondaq].

### 3.2 Compliance (SOC 2 / ISO 27001 / DPDP evidence, questionnaires)

Reference products: Vanta AI Agent (drafts policies, answers questionnaires, flags risks; claims a
95% acceptance rate and about 4 hours saved per week [vendor, unverified]), Drata (AI questionnaire
assist, plus **AI Agent Governance**, in Limited Availability since Aug 2026, which monitors and
collects evidence on actions taken by AI agents, launched for agents running on Anthropic).

| # | Job |
|---|---|
| 1 | Continuous evidence collection: pull config, IAM, MDM, HR onboarding and offboarding, and access reviews, then map them to controls (SOC 2 TSC, ISO 27001 Annex A, DPDP). |
| 2 | Answer security questionnaires (SIG, CAIQ, custom Excel) from the trust KB with citations, and route low-confidence answers to the owner. |
| 3 | Draft and refresh policies, versioned, with approval workflow. |
| 4 | Vendor risk: request SOC reports, extract exceptions and bridge letters, and score the vendor. |
| 5 | Run access reviews: produce reviewer packets, chase approvers, revoke on decision. |
| 6 | Gap assessment and remediation tickets for a new framework (e.g. ISO 42001, DPDP). |
| 7 | **DPDP-specific:** data map/ROPA, consent notice review, breach notification drafting (DPB and data principals), and data-principal rights request handling. |
| 8 | Audit-ready packaging: evidence exports per auditor request list (PBC). |

- **Integrations:** cloud (AWS, GCP, Azure), IdP, HRIS, MDM (Jamf, Intune), code (GitHub, GitLab), ticketing, GRC platforms (Vanta, Drata, Sprinto, Scrut — the last two are India-based), document stores, trust center.
- **Human approvals:** submitting any questionnaire or attestation externally, policy publication, risk acceptance, access revocations for privileged users, and anything signed.
- **Guardrails:** the agent never asserts a control it has no evidence for, and every answer cites its evidence with a freshness date. Keep "AI-drafted" provenance. **DPDP Rules 2025** (notified Nov 13/14, 2025): the Data Protection Board provisions applied immediately, **consent-manager rules from Nov 13, 2026**, and the **main fiduciary obligations (notice, consent, security safeguards, breach notification, retention) from May 13, 2027**. EU AI Act: the Digital Omnibus deal moved Annex III high-risk obligations to **Dec 2, 2027**, but the Art. 50 transparency duties still apply from Aug 2, 2026 [press: Gibson Dunn, Orrick]. Compliance agents themselves must be governed, which is the market Drata is entering.

### 3.3 Tax filing — India (GST, TDS, ITR)

| # | Job |
|---|---|
| 1 | **GSTR-2B / IMS reconciliation:** three-way match of purchase register × IMS × GSTR-2B with fuzzy matching (vendor name, transposed invoice numbers, rounding). Classify missing-in-2B, missing-in-books and value mismatches. Recommend accept / reject / pending in **IMS** and send supplier follow-up emails. Since Oct 2024, GSTR-2B (built from IMS actions) is the basis for ITC eligibility [3rd-party: ClearTax]. |
| 2 | **GSTR-1 / IFF preparation** from sales register / e-invoices (IRN). Validate HSN, rate, place of supply and B2B/B2C splits, and draft amendments via **GSTR-1A**. |
| 3 | **GSTR-3B drafting:** outward liability is **auto-populated from GSTR-1/IFF and hard-locked from the July 2025 tax period**, so corrections must go through GSTR-1A *before* filing 3B. ITC table locking was announced for a later date and is not confirmed as live. BCAS asked for relief in Dec 2026 [press: taxguru, ClearTax]. The agent must therefore catch errors upstream in GSTR-1. |
| 4 | **E-invoice compliance:** IRN generation via IRP/GSP, and enforcing the **30-day reporting window** for AATO ≥ ₹10 cr (from Apr 1, 2025). E-invoicing applies above ₹5 cr AATO. |
| 5 | **TDS:** compute section-wise TDS on vendor payments, check PAN-Aadhaar link and lower-deduction certificates, and generate quarterly statements. **Since Apr 1, 2026, under the Income-tax Act 2025, the forms are renumbered** (24Q→138, 27Q→144, 27EQ→143; 26Q→140, though some sources say 139) and **RPU 5.8 / FVU 9.3** (Jan 23, 2026) reject old layouts [3rd-party: taxguru, Protean]. Also covers Form 16/16A issue and TRACES default resolution. |
| 6 | **ITR preparation:** gather AIS/TIS/26AS, Form 16 and capital-gains statements. Compare regimes. Draft the return. File through an **ERI**. Note the transition: FY 2025-26 returns are under the 1961 Act, and Tax Year 2026-27 onwards under the 2025 Act. |
| 7 | Notices: triage GST DRC-01A/ASMT-10 and income-tax notices and draft replies for the CA. |
| 8 | Compliance calendar: GSTR-1 (11th), 3B (20th/22nd/24th), TDS quarterly, advance tax, with reminders and readiness checks. |

**What is legally filable via APIs:**
- **GST:** returns can be uploaded and filed programmatically **only through a GSTN-licensed GSP**,
  with the ASP application authorised by the taxpayer under *My Profile → Manage API Access* on the
  GST portal. Filing needs the taxpayer's **EVC (OTP) or DSC**. Anvita must either *become an ASP on a
  GSP* (ClearTax, Cygnet, IRIS, Masters India, Tally and others are GSPs) or hand a prepared JSON or
  draft back to the human to file. An agent should **never hold the GST portal password** and should
  not trigger the final file step without a human EVC/DSC action.
- **E-invoice / e-way bill:** IRP APIs via a GSP or direct API access, using API credentials created
  by the taxpayer.
- **ITR:** the e-filing portal exposes **ERI Type 2 (API) access**. Becoming an ERI requires
  registration. Clients must add the ERI, and each filing needs taxpayer verification (Aadhaar OTP /
  EVC / DSC). The **Assisted Filing** feature (Jul 2026) lets taxpayers authorise CAs without sharing
  passwords [press: Business Today].
- **TDS:** **no public filing API.** The .fvu file is generated with Protean's RPU/FVU and uploaded on
  the e-filing portal with DSC/EVC or at a TIN-FC. TRACES has no public automation API. RPA against
  TRACES is fragile and likely breaches its terms. Plan for "prepare + human upload".

- **Integrations:** Tally / Zoho Books / SAP / Busy / Marg, GSP APIs, IRP, bank statements, e-filing ERI APIs, GST portal (through a GSP only), email/WhatsApp for supplier follow-up.
- **Human approvals:** IMS reject actions, final GSTR-1/3B filing (EVC/DSC), TDS statement upload, ITR submission, and any notice reply. Reviewing all of these should be a **CA sign-off step**.
- **Guardrails:** keep auditable workpapers per return. Tie every number to a source document. Run mismatch thresholds before filing. Version tax-rate tables (rates were rationalised in 2025). The agent never stores DSC private keys. DPDP applies to PAN, Aadhaar and salary data.

### 3.4 HRMS (Darwinbox / Keka / Rippling-style agents)

Reference products: **Darwinbox Sense** (an agentic layer with module agents for recruitment, payroll,
performance, helpdesk and analytics; claims 30+ agents and **exposes MCP endpoints** with platform
access controls [vendor]), **Rippling AI** (launched Mar 18, 2026; executes actions across HR, IT and
finance [3rd-party]), Keka (no public agent detail found), and Ema's HR Hub with Galileo.

| # | Job |
|---|---|
| 1 | HR helpdesk / policy Q&A with citations, scoped by location, grade and entity. |
| 2 | Onboarding orchestration: offer → background verification → IT provisioning → documents (PAN, Aadhaar, UAN) → first-week plan. |
| 3 | Recruiting: JD drafting, resume screening against rubrics, scheduling, candidate comms. |
| 4 | Leave/attendance exception handling, and payroll input validation (LOP, arrears, reimbursements). |
| 5 | Payroll pre-check: variance vs last month, statutory checks (PF/ESI/PT/LWF, TDS on salary under the new regime defaults). |
| 6 | Performance cycle support: nudges, review summarisation, calibration packets. |
| 7 | Offboarding: access revocation, F&F settlement, exit interviews. |
| 8 | Workforce analytics: attrition risk, headcount planning. |

- **Integrations:** HRMS (Darwinbox, Keka, greytHR, Zoho People, Workday, SuccessFactors, Rippling), ATS (Greenhouse, Lever), BGV vendors, IdP/SCIM, payroll, EPFO/ESIC portals (no public API, so these are human steps), Slack/Teams.
- **Human approvals:** offers, compensation changes, terminations, payroll run approval, adverse hiring decisions, and any disciplinary communication.
- **Guardrails:** no fully automated adverse employment decisions. NYC LL 144-style bias audits if hiring in the US. EU AI Act Annex III lists employment as high-risk (deadline now Dec 2027). Under DPDP, employment is a "legitimate use" but notice and security obligations still apply. Restrict access to salary and health data through RBAC.

### 3.5 Audit & finance (AP/AR, close, expense audit, internal audit sampling)

Reference products: **Ramp** (AP agents for auto-coding, fraud, approvals and payment optimisation;
an **Accounting Agent**, Feb 2026, that posts month-end accruals with auto-reversal and reconciles to
the ERP), **Basis** (accounting firms; $100M at $1.15B, Feb 2026), **Numeric** (close: recs, flux, JE,
cash matching), Rillet, MindBridge (full-population risk scoring).

| # | Job |
|---|---|
| 1 | **AP:** invoice capture → PO/GRN three-way match → GL and tax coding (GST ITC, TDS section) → duplicate and fraud checks (bank-detail change, look-alike vendor) → approval routing → payment batch proposal. |
| 2 | **AR:** cash application, dunning sequences, dispute triage, credit-hold recommendations. |
| 3 | **Close:** bank and sub-ledger reconciliations, accruals and prepaids, flux analysis with narratives, close checklist tracking. |
| 4 | **Expense audit:** 100% policy check of claims (per diem, duplicates, weekend/alcohol rules, receipt OCR vs card data), with flags for review. |
| 5 | **Internal audit:** full-population analytics on journal entries (round amounts, after-hours, unusual users) instead of statistical samples alone. Pick samples for testing, collect evidence, and draft workpapers. |
| 6 | Vendor master hygiene and KYC (GSTIN/PAN validation in India). |
| 7 | Management reporting packs and board decks. |

- **Integrations:** ERPs (Tally, Zoho Books, NetSuite, SAP B1/S4, Oracle, Dynamics, QuickBooks, Xero), banks (Indian bank APIs via account aggregators / corporate banking), spend tools (Ramp, Brex, Expensify), GSTN/GSP for GSTIN validation, document stores.
- **Human approvals:** payment release (always), vendor bank-detail changes (out-of-band verification), JE posting above a threshold, write-offs, and audit conclusions.
- **Guardrails:** segregation of duties (the agent that prepares cannot approve). Immutable logs. Materiality thresholds. Under PCAOB AS 2301/1105 (amendments effective for calendar-year 2026 audits), flagged items from technology-assisted analysis must be investigated, so document calibration and false-positive handling. Internal audit follows IIA standards. In India, CARO 2020 and the Companies Act audit-trail (edit log) requirement for accounting software apply.

### 3.6 Healthcare (intake, scheduling, prior auth, clinical documentation)

Reference products: **Abridge** (ambient documentation, Best in KLAS 2025 and 2026 [3rd-party];
**real-time prior auth** with Highmark and Availity, JPM 2026), Microsoft Dragon Copilot, Notable /
Hippocratic AI / Qventus / Commure (patient access), Cohere Health / Infinitus (prior auth).

| # | Job |
|---|---|
| 1 | **Patient intake:** pre-visit forms, insurance capture and eligibility check, history summarisation into the EHR. |
| 2 | **Scheduling/access:** inbound call/WhatsApp booking, reminders, waitlist backfill, referral management. |
| 3 | **Prior authorisation:** extract clinical criteria from the chart, assemble the payer packet, submit, track status, appeal denials. In the US, CMS-0057-F requires payer decisions in **72h urgent / 7 days standard (2026)** and FHIR Prior Auth APIs by 2027. |
| 4 | **Ambient clinical documentation:** draft SOAP notes, coding suggestions (ICD-10/CPT), patient instructions. Clinician signs. |
| 5 | Revenue cycle: claim scrubbing, denial categorisation, appeal letters. |
| 6 | Care-gap outreach and follow-up calls. |
| 7 | **India:** ABHA creation/linking, ABDM HIP/HIU flows (care contexts, FHIR R4 bundles to India profiles, consent-manager APIs), and PM-JAY pre-auth packet preparation. |

- **Integrations:** EHR (Epic, Cerner/Oracle Health, athena; in India HMIS such as Practo, KareXpert, Insta), FHIR/HL7, clearinghouses (Availity), payer portals, telephony/SIP, WhatsApp Business API, ABDM gateway (HIP/HIU, consent manager).
- **Human approvals:** any clinical content (notes and orders signed by a clinician), prior-auth submissions with clinical claims, patient messages containing clinical advice, and medication changes. Triage must escalate to a human.
- **Guardrails:** HIPAA (BAA required). The **Security Rule overhaul** (encryption and MFA becoming required) is now projected for **July 2027**, so the current rule still applies [press: Fierce Healthcare, H&K]. ABDM consent artefacts govern every health-record exchange in India. DPDP treats health data as personal data, with heightened safeguards expected. The agent must not give diagnoses. Keep PHI out of general memory, use per-tenant encryption and keep auditable access logs. Clinical-decision-support features may count as medical devices (FDA SaMD / CDSCO).

### 3.7 Marketing

Reference products: platform-native automation (Meta **Advantage+**, Google **AI Max**; Google delayed
auto-migrating DSA to AI Max to Feb 2027 [3rd-party]), **HubSpot Breeze / Agent Hub** (public beta
Jul 23, 2026; prospecting and customer agents moved to **outcome pricing**, $1 per qualified lead and
$0.50 per resolved conversation [3rd-party]), Viktor for Media Buyers.

| # | Job |
|---|---|
| 1 | Cross-channel performance reporting (Meta, Google, LinkedIn, GA4 → one report with anomalies). |
| 2 | Budget pacing and reallocation proposals; pause underperforming ads (rule-bounded). |
| 3 | Creative variant generation and testing within brand guidelines. |
| 4 | SEO/content: briefs, drafts, internal linking, refreshing decaying pages. |
| 5 | Social scheduling and community response drafts. |
| 6 | Lifecycle/email campaigns: segmentation, copy, A/B setup. |
| 7 | Competitive monitoring (ads libraries, pricing pages). |

- **Integrations:** Meta/Google/LinkedIn Ads, GA4, Search Console, HubSpot/Marketo/Braze, CMS (WordPress, Webflow), social schedulers, DAM, Looker/Sheets.
- **Human approvals:** spend increases above a cap, publishing any external content, new audiences built from first-party data, and claims about competitors or health/finance.
- **Guardrails:** brand and claims compliance (ASCI codes in India; FTC endorsement rules in the US). Consent for data used in targeting (DPDP, GDPR). AI-generated content labelling where required (EU AI Act Art. 50 from Aug 2026). Hard spend caps enforced *outside* the LLM.

### 3.8 Sales (SDR)

Reference products: 11x (Alice; ~$45k/yr entry [3rd-party]), Artisan (Ava), Salesforce **Agentforce
SDR** ($2 per conversation or $0.10 per action [3rd-party]), Regie.ai, Amplemarket, Unify. Independent
evidence is thin. SaaStr's six-month Artisan run reported 19,847 messages at a **6.7% response rate**
but heavy human babysitting. Deliverability and brand safety are the main failure modes.

| # | Job |
|---|---|
| 1 | ICP list building and enrichment (Clay, Apollo, ZoomInfo), with intent signals. |
| 2 | Account and contact research briefs. |
| 3 | Personalised multi-step sequences (email, LinkedIn tasks) with reply handling. |
| 4 | Inbound lead qualification and instant meeting booking. |
| 5 | CRM hygiene: log activity, dedupe, update stages. |
| 6 | Meeting prep and post-call follow-ups (from call recordings). |
| 7 | Pipeline reviews and deal-risk flags for managers. |

- **Integrations:** CRM (Salesforce, HubSpot, Zoho CRM — strong in India), enrichment, email (Gmail/Outlook) with deliverability tooling (warmup, domain rotation), LinkedIn (manual tasks only; automation violates its ToS), calendar, call recorders (Gong, Fireflies), WhatsApp Business (India).
- **Human approvals:** first sends to new segments, all sends early in rollout, pricing/discount statements, contract terms, and anything to enterprise strategic accounts.
- **Guardrails:** CAN-SPAM/GDPR/DPDP (lawful basis, opt-out). India **TRAI TCCCPR** for calls/SMS (DLT registration, DND). WhatsApp opt-in rules. Sending-volume caps per domain. No impersonating a human when asked. Agentforce's selling point is inheriting CRM permissions.

---

## 4. Where Anvita can be better

1. **Integration supply-chain security as a headline feature.** The Pipedream breach (Dec 2026) took
   down Viktor's integrations and exposed static API keys across aggregator customers. Offer Anvita
   as *"no static third-party keys"*: our own token vault (KMS/HSM-backed), short-lived OAuth with
   least-privilege scopes, per-tenant isolation, aggregator use only as a fallback, a published
   sub-processor list, and a **kill switch plus bulk rotation** per integration. Publish an
   incident-response SLA.
2. **Governed autonomy that ships by default rather than as an enterprise add-on.** Viktor's RBAC, audit
   logs and SSO sit behind Enterprise, and its SOC 2 Type II and ISO 27001 are still in progress. Make
   RBAC, per-user act-as identity, payload-preview approvals, spend caps and audit export part of
   **every** plan. Also target SOC 2 Type II, ISO 27001 *and* ISO 42001, since Ema's 42001 is a
   differentiator Viktor lacks.
3. **Chat-to-governed-Worker path with evals.** Neither product closes the loop: Viktor has no
   builder, and Ema has no ambient chat sandbox. Anvita can let a chat task become a versioned
   Worker, with evals generated automatically from the chat history and simulated side effects (Ema's
   best idea), and promote it under approval.
4. **India-native compliance stack.** No competitor has GST/TDS/ITR, DPDP or CERT-In depth. Build:
   - a GSP/ASP partnership for GSTR-1/1A/3B and IMS, and an ERI registration for ITR;
   - Tally, Zoho Books and Busy connectors;
   - the new Income-tax Act 2025 form set (138/140/143/144);
   - a DPDP toolkit (notices, rights requests, breach workflow aligned to the Nov 2026 and May 2027
     dates);
   - a CERT-In 6-hour incident playbook;
   - an **India data region** and an India-hosted model option for BFSI and health.
5. **Human-filing boundary built in.** Make "agent prepares, human files with EVC/DSC" a native
   approval type that carries the evidence pack and CA sign-off. This is legally correct for GSTN,
   income tax and TRACES, and it builds trust.
6. **India channels and languages:** WhatsApp Business as a first-class channel, Indic-language chat
   and voice (Hindi plus regional languages), and UPI-aware finance flows. Neither Viktor nor Ema
   offers these.
7. **Predictable pricing that combines credits and outcomes.** Viktor's credits are now transparent
   but still variable. Ema's outcome pricing is opaque and sales-led. Offer self-serve credits with
   hard caps, plus optional **per-outcome prices** for certified vertical Workers (e.g. "per GSTR-2B
   reconciliation", "per questionnaire"), measured with Custom-Events-style telemetry.
8. **Vertical Worker packs with regulatory guardrails encoded:** SOC triage, compliance evidence, GST
   reconciliation, AP and expense audit, and ABDM-ready intake. Each ships with default approval
   policies and the guardrails from §3 as non-bypassable policy (enforced outside the LLM).
9. **Governance of the agent itself.** Drata is building "AI Agent Governance" to monitor agents from
   outside. Anvita can ship that evidence natively: per-action logs mapped to SOC 2 / ISO 42001
   controls, exportable to Vanta, Drata or Sprinto.

---

## Sources

**Viktor**
- https://viktor.com/changelog · https://viktor.com/changelog/page/3 · https://viktor.com/security · https://viktor.com/enterprise · https://viktor.com/startups · https://viktor.com/blog/how-to-run-security-due-diligence-on-an-ai-employee · https://viktor.com/help/category/security-data-partnership/security-and-compliance
- https://status.viktor.com/ · https://x.com/frydwia/status/2118358912873140411 · https://agihunt.info/en/e/1a1ac52604d2e164ffb0c421341 · https://www.aiagentslist.io/agents/viktor · https://pricingsaas.com/companies/viktor/diffs/2026W46 · https://saascrmreview.com/viktor-review/ · https://coldiq.com/university/viktor/is-viktor-safe · https://slack.com/marketplace/A0A2VN5TR5K-viktor · https://sanafai.com/blog/viktor-pricing
- https://siliconangle.com/2026/12/07/ai-employee-startup-viktor-bags-100m-in-fresh-funding/ · https://thenextweb.com/news/viktor-ai-employee-100m-series-b-2b-valuation-dst-global · https://techfundingnews.com/viktor-100m-series-b-dst-global-2b-valuation/ · https://www.reworked.co/digital-workplace/viktor-raises-100m-series-b-launches-jobs-agent/ · https://www.finsmes.com/2026/12/viktor-com-raises-100m-in-funding.html · https://magica.com/news/viktor-series-b-two-billion-valuation-jobs · https://fortune.com/2026/05/19/viktor-ai-startup-raises-75-million-for-virtual-coworker-exclusive/

**Pipedream incident**
- https://www.stepsecurity.io/blog/pipedream-security-incident · https://i10x.ai/news/pipedream-breach-api-keys-perplexity-computer-slack-what-to-rotate · https://fourweekmba.com/ai-pipedream-an-ai-agent-connector-says-hackers-took-api-keys/ · https://www.get-ryze.ai/blog/pipedream-breach

**Ema**
- https://builder.ema.ai/v2/release-notes · https://builder.ema.ai/v2/release-notes/archive-july-2026 · https://builder.ema.ai/v2/ema-mcp · https://builder.ema.ai/builder/v2/builder-guides/voice-ai-employee · https://www.ema.ai/autopilot · https://www.ema.ai/blog/product/prove-your-ai-employees-work-before-go-live-evals-and-observability · https://www.ema.ai/compare/ema-vs-moveworks · https://ema.ai/
- https://techintelpro.com/news/ai/enterprise-ai/ema-launches-hr-it-and-finance-hub-for-ai-employees-platform · https://enterprisedna.co/resources/news/ema-ai-employees-hr-it-finance-hub-enterprise-september-2026 · https://capital.com/en-eu/news/ema-and-the-josh-bersin-company-partner-to-bring-galileo · https://www.reworked.co/talent-management/ema-wants-to-take-on-the-enterprise-giants-with-its-autonomous-agents/ · https://www.getmacha.com/blog/ema-ai-complete-guide · https://www.eesel.ai/blog/ema-ai-alternatives

**India tax & regulation**
- https://cleartax.in/s/hard-locking-in-gstr-3b · https://taxguru.in/wp-content/uploads/2026/12/bcas-seeks-relief-from-gstr-3b-hard-locking-and-gst-return-rectification-limits.pdf · https://www.caclubindia.com/articles/the-portal-will-block-you-a-cas-survival-guide-to-itc-reconciliation-after-gstr3b-hardlocking-54858.asp · https://cleartax.in/s/ai-itc-matching · https://cleartax.in/s/gsp-gst-suvidha-provider · https://tallysolutions.com/gst/gsp-selection-tallyprime/
- https://www.mahagst.gov.in/public/uploads/gstnadvisory/1760531580_293%20Advisory%20Time%20Limit%20for%20Reporting%20e%20Invoice%20on%20the%20IRP%20Portal%20%20Lowering%20of%20Threshold%20to%20AATO%2010%20Crores%20and%20Above.pdf · https://tallysolutions.com/accounting/e-invoicing-rules-in-india/
- https://www.incometax.gov.in/iec/foportal/help/eri/servicesavailable · https://www.businesstoday.in/amp/personal-finance/tax/story/how-the-income-tax-departments-assisted-filing-feature-lets-taxpayers-authorise-cas-without-sharing-passwords-541543-2026-07-07 · https://tinpan.proteantech.in/downloads/e-tds/eTDS-download-regular.html · https://taxguru.in/income-tax/tds-rpu-fvu-1-2-forms-138-140-143-144.html
- https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf · https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months · https://chambers.com/practice-guides/guides/cybersecurity-2026/india · https://www.mondaq.com/india/new-technology/1796910/cert-ins-ai-cybersecurity-blueprint · https://www.indusface.com/blog/decoding-sebis-cscrf/
- https://abdm.gov.in:8081/uploads/HIP_HIU_Guidelines_f85df336ec.pdf · https://chambers.com/practice-guides/guides/digital-healthcare-2026/india/trends-and-developments

**Global regulation**
- https://www.gibsondunn.com/eu-ai-act-omnibus-agreement · https://www.orrick.com/ja-JP/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes · https://www.fiercehealthcare.com/health-tech/feds-push-back-hipaa-security-rule-overhaul-july-2027 · https://hklaw.com/en/insights/publications/2026/07/hipaa-security-rule-amendments-now-projected-for-july-2027 · https://www.cms.gov/files/document/fact-sheet-cms-interoperability-and-prior-authorization-final-rule-cms-0057-f.pdf · https://www.cms.gov/prior-authorization-api · https://www.calcpa.org/whats-happening/articles/ai-standard-setting-regulation-in-audit-part-1 · https://www.mindbridge.ai/?p=16725

**Vertical benchmarks**
- Security: https://techcommunity.microsoft.com/t5/microsoft-defender-xdr-blog/security-copilot-in-defender-empowering-the-soc-with-assistive/ba-p/4503047 · https://www.microsoft.com/en-us/security/blog/2025/03/24/microsoft-unveils-microsoft-security-copilot-agents-and-new-protections-for-ai/ · https://cloud.google.com/security/resources/agentic-soc · https://paloaltonetworks.com/cyberpedia/ai-soc-tools-comparison · https://www.vectra.ai/topics/agentic-soc · https://www.helpnetsecurity.com/2026/03/24/stellar-cyber-agentic-ai-for-soc/
- Compliance: https://vanta.com/compare/drata · https://www.vanta.com/resources/how-vanta-ai-agent-transforms-compliance-work · https://drata.com/about/news/drata-extends-trust-management-platform-to-continuously-monitor-and-govern-ai-agents · https://drata.com/about/news/drata-expands-trust-management-platform-to-support-governance-of-enterprise-ai-agents
- HRMS: https://darwinbox.com/blog/10-best-ai-agent-platforms-hr-teams · https://diginomica.com/evolution-action-darwinbox-rapidly-develops-agentic-ai-mass · https://resources.rework.com/tools/ai-agents/best-ai-agents-for-hr-2026
- Finance: https://ramp.com/blog/accounting-agent-launch · https://ramp.com/blog/ramp-ap-agents-announcement · https://www.cpapracticeadvisor.com/2026/02/12/ramp-unveils-accounting-agent-to-streamline-bookkeeping/177952/ · https://resources.rework.com/tools/ai-agents/best-ai-agents-for-finance-2026 · https://kpmg.com/kpmg-us/content/dam/kpmg/pdf/2026/revolutionizing-internal-controls.pdf
- Healthcare: https://www.fiercehealthcare.com/ai-and-machine-learning/jpm26-abridge-teams-availity-scale-real-time-prior-authorization · https://fiercehealthcare.com/health-tech/highmark-health-taps-abridge-build-real-time-prior-authorization-using-ai · https://resources.rework.com/tools/ai-agents/best-ai-agents-for-healthcare-2026 · https://www.mckinsey.com/industries/healthcare/our-insights/ambient-scribing-at-the-crossroads-what-comes-next · https://dev.to/mr_manushukla/abdm-hip-integration-in-2026-fhir-r4-abha-linking-and-nabh-6th-edition-readiness-50i4
- Marketing: https://resources.rework.com/tools/ai-agents/best-ai-agents-for-marketing-2026 · https://resources.rework.com/tools/ai-agents/best-ai-agents-for-paid-ads-2026 · https://supermetrics.com/blog/ai-agents-for-marketing
- Sales: https://www.saastr.com/6-months-of-ai-sdrs-whats-worked · https://www.amplemarket.com/blog/best-ai-sales-agents · https://resources.rework.com/tools/ai-agents/11x-vs-artisan · https://www.constellationr.com/research/constellation-shortlisttm-ai-powered-virtual-sdr-agents
