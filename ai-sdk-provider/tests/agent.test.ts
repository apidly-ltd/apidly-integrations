import { generateText, stepCountIs } from 'ai';
import { expect, it, vi } from 'vitest';
import { apidlyTools, createApidly } from '../src/index.js';

it('a model on an Apidly endpoint can call the Apidly tools in a loop', async () => {
  let chatTurn = 0;
  const seen: string[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    seen.push(url);
    const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'content-type': 'application/json' } });
    if (url.endsWith('/api/v1/servers?limit=20')) {
      return json({ servers: [{ id: 'srv_1', label: 'train', status: 'running', planId: 'pl_1', tags: [], createdAt: 't' }] });
    }
    chatTurn += 1;
    const message =
      chatTurn === 1
        ? { role: 'assistant', content: null, tool_calls: [{ id: 'call_1', type: 'function', function: { name: 'listServers', arguments: '{}' } }] }
        : { role: 'assistant', content: 'You have 1 running server: train.' };
    return json({
      id: `c${chatTurn}`, object: 'chat.completion', created: 1, model: 'm',
      choices: [{ index: 0, message, finish_reason: chatTurn === 1 ? 'tool_calls' : 'stop' }],
      usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 },
    });
  }) as unknown as typeof globalThis.fetch;

  const apidly = createApidly({ apiKey: 'k', endpointId: 'ep_1', fetch });
  const result = await generateText({
    model: apidly('m'),
    tools: apidlyTools({ apiKey: 'k', fetch }),
    stopWhen: stepCountIs(3),
    prompt: 'What servers do I have?',
  });
  expect(result.text).toBe('You have 1 running server: train.');
  expect(seen).toContain('https://apidly.com/api/v1/servers?limit=20');
  expect(result.steps[0].toolResults[0].output).toEqual({
    servers: [{ id: 'srv_1', label: 'train', status: 'running', planId: 'pl_1', createdAt: 't' }],
  });
});
