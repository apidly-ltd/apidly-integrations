import { type FetchFunction, tool, type Tool } from '@ai-sdk/provider-utils';
import { z } from 'zod';
import { loadApidlyApiKey, resolveApiUrl } from './apidly-provider.js';
import { VERSION } from './version.js';

export interface ApidlyToolsSettings {
  /** Apidly API key. Defaults to `APIDLY_API_KEY`. Use the narrowest scope that works. */
  apiKey?: string;
  /** Origin of the Apidly API. Defaults to `APIDLY_API_URL` or `https://apidly.com`. */
  apiUrl?: string;
  /** Custom fetch implementation. */
  fetch?: FetchFunction;
  /** Add `createServer`. Off by default. */
  allowCreate?: boolean;
  /** Add `stopServer`. On by default. */
  allowStop?: boolean;
  /** Add `deleteServer`. Off by default. */
  allowDelete?: boolean;
  /** The highest spend cap (USD) the model may set per server. Default 25. */
  maxSpendCapUsd?: number;
  /** The longest runtime (hours) the model may set per server. Default 8. */
  maxRuntimeHours?: number;
  /** Ask the user before `createServer` and `deleteServer` run (AI SDK tool approval). Default true. */
  requireApproval?: boolean;
}

/** Where limit and balance refusals are explained. */
export const LIMIT_DOCS_URL = 'https://apidly.com/docs/agent-errors-and-retries#stop-and-ask-a-person';

/** Codes of a launch refused by a limit or the balance. A person changes these outside the agent, so never retry. */
export const LIMIT_ERROR_CODES = {
  key_limit_reached: 'key',
  member_limit_reached: 'member',
  budget_reached: 'budget',
  hard_limit_reached: 'spending',
  insufficient_balance: 'balance',
  owner_debt_elsewhere: 'balance',
} as const;

export type LimitKind = (typeof LIMIT_ERROR_CODES)[keyof typeof LIMIT_ERROR_CODES];

const LIMIT_WHICH: Record<LimitKind, string> = {
  key: "This key's monthly spending limit is used up.",
  member: "The team member's monthly spending limit is used up.",
  budget: "The organization's monthly budget is used up.",
  spending: 'A spending limit that was set would be exceeded.',
  balance: 'The balance does not cover this.',
};

function limitKindOf(code: string | undefined): LimitKind | null {
  return code && Object.hasOwn(LIMIT_ERROR_CODES, code) ? LIMIT_ERROR_CODES[code as keyof typeof LIMIT_ERROR_CODES] : null;
}

/** True when `err` is an Apidly answer that refused a launch because of a limit or the balance. Stop and report; never retry. */
export function isLimitError(err: unknown): boolean {
  return err instanceof ApidlyApiError && err.isLimit;
}

export class ApidlyApiError extends Error {
  /** Which limit was reached, or `null` for any other error. */
  readonly limitKind: LimitKind | null;
  constructor(
    readonly status: number,
    readonly code: string | undefined,
    message: string,
  ) {
    const kind = limitKindOf(code);
    super(
      `Apidly API error ${status} (${code ?? 'unknown'}): ${message}` +
        (kind
          ? ` ${LIMIT_WHICH[kind]} Do not retry: a person sets this limit outside the agent. Stop and ask a person to raise it or add credit. Docs: ${LIMIT_DOCS_URL}`
          : ''),
    );
    this.name = 'ApidlyApiError';
    this.limitKind = kind;
  }
  /** True for a launch refused by a limit or the balance. Never retried. */
  get isLimit(): boolean {
    return this.limitKind !== null;
  }
}

type Query = Record<string, string | number | boolean | undefined>;

function pick<T extends Record<string, unknown>>(obj: T | undefined, keys: readonly string[]) {
  const out: Record<string, unknown> = {};
  if (!obj) return out;
  for (const k of keys) if (k in obj) out[k] = obj[k];
  return out;
}

const PLAN_KEYS = ['id', 'name', 'gpuModel', 'gpuCount', 'vramGb', 'vcpus', 'ramGb', 'hourlyPriceUsd', 'availability'];
const SERVER_KEYS = ['id', 'label', 'status', 'planId', 'templateId', 'pricing', 'createdAt', 'statusMessage'];
const TEMPLATE_KEYS = ['id', 'name', 'slug', 'description', 'kind'];

const serverId = z
  .string()
  .regex(/^[A-Za-z0-9_-]+$/, 'Invalid server id')
  .describe('The Apidly server id.');


const usd = (micros: unknown): number => Number(micros) / 1_000_000;

/** Limit, used and left in USD from micros. No limit set (null) is `limitUsd: null`; it is never a guess. */
function room(limit: unknown, used: unknown): Record<string, unknown> {
  const u = BigInt((used ?? 0) as string | number);
  if (limit === null || limit === undefined) return { known: true, limitUsd: null, usedUsd: usd(u), leftUsd: null };
  const l = BigInt(limit as string | number);
  return { known: true, limitUsd: usd(l), usedUsd: usd(u), leftUsd: usd(l > u ? l - u : 0n), reached: u >= l };
}

function unknownWhy(e: unknown): string {
  if (e instanceof ApidlyApiError && e.status === 403) return 'this key may not read it';
  if (e instanceof ApidlyApiError && e.code === 'feature_unavailable') return 'switched off on the platform';
  throw e;
}

type Request = ReturnType<typeof createApidlyClient>;

/** One read of every spending limit in reach of this key. A part the key may not read is `known: false` with the reason, never "unlimited". */
export async function readSpendStatus(request: Request): Promise<Record<string, unknown>> {
  const me = await request('GET', '/me');
  const k = me?.key ?? {};
  if (k.kind === 'server') {
    return {
      key: { kind: 'server', prefix: k.prefix ?? null, server: me?.server ?? null },
      note: 'A per-server token reads only its own server: it launches nothing, so no spending limit applies to it.',
    };
  }
  const permissions = Array.isArray(k.permissions) ? k.permissions : [];
  let keyLimit: Record<string, unknown> = {
    known: false,
    reason: "the API did not report this key's limit (spending limits may be off); the console shows it under API keys",
  };
  let memberLimit: Record<string, unknown> = {
    known: false,
    reason: "the API did not report the member's limit (spending limits may be off)",
  };
  if ('monthlyLimitMicros' in k) {
    keyLimit = room(k.monthlyLimitMicros, k.monthToDateMicros);
    if (me?.member) memberLimit = room(me.member.monthlyLimitMicros, me.member.monthToDateMicros);
  }
  let budget: Record<string, unknown>;
  try {
    const s = (await request('GET', '/budget/status'))?.status ?? {};
    budget = {
      ...room(s.budgetMicros, s.spentMicros),
      month: s.month ?? null,
      level: s.level ?? null,
      percent: s.percent ?? null,
      stopsServersAtBudget: Boolean(s.hardStop),
    };
  } catch (e) {
    budget = { known: false, reason: unknownWhy(e) };
  }
  const b = me?.balance ?? {};
  return {
    key: {
      id: k.id ?? null,
      name: k.name ?? null,
      prefix: k.prefix ?? null,
      scope: k.scope ?? null,
      permissions,
      expiresAt: k.expiresAt ?? null,
      monthlyLimit: keyLimit,
    },
    member: { monthlyLimit: memberLimit },
    organization: {
      balanceUsd: b.balanceMicros === undefined ? null : usd(b.balanceMicros),
      monthToDateUsd: b.monthToDateMicros === undefined ? null : usd(b.monthToDateMicros),
      runwayHours: b.runwayHours ?? null,
      monthlyBudget: budget,
    },
    note: 'Limits are checked about every minute; once a limit is reached, new launches are refused. An agent cannot raise any of them.',
  };
}

/** A small client for `/api/v1`, used by the tools. */
export function createApidlyClient(settings: Pick<ApidlyToolsSettings, 'apiKey' | 'apiUrl' | 'fetch'> = {}) {
  const fetchImpl = settings.fetch ?? globalThis.fetch;
  return async function request(
    method: string,
    path: string,
    { query, body, idempotent }: { query?: Query; body?: unknown; idempotent?: boolean } = {},
  ): Promise<any> {
    const url = new URL(`${resolveApiUrl(settings.apiUrl)}/api/v1${path}`);
    for (const [k, v] of Object.entries(query ?? {})) if (v !== undefined) url.searchParams.set(k, String(v));
    const headers: Record<string, string> = {
      authorization: `Bearer ${loadApidlyApiKey(settings.apiKey)}`,
      accept: 'application/json',
      'user-agent': `ai-sdk/apidly/${VERSION}`,
    };
    if (body !== undefined) headers['content-type'] = 'application/json';
    if (idempotent) headers['idempotency-key'] = crypto.randomUUID();
    const res = await fetchImpl(url.toString(), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await res.text();
    let data: any;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = null;
    }
    if (!res.ok) {
      const err = data?.error;
      if (err && typeof err === 'object') throw new ApidlyApiError(res.status, err.code, String(err.message ?? ''));
      throw new ApidlyApiError(res.status, undefined, text.slice(0, 300));
    }
    return data;
  };
}

/**
 * Tools that let a model find GPU plans and templates, list servers, check the budget and,
 * only when allowed, start servers with a required spend cap and runtime limit, stop or delete them.
 */
export function apidlyTools(settings: ApidlyToolsSettings = {}): Record<string, Tool> {
  const request = createApidlyClient(settings);
  const maxCap = settings.maxSpendCapUsd ?? 25;
  const maxHours = settings.maxRuntimeHours ?? 8;
  const approval = settings.requireApproval ?? true;

  const tools: Record<string, Tool> = {
    listPlans: tool({
      description:
        'Find Apidly GPU server plans: plan id, GPU model, GPU count, VRAM, hourly price in USD, availability. Use a plan id with createServer.',
      inputSchema: z.object({
        gpu: z.string().optional().describe("GPU model, e.g. 'RTX 4090' or 'H100'."),
        minVramGb: z.number().optional().describe('Least VRAM per GPU, in GB.'),
        maxPriceUsd: z.number().optional().describe('Highest hourly price in USD.'),
        region: z.enum(['na', 'eu', 'ap', 'other']).optional(),
        sort: z.enum(['recommended', 'price', 'perf', 'perf_per_dollar', 'vram']).optional(),
        limit: z.number().int().min(1).max(50).default(10),
      }),
      execute: async ({ gpu, minVramGb, maxPriceUsd, region, sort, limit }) => {
        const data = await request('GET', '/plans', {
          query: { gpu, minVramGb, maxPriceUsd, region, sort, limit },
        });
        return { plans: (data?.plans ?? []).map((p: any) => pick(p, PLAN_KEYS)) };
      },
    }),
    listTemplates: tool({
      description: 'List Apidly templates (for example PyTorch, vLLM, ComfyUI, Jupyter). Use a template id with createServer.',
      inputSchema: z.object({ limit: z.number().int().min(1).max(100).default(20) }),
      execute: async ({ limit }) => {
        const data = await request('GET', '/templates', { query: { limit } });
        return { templates: (data?.templates ?? []).map((t: any) => pick(t, TEMPLATE_KEYS)) };
      },
    }),
    listServers: tool({
      description: 'List your Apidly GPU servers with id, label, status, plan and creation time.',
      inputSchema: z.object({ limit: z.number().int().min(1).max(100).default(20) }),
      execute: async ({ limit }) => {
        const data = await request('GET', '/servers', { query: { limit } });
        return { servers: (data?.servers ?? []).map((s: any) => pick(s, SERVER_KEYS)) };
      },
    }),
    budgetStatus: tool({
      description:
        "This month's Apidly spend against the monthly budget: level (ok, warn, critical, reached), percent used, hard stop. Check it before starting servers.",
      inputSchema: z.object({}),
      execute: async () => request('GET', '/budget/status'),
    }),
    spendStatus: tool({
      description:
        "Read the room left to spend before launching anything (read-only): this key's scope, its monthly spending limit and what it used this month, the same for the member the key acts as, the organization's monthly budget and spend, and the balance. Each limit comes with the amount left (null when no limit is set). A part the key may not read is reported as unknown with the reason, never as unlimited. Nothing here can be raised by an agent.",
      inputSchema: z.object({}),
      execute: async () => readSpendStatus(request),
    }),
  };

  if (settings.allowCreate) {
    tools.createServer = tool({
      description:
        'Start an Apidly GPU server. Costs money: billed per second while it runs. spendCapUsd and maxRuntimeHours are required; the server stops by itself when either is reached.',
      inputSchema: z.object({
        planId: z.string().describe('Plan id from listPlans.'),
        templateId: z.string().describe('Template id from listTemplates.'),
        label: z.string().min(1).max(64).describe('A short name for the server.'),
        spendCapUsd: z.number().positive().max(maxCap).describe(`Stop once it has cost this much (USD, at most ${maxCap}).`),
        maxRuntimeHours: z.number().positive().max(maxHours).describe(`Stop after this many hours (at most ${maxHours}).`),
        diskGb: z.number().int().min(10).max(2000).default(50),
        sshKeyIds: z.array(z.string()).default([]),
      }),
      needsApproval: approval,
      execute: async ({ planId, templateId, label, spendCapUsd, maxRuntimeHours, diskGb, sshKeyIds }) => {
        if (spendCapUsd > maxCap || maxRuntimeHours > maxHours) {
          throw new Error(`Refused: the limits are ${maxCap} USD and ${maxHours} hours per server.`);
        }
        const data = await request('POST', '/servers', {
          idempotent: true,
          body: {
            planId,
            templateId,
            label,
            diskGb,
            sshKeyIds,
            env: {},
            automation: { spendCapCents: Math.round(spendCapUsd * 100), maxRuntimeHours },
          },
        });
        return {
          server: data?.server ? pick(data.server, SERVER_KEYS) : null,
          deployment: pick(data?.deployment, ['id', 'status']),
          automation: data?.automation ?? null,
        };
      },
    });
  }
  if (settings.allowStop ?? true) {
    tools.stopServer = tool({
      description: 'Stop a running Apidly GPU server. Compute billing ends; the disk is kept and billed.',
      inputSchema: z.object({ serverId }),
      execute: async ({ serverId: id }) => request('POST', `/servers/${id}/stop`),
    });
  }
  if (settings.allowDelete) {
    tools.deleteServer = tool({
      description: 'Delete an Apidly GPU server and its disk. Cannot be undone. All billing for it ends.',
      inputSchema: z.object({ serverId }),
      needsApproval: approval,
      execute: async ({ serverId: id }) => request('DELETE', `/servers/${id}`),
    });
  }
  return tools;
}
