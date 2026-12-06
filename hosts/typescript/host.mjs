#!/usr/bin/env node
// Reference host policy, not an SDK model serializer. See docs/sdk.md.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

function sdkVersion() {
  const require = createRequire(import.meta.url);
  let dir = dirname(require.resolve('@modelcontextprotocol/sdk/client/index.js'));
  for (;;) {
    try {
      const p = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8'));
      if (p.name === '@modelcontextprotocol/sdk') return p.version;
    } catch (e) { if (e.code !== 'ENOENT') throw e; }
    if (dirname(dir) === dir) throw Error('SDK package metadata not found');
    dir = dirname(dir);
  }
}

async function run(cfg) {
  if (!/^http:\/\/127\.0\.0\.1:[0-9]{1,5}$/.test(cfg.endpoint)) throw Error('expected loopback mock');
  const tools = [];
  async function chat(messages) {
    const response = await fetch(cfg.endpoint + '/v1/chat/completions', {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(10000),
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer dummy' },
      body: JSON.stringify({ model: 'fixture', messages, tools }),
    });
    if (!response.ok) throw Error('mock returned HTTP ' + response.status);
    return (await response.json()).choices[0].message;
  }
  const client = new Client({ name: 'view-host-typescript', version: '0.1.0' });
  await client.connect(new StdioClientTransport(cfg.view));
  try {
    let cursor;
    const seen = new Set();
    for (;;) {
      const page = await client.listTools(cursor === undefined ? {} : { cursor });
      for (const tool of page.tools) tools.push({ type: 'function', function: {
        name: tool.name, description: tool.description ?? '', parameters: tool.inputSchema,
      }});
      cursor = page.nextCursor;
      if (cursor === undefined) break;
      if (seen.has(cursor) || seen.size >= 8) throw Error('repeated cursor or fixture pagination budget exceeded');
      seen.add(cursor);
    }
    const messages = [{ role: 'user', content: cfg.prompt }];
    for (let turn = 0; turn < 8; turn++) {
      const reply = await chat(messages);
      if (!reply.tool_calls?.length) return;
      if (reply.tool_calls.length !== 1) throw Error('expected one fixture call');
      const [call] = reply.tool_calls;
      if (!tools.some(t => t.function.name === call.function.name)) throw Error('mock requested an unlisted tool');
      const result = await client.callTool({ name: call.function.name, arguments: JSON.parse(call.function.arguments) });
      messages.push(reply, { role: 'tool', tool_call_id: call.id, content: JSON.stringify(result) });
    }
    throw Error('fixture turn budget exceeded');
  } finally { await client.close(); }
}

if (process.argv[2] === '--version') console.log(sdkVersion());
else await run(JSON.parse(readFileSync(process.argv[2], 'utf8')));
