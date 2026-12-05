#!/usr/bin/env node
// SPDX-License-Identifier: AGPL-3.0-only

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';

import { catalogInput, catalogOutput, getPublicCatalogOverview } from './catalog.mjs';

const server = new McpServer({ name: 'Pliego public commons catalogue', version: '0.1.0' });

server.registerTool(
  'get_public_catalog_overview',
  {
    description: 'Read the total number of published Pliego commons objects and counts by domain and difficulty.',
    inputSchema: catalogInput,
    outputSchema: catalogOutput,
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: true,
    },
  },
  async (input) => {
    const overview = await getPublicCatalogOverview(input);
    return { content: [{ type: 'text', text: JSON.stringify(overview) }], structuredContent: overview };
  },
);

await server.connect(new StdioServerTransport());
