// SPDX-License-Identifier: AGPL-3.0-only

import { z } from 'zod';

export const CATALOG_URL = 'https://pliego-api.madfam.io/api/v1/catalog';
export const MAX_RESPONSE_BYTES = 512 * 1024;
const MAX_ITEMS = 5000;
const MAX_BUCKETS = 32;
const totalSchema = z.number().int().min(0).max(MAX_ITEMS);
const facet = z.record(
  z.string().regex(/^[a-z][a-z0-9-]{0,47}$/),
  z.number().int().min(1).max(MAX_ITEMS),
).refine((buckets) => Object.keys(buckets).length <= MAX_BUCKETS);

export const catalogInput = z.strictObject({});
export const catalogOutput = z.strictObject({
  total: totalSchema,
  by_domain: facet,
  by_difficulty: facet,
});

const apiCatalog = z.object({
  total: totalSchema,
  items: z.array(z.unknown()).max(MAX_ITEMS),
  facets: z.object({ domain: facet, difficulty: facet }),
});

export function projectCatalog(document) {
  const { total, items, facets } = apiCatalog.parse(document);
  const exceedsTotal = (buckets) =>
    Object.values(buckets).reduce((sum, count) => sum + count, 0) > total;
  if (items.length !== total || exceedsTotal(facets.domain) || exceedsTotal(facets.difficulty)) {
    throw new Error('Pliego returned inconsistent catalogue counts.');
  }

  return { total, by_domain: facets.domain, by_difficulty: facets.difficulty };
}

async function readJson(response) {
  const type = response.headers.get('content-type')?.split(';', 1)[0]?.trim().toLowerCase();
  const encoding = response.headers.get('content-encoding')?.toLowerCase();
  if (!response.ok || type !== 'application/json' || (encoding && encoding !== 'identity')) {
    await response.body?.cancel();
    throw new Error('Pliego public catalogue is unavailable.');
  }
  if (!response.body) throw new Error('Pliego public catalogue is unavailable.');

  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.byteLength;
    if (size > MAX_RESPONSE_BYTES) throw new Error('Pliego catalogue exceeds the response limit.');
    chunks.push(chunk);
  }
  return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks, size)));
}

export async function getPublicCatalogOverview(input, fetchCatalog = fetch) {
  catalogInput.parse(input);
  try {
    const response = await fetchCatalog(CATALOG_URL, {
      method: 'GET',
      headers: { Accept: 'application/json', 'Accept-Encoding': 'identity' },
      credentials: 'omit',
      redirect: 'error',
      signal: AbortSignal.timeout(8000),
    });
    return projectCatalog(await readJson(response));
  } catch {
    throw new Error('The public Pliego catalogue overview could not be verified.');
  }
}
