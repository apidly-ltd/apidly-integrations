import { describe, expect, it, vi } from 'vitest';
import { ApidlyApiError, apidlyTools, isLimitError, LIMIT_DOCS_URL } from '../src/index.js';

type Call = { method: string; url: URL; headers: Record<string, string>; body: any };

function mock(status = 200, payload: unknown = {}) {
  const calls: Call[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const headers: Record<string, string> = {};
    new Headers(init?.headers as HeadersInit).forEach((v, k) => (headers[k] = v));
    calls.push({ method: init?.method ?? 'GET', url: new URL(String(input)), headers, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    return new Response(JSON.stringify(payload), { status, headers: { 'content-type': 'application/json' } });
  });
  return { fetch: fetch as unknown as typeof globalThis.fetch, calls };
}

const opts = { toolCallId: '1', messages: [] } as any;

async function run(t: any, input: unknown) {
  const parsed = await t.inputSchema.parseAsync(input);
  return t.execute(parsed, opts);
}

describe('apidlyTools', () => {
  it('is read-only by default', () => {
    const tools = apidlyTools({ apiKey: 'k' });
    expect(Object.keys(tools)).toEqual(['listPlans', 'listTemplates', 'listServers', 'budgetStatus', 'spendStatus', 'stopServer']);
  });

  it('listPlans maps filters and trims output', async () => {
    const { fetch, calls } = mock(200, {
      plans: [{ id: 'pl_1', name: '1x RTX 4090', gpuModel: 'RTX 4090', gpuCount: 1, vramGb: 24, hourlyPriceUsd: '0.40', availability: 'high', hourlyPriceMicros: '400000' }],
    });
    const { listPlans } = apidlyTools({ apiKey: 'test-key', fetch });
    const out = await run(listPlans, { gpu: 'RTX 4090', minVramGb: 24, limit: 3 });
    expect(calls[0].method).toBe('GET');
    expect(calls[0].url.pathname).toBe('/api/v1/plans');
    expect(Object.fromEntries(calls[0].url.searchParams)).toEqual({ gpu: 'RTX 4090', minVramGb: '24', limit: '3' });
    expect(calls[0].headers.authorization).toBe('Bearer test-key');
    expect(calls[0].headers['idempotency-key']).toBeUndefined();
    expect(calls[0].headers['user-agent']).toBe('ai-sdk/apidly/0.1.0');
    expect(out).toEqual({ plans: [{ id: 'pl_1', name: '1x RTX 4090', gpuModel: 'RTX 4090', gpuCount: 1, vramGb: 24, hourlyPriceUsd: '0.40', availability: 'high' }] });
  });

  it('createServer sends the spend cap, runtime limit and an idempotency key, and needs approval', async () => {
    const { fetch, calls } = mock(200, { server: null, deployment: { id: 'dep_1', status: 'pending_review' }, automation: { saved: true } });
    const { createServer } = apidlyTools({ apiKey: 'k', fetch, allowCreate: true });
    expect(createServer.needsApproval).toBe(true);
    const out = await run(createServer, { planId: 'pl_1', templateId: 'tpl', label: 'agent', spendCapUsd: 5, maxRuntimeHours: 2 });
    expect(calls[0].method).toBe('POST');
    expect(calls[0].url.pathname).toBe('/api/v1/servers');
    expect(calls[0].body.automation).toEqual({ spendCapCents: 500, maxRuntimeHours: 2 });
    expect(calls[0].body.diskGb).toBe(50);
    expect(calls[0].headers['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/);
    expect(out).toEqual({ server: null, deployment: { id: 'dep_1', status: 'pending_review' }, automation: { saved: true } });
  });

  it('createServer schema rejects caps above the ceilings and missing caps', async () => {
    const { fetch, calls } = mock();
    const { createServer } = apidlyTools({ apiKey: 'k', fetch, allowCreate: true, maxSpendCapUsd: 10, maxRuntimeHours: 4 });
    const schema = createServer.inputSchema as any;
    expect(schema.safeParse({ planId: 'p', templateId: 't', label: 'x', spendCapUsd: 11, maxRuntimeHours: 1 }).success).toBe(false);
    expect(schema.safeParse({ planId: 'p', templateId: 't', label: 'x', spendCapUsd: 1, maxRuntimeHours: 5 }).success).toBe(false);
    expect(schema.safeParse({ planId: 'p', templateId: 't', label: 'x' }).success).toBe(false);
    await expect(
      createServer.execute!({ planId: 'p', templateId: 't', label: 'x', spendCapUsd: 50, maxRuntimeHours: 1, diskGb: 50, sshKeyIds: [] }, opts),
    ).rejects.toThrow(/Refused/);
    expect(calls).toHaveLength(0);
  });

  it('approval can be turned off', () => {
    const tools = apidlyTools({ apiKey: 'k', allowCreate: true, allowDelete: true, requireApproval: false });
    expect(tools.createServer.needsApproval).toBe(false);
    expect(tools.deleteServer.needsApproval).toBe(false);
  });

  it('stop and delete hit the right paths and validate ids', async () => {
    const { fetch, calls } = mock(200, { ok: true });
    const tools = apidlyTools({ apiKey: 'k', fetch, allowDelete: true });
    await run(tools.stopServer, { serverId: 'srv_1' });
    await run(tools.deleteServer, { serverId: 'srv_1' });
    expect(calls.map((c) => `${c.method} ${c.url.pathname}`)).toEqual(['POST /api/v1/servers/srv_1/stop', 'DELETE /api/v1/servers/srv_1']);
    expect((tools.deleteServer.inputSchema as any).safeParse({ serverId: '../budget' }).success).toBe(false);
  });

  it('needs a key', async () => {
    vi.stubEnv('APIDLY_API_KEY', '');
    const { fetch, calls } = mock();
    await expect(run(apidlyTools({ fetch }).listServers, {})).rejects.toThrow(/APIDLY_API_KEY/);
    expect(calls).toHaveLength(0);
    vi.unstubAllEnvs();
  });

  it('API errors carry status and code', async () => {
    const { fetch } = mock(402, { error: { code: 'insufficient_balance', message: 'Top up first.' } });
    const { budgetStatus } = apidlyTools({ apiKey: 'k', fetch });
    await expect(run(budgetStatus, {})).rejects.toThrow(/402 \(insufficient_balance\): Top up first\./);
  });
});

function routed(routes: Record<string, { status?: number; body: unknown }>) {
  const calls: string[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input)).pathname.replace('/api/v1', '');
    calls.push(`${init?.method ?? 'GET'} ${path}`);
    const r = routes[path] ?? { status: 404, body: {} };
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200, headers: { 'content-type': 'application/json' } });
  });
  return { fetch: fetch as unknown as typeof globalThis.fetch, calls };
}

describe('spendStatus', () => {
  it('reports key, member, budget and balance, read-only', async () => {
    const { fetch, calls } = routed({
      '/me': {
        body: {
          key: { id: 'k1', name: 'agent', prefix: 'ap_x', scope: 'read', permissions: ['servers.read'], monthlyLimitMicros: '20000000', monthToDateMicros: '5500000' },
          member: { monthlyLimitMicros: null, monthToDateMicros: '9000000' },
          balance: { balanceMicros: '12000000', monthToDateMicros: '9000000', runwayHours: 40 },
        },
      },
      '/budget/status': { body: { status: { budgetMicros: '100000000', spentMicros: '9000000', month: '2026-12', level: 'ok', percent: 9, hardStop: true } } },
    });
    const out = await run(apidlyTools({ apiKey: 'k', fetch }).spendStatus, {});
    expect(calls).toEqual(['GET /me', 'GET /budget/status']);
    expect(out.key.scope).toBe('read');
    expect(out.key.monthlyLimit).toEqual({ known: true, limitUsd: 20, usedUsd: 5.5, leftUsd: 14.5, reached: false });
    expect(out.member.monthlyLimit).toEqual({ known: true, limitUsd: null, usedUsd: 9, leftUsd: null });
    expect(out.organization.monthlyBudget).toMatchObject({ limitUsd: 100, usedUsd: 9, leftUsd: 91, stopsServersAtBudget: true, level: 'ok' });
    expect(out.organization.balanceUsd).toBe(12);
  });

  it('returns unknown, never unlimited, when the API does not say', async () => {
    const { fetch } = routed({
      '/me': { body: { key: { id: 'k1', scope: 'full' }, balance: {} } },
      '/budget/status': { status: 403, body: { error: { code: 'forbidden', message: 'no' } } },
    });
    const out = await run(apidlyTools({ apiKey: 'k', fetch }).spendStatus, {});
    expect(out.key.monthlyLimit.known).toBe(false);
    expect(out.key.monthlyLimit.limitUsd).toBeUndefined();
    expect(out.member.monthlyLimit.known).toBe(false);
    expect(out.organization.monthlyBudget).toEqual({ known: false, reason: 'this key may not read it' });
    expect(out.organization.balanceUsd).toBeNull();
  });

  it('marks a reached limit and handles a per-server token', async () => {
    const a = routed({ '/me': { body: { key: { monthlyLimitMicros: '1000000', monthToDateMicros: '1000000' }, member: null } }, '/budget/status': { body: {} } });
    const out = await run(apidlyTools({ apiKey: 'k', fetch: a.fetch }).spendStatus, {});
    expect(out.key.monthlyLimit.reached).toBe(true);
    expect(out.key.monthlyLimit.leftUsd).toBe(0);
    const b = routed({ '/me': { body: { key: { kind: 'server', prefix: 'sv_' }, server: { id: 's1' } } } });
    const srv = await run(apidlyTools({ apiKey: 'k', fetch: b.fetch }).spendStatus, {});
    expect(b.calls).toEqual(['GET /me']);
    expect(srv.key.kind).toBe('server');
  });
});

describe('limit errors', () => {
  it.each([
    ['key_limit_reached', 403, 'key'],
    ['member_limit_reached', 403, 'member'],
    ['budget_reached', 403, 'budget'],
    ['hard_limit_reached', 403, 'spending'],
    ['insufficient_balance', 402, 'balance'],
  ])('%s says stop and ask, links the docs and is not retried', async (code, status, kind) => {
    const { fetch, calls } = mock(status, { error: { code, message: 'refused' } });
    const { createServer } = apidlyTools({ apiKey: 'k', fetch, allowCreate: true });
    const err: any = await run(createServer, { planId: 'p', templateId: 't', label: 'x', spendCapUsd: 1, maxRuntimeHours: 1 }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApidlyApiError);
    expect(isLimitError(err)).toBe(true);
    expect(err.limitKind).toBe(kind);
    expect(err.message).toContain('Do not retry');
    expect(err.message).toContain(LIMIT_DOCS_URL);
    expect(calls).toHaveLength(1);
  });

  it('other errors carry no limit hint', () => {
    const e = new ApidlyApiError(404, 'not_found', 'gone');
    expect(isLimitError(e)).toBe(false);
    expect(e.limitKind).toBeNull();
    expect(e.message).not.toContain('stop-and-ask');
  });
});
