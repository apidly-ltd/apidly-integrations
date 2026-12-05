import { embed, generateText, streamText } from 'ai';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { createApidly, endpointBaseURL, resolveApiUrl } from '../src/index.js';

type Call = { url: string; headers: Record<string, string>; body: any };

function mockFetch(respond: (call: Call) => Response) {
  const calls: Call[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const headers: Record<string, string> = {};
    new Headers(init?.headers as HeadersInit).forEach((v, k) => (headers[k] = v));
    const call = { url: String(input), headers, body: init?.body ? JSON.parse(String(init.body)) : undefined };
    calls.push(call);
    return respond(call);
  });
  return { fetch: fetch as unknown as typeof globalThis.fetch, calls };
}

const completion = (content: string) =>
  new Response(
    JSON.stringify({
      id: 'chatcmpl-1',
      object: 'chat.completion',
      created: 1,
      model: 'm',
      choices: [{ index: 0, message: { role: 'assistant', content }, finish_reason: 'stop' }],
      usage: { prompt_tokens: 5, completion_tokens: 3, total_tokens: 8 },
    }),
    { headers: { 'content-type': 'application/json' } },
  );

afterEach(() => vi.unstubAllEnvs());

describe('URLs', () => {
  it('builds the endpoint base URL', () => {
    expect(endpointBaseURL('ep_1')).toBe('https://apidly.com/api/v1/endpoints/ep_1/openai/v1');
  });
  it('honours APIDLY_API_URL and strips /api/v1', () => {
    vi.stubEnv('APIDLY_API_URL', 'https://staging.example.com/api/v1/');
    expect(resolveApiUrl()).toBe('https://staging.example.com');
  });
  it('rejects ids that could change the path', () => {
    expect(() => endpointBaseURL('../admin')).toThrow(/Invalid Apidly endpoint id/);
  });
  it('needs an endpoint id', () => {
    vi.stubEnv('APIDLY_ENDPOINT_ID', '');
    expect(() => createApidly({ apiKey: 'k' })('m')).toThrow(/endpoint id/);
  });
});

describe('chat model', () => {
  it('generateText calls the endpoint with the Apidly key', async () => {
    vi.stubEnv('OPENAI_API_KEY', 'sk-should-not-be-used');
    const { fetch, calls } = mockFetch(() => completion('Hello from Apidly'));
    const apidly = createApidly({ apiKey: 'key-1', endpointId: 'ep_abc', fetch });
    const model = apidly('Qwen/Qwen3-8B');
    expect(model.provider).toBe('apidly.chat');
    expect(model.specificationVersion).toBe('v4');

    const result = await generateText({ model, prompt: 'hi' });
    expect(result.text).toBe('Hello from Apidly');
    expect(result.usage.totalTokens).toBe(8);
    expect(calls[0].url).toBe('https://apidly.com/api/v1/endpoints/ep_abc/openai/v1/chat/completions');
    expect(calls[0].headers.authorization).toBe('Bearer key-1');
    expect(calls[0].body.model).toBe('Qwen/Qwen3-8B');
  });

  it('reads the key and endpoint from the environment, per-model endpoint wins', async () => {
    vi.stubEnv('APIDLY_API_KEY', 'env-key');
    vi.stubEnv('APIDLY_ENDPOINT_ID', 'ep_env');
    const { fetch, calls } = mockFetch(() => completion('ok'));
    const apidly = createApidly({ fetch });
    await generateText({ model: apidly('m'), prompt: 'a' });
    await generateText({ model: apidly.chatModel('m', { endpointId: 'ep_other' }), prompt: 'b' });
    expect(calls[0].url).toContain('/endpoints/ep_env/');
    expect(calls[0].headers.authorization).toBe('Bearer env-key');
    expect(calls[1].url).toContain('/endpoints/ep_other/');
  });

  it('fails clearly without a key', async () => {
    vi.stubEnv('APIDLY_API_KEY', '');
    const { fetch } = mockFetch(() => completion('x'));
    const apidly = createApidly({ endpointId: 'ep_1', fetch });
    await expect(generateText({ model: apidly('m'), prompt: 'hi', maxRetries: 0 })).rejects.toThrow(/APIDLY_API_KEY/);
  });

  it('baseURL overrides everything', async () => {
    const { fetch, calls } = mockFetch(() => completion('ok'));
    const apidly = createApidly({ apiKey: 'k', baseURL: 'https://proxy.example.com/v1/', fetch });
    await generateText({ model: apidly('m'), prompt: 'hi' });
    expect(calls[0].url).toBe('https://proxy.example.com/v1/chat/completions');
  });

  it('streamText streams and asks for usage', async () => {
    const chunks = [
      { id: 'c', object: 'chat.completion.chunk', created: 1, model: 'm', choices: [{ index: 0, delta: { role: 'assistant', content: 'Hel' }, finish_reason: null }] },
      { id: 'c', object: 'chat.completion.chunk', created: 1, model: 'm', choices: [{ index: 0, delta: { content: 'lo' }, finish_reason: 'stop' }] },
      { id: 'c', object: 'chat.completion.chunk', created: 1, model: 'm', choices: [], usage: { prompt_tokens: 2, completion_tokens: 2, total_tokens: 4 } },
    ];
    const sse = chunks.map((c) => `data: ${JSON.stringify(c)}\n\n`).join('') + 'data: [DONE]\n\n';
    const { fetch, calls } = mockFetch(() => new Response(sse, { headers: { 'content-type': 'text/event-stream' } }));
    const apidly = createApidly({ apiKey: 'k', endpointId: 'ep_s', fetch });
    const result = streamText({ model: apidly('m'), prompt: 'hi' });
    let text = '';
    for await (const part of result.textStream) text += part;
    expect(text).toBe('Hello');
    expect((await result.usage).totalTokens).toBe(4);
    expect(calls[0].body.stream).toBe(true);
    expect(calls[0].body.stream_options).toEqual({ include_usage: true });
  });

  it('API errors surface with the status', async () => {
    const { fetch } = mockFetch(
      () => new Response(JSON.stringify({ error: { message: 'Endpoint is paused', code: 'endpoint_paused' } }), { status: 409, headers: { 'content-type': 'application/json' } }),
    );
    const apidly = createApidly({ apiKey: 'k', endpointId: 'ep_1', fetch });
    await expect(generateText({ model: apidly('m'), prompt: 'hi', maxRetries: 0 })).rejects.toThrow(/Endpoint is paused/);
  });
});

describe('embedding model', () => {
  it('embed calls /embeddings on the endpoint', async () => {
    const { fetch, calls } = mockFetch(
      () =>
        new Response(JSON.stringify({ object: 'list', data: [{ object: 'embedding', index: 0, embedding: [0.1, 0.2] }], model: 'e', usage: { prompt_tokens: 1, total_tokens: 1 } }), {
          headers: { 'content-type': 'application/json' },
        }),
    );
    const apidly = createApidly({ apiKey: 'k', endpointId: 'ep_e', fetch });
    const { embedding } = await embed({ model: apidly.embeddingModel('BAAI/bge-m3'), value: 'hello' });
    expect(embedding).toEqual([0.1, 0.2]);
    expect(calls[0].url).toBe('https://apidly.com/api/v1/endpoints/ep_e/openai/v1/embeddings');
  });

  it('has no image models', () => {
    expect(() => createApidly({ apiKey: 'k', endpointId: 'ep' }).imageModel('x')).toThrow();
  });
});
