// SPDX-License-Identifier: AGPL-3.0-only

import assert from 'node:assert/strict';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

import { CATALOG_URL, MAX_RESPONSE_BYTES, getPublicCatalogOverview, projectCatalog } from './src/catalog.mjs';

const fixture = {
  total: 2,
  items: [
    { slug: 'synthetic-fold', thumbnail: '/projects/synthetic-fold.svg', export_formats: ['svg'] },
    { slug: 'synthetic-book', parameters: 2, name: 'Synthetic book' },
  ],
  facets: { domain: { fold: 1, book: 1 }, difficulty: { beginner: 1 }, tag: { fixture: 2 }, class: {} },
};

const projected = {
  total: 2,
  by_domain: { fold: 1, book: 1 },
  by_difficulty: { beginner: 1 },
};

test('fetches the fixed public catalogue and projects only the aggregate facets', async () => {
  let requests = 0;
  const result = await getPublicCatalogOverview({}, async (url, options) => {
    requests++;
    assert.equal(url, CATALOG_URL);
    assert.equal(options.method, 'GET');
    assert.equal(options.credentials, 'omit');
    assert.equal(options.redirect, 'error');
    assert.equal(options.signal.aborted, false);
    assert.deepEqual(options.headers, { Accept: 'application/json', 'Accept-Encoding': 'identity' });
    return Response.json(fixture);
  });
  assert.equal(requests, 1);
  assert.deepEqual(result, projected);
});

test('preserves absent facet values and an empty public catalogue', () => {
  assert.deepEqual(projectCatalog(fixture), projected);
  assert.deepEqual(projectCatalog({ total: 0, items: [], facets: { domain: {}, difficulty: {} } }), {
    total: 0,
    by_domain: {},
    by_difficulty: {},
  });
});

test('rejects caller-specified paths, queries and organization scope before requesting', async () => {
  const fail = () => assert.fail('unexpected outbound request');
  for (const input of [
    { url: 'https://example.test/' }, { domain: 'fold' }, { q: 'fixture' }, { organization: 'fixture' },
  ]) await assert.rejects(getPublicCatalogOverview(input, fail), /Unrecognized key/);
});

test('fails closed on mismatched or unbounded aggregate counts', () => {
  assert.throws(() => projectCatalog({ ...fixture, total: 3 }), /inconsistent/);
  for (const domain of [
    { fold: 1, book: 2 }, { fold: -1 }, { fold: 0 }, { 'unsafe/path': 1 },
    { fold: 0.5 }, Object.fromEntries(Array.from({ length: 33 }, (_, i) => [`fixture-${i}`, 1])),
  ]) assert.throws(() => projectCatalog({ ...fixture, facets: { ...fixture.facets, domain } }));
});

test('refuses redirects, errors, malformed JSON, wrong MIME, compression and excessive bytes', async () => {
  const json = { 'Content-Type': 'application/json' };
  for (const response of [
    Response.redirect('https://example.test/'),
    new Response('upstream error fixture', { status: 503, headers: json }),
    new Response('x'.repeat(MAX_RESPONSE_BYTES + 1), { headers: json }),
    new Response('{}', { headers: { 'Content-Type': 'text/html' } }),
    new Response('{}', { headers: { ...json, 'Content-Encoding': 'gzip' } }),
    new Response('{malformed', { headers: json }),
  ]) {
    await assert.rejects(
      getPublicCatalogOverview({}, async () => response),
      /^Error: The public Pliego catalogue overview could not be verified\.$/,
    );
  }
});

test('negotiates stdio and advertises exactly one read-only tool', async () => {
  const mock = `globalThis.fetch = async () => Response.json(${JSON.stringify(fixture)});`;
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [
      '--import', `data:text/javascript,${encodeURIComponent(mock)}`,
      fileURLToPath(new URL('./src/cli.mjs', import.meta.url)),
    ],
  });
  const client = new Client({ name: 'synthetic-catalogue-client', version: '1.0.0' });
  try {
    await client.connect(transport);
    const { tools } = await client.listTools();
    const [tool] = tools;
    assert.equal(tools.length, 1);
    assert.equal(tool.name, 'get_public_catalog_overview');
    assert.equal(tool.annotations.readOnlyHint, true);
    const reply = await client.callTool({ name: tool.name, arguments: {} });
    assert.equal(reply.isError, undefined);
    assert.deepEqual(reply.structuredContent, projected);
    assert.deepEqual(JSON.parse(reply.content[0].text), projected);
  } finally {
    await client.close();
  }
});
