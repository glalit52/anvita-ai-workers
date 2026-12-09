# Anvita API contract (v1)

All endpoints are under `/v1`, JSON in/out, `Authorization: Bearer <access token | anv_live_ API key>` and
`X-Workspace-Id: <uuid>` (optional for API keys; defaults to the user's first workspace for JWTs).
Errors: `{"error": {"code": "...", "message": "...", "fields"?: [...]}}`. Times are ISO-8601 UTC.
Roles: owner > admin > builder > member > viewer. "≥builder" means that role or higher.

## Implemented (core + runtime)
| Method & path | Role | Notes |
|---|---|---|
| POST /auth/signup `{name,email,password,workspace_name,region}` | public | → `{access_token, refresh_token, expires_in}` |
| POST /auth/login `{email,password}` · POST /auth/refresh `{refresh_token}` · POST /auth/logout | public / any | refresh tokens rotate (single use) |
| GET /auth/me | any user | `{user, memberships:[{workspace, role}]}` |
| POST /auth/accept-invite `{token,password}` | public | |
| GET /workspace | any | `{id,name,slug,region,plan,credits_total,credits_used}` |
| GET /members · POST /members `{name,email,role}` · PATCH /members/{id} `{role}` · DELETE /members/{id} | any / ≥admin | invite returns `invite_token` |
| GET/POST /api-keys · DELETE /api-keys/{id} | ≥admin | secret returned once |
| GET /audit?limit&before&action · GET /audit/verify · GET /audit/export.csv | ≥admin | hash-chained |
| GET /threads · POST /threads `{title?, agent_id?}` · GET/PATCH/DELETE /threads/{id} | ≥member | detail includes `messages[{id,role,run_id,blocks,created_at}]` |
| POST /threads/{id}/messages `{text, attachments?:[{name,size,type:"text",text}]}` | ≥member | 202 → Run; 409 if a run is in progress |
| GET /runs/{id} · GET /runs/{id}/steps · POST /runs/{id}/cancel | any | |
| GET /runs/{id}/events | any | SSE; events: run.started, text.delta, thinking.delta, tool.started, step.updated, approval.requested, connect.required, artifact.created, run.paused, run.finished, run.failed, run.cancelled. Reconnect with `Last-Event-ID`. |
| GET /artifacts/{id} | any | file download |
| GET /approvals?status · GET /approvals/count · POST /approvals/{id}/decision `{decision: approved\|rejected, edited_payload?, note?}` | any / approver_role | resumes the run when its last approval is decided |
| GET /connections · POST /connections `{app_id, scope, credentials, shared_with, meta}` · DELETE /connections/{id} | ≥member | credentials encrypted, never returned; resumes runs waiting on that app |

Message `blocks` mirror the frontend `ChatBlock` union: `text`, `steps` (`{steps:[{id,label,kind,status,appId?,detail?,durationMs?}]}`), `approval` (`{approvalId}`), `connect` (`{appId,status}`), `artifact` (`{artifact:{id,kind,title,subtitle,size}}`), `sources` (`{sources:[{title,appId}]}`), `attachments`.

## Catalog (owner: catalog module)
| GET /catalog | any | `[{id,name,department,summary,emoji,color,interaction,frameworks,integrations,starter_tasks,tools,guardrails}]` |
| GET /catalog/{id} | any | above + `workflow`, `evals`, `policies` |
| POST /catalog/{id}/hire `{name?}` | ≥builder | → WorkerOut; creates a draft Worker from the agent (graph, settings), seeds its policies (skip names that exist) and eval cases |

## Workers (owner: workflows module)
`WorkerOut = {id,name,description,emoji,color,interaction,status,agent_id,graph:{nodes,edges},settings,version,pinned,created_at,updated_at}`
| GET /workers · POST /workers `{name, description?, emoji?, color?, interaction?, agent_id?, graph?, settings?}` | any / ≥builder | |
| GET/PATCH/DELETE /workers/{id} | any / ≥builder | PATCH accepts any WorkerOut field except id/version |
| POST /workers/{id}/duplicate | ≥builder | |
| POST /workers/{id}/publish `{notes?, traffic_percent?}` · GET /workers/{id}/versions · POST /workers/{id}/rollback `{version}` | ≥builder | publish runs the eval gate (≥90% pass when evals exist) |
| POST /workers/{id}/runs `{input:{}}` · GET /workers/{id}/runs | ≥member / any | executes the graph; agent nodes use the Worker's catalog agent |
| GET/POST /workers/{id}/triggers `{kind: cron\|webhook, config}` · DELETE /triggers/{id} | ≥builder | webhook create returns `secret` once |
| POST /hooks/{trigger_id} | public, HMAC | header `X-Anvita-Signature: sha256=<hex hmac of body>` |
| GET/POST /workers/{id}/evals `{input,expected,category}` · DELETE /evals/{id} · POST /workers/{id}/evals/run | ≥builder | run → `{passed,total,results:[...]}` |
| GET /workers/{id}/queue?status · PATCH /queue/{id} `{status?, data?}` | any / ≥member | |

## Knowledge, memory, governance (owner: knowledge module)
| GET/POST /knowledge-bases `{name,description}` · PATCH/DELETE /knowledge-bases/{id} | any / ≥builder | |
| POST /knowledge-bases/{id}/documents (multipart `file`, or JSON `{title,text}` / `{title,url}`) · GET /knowledge-bases/{id}/documents · DELETE /documents/{id} | ≥builder | txt, md, csv, pdf, html |
| GET /knowledge/search?q&kb_id | any | `{results:[{n,title,source,excerpt,document_id}]}` |
| GET/POST /memories `{scope,type,content}` · PATCH/DELETE /memories/{id} | ≥member | |
| GET/POST /skills `{name,description,instructions,tools}` · DELETE /skills/{id} | any / ≥builder | |
| GET/POST /policies · PATCH/DELETE /policies/{id} | any / ≥admin | builtin policies can't be deleted or disabled |
| GET /usage/summary?days=30 | ≥admin | `{credits_total,credits_used,by_day:[{day,credits,runs}],by_agent:[{agent_id,credits,runs}]}` |
| GET /notifications · POST /notifications/read `{ids?}` | any | |
