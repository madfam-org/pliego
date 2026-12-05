# Pliego public commons catalogue MCP

`get_public_catalog_overview` reads the
[public Pliego catalogue](https://pliego-api.madfam.io/api/v1/catalog) over
one fixed anonymous GET. The tool takes no arguments and returns the
published object total and counts by domain and difficulty. Objects without
a facet value are included in the total, so a facet can sum to less than the
total.

```sh
cd scripts/mcp-server
pnpm install --ignore-workspace --frozen-lockfile
pnpm test
pnpm start
```

Configure your MCP client to run `node` with the absolute path to
`src/cli.mjs`, or run the locally installed `pliego-catalog-mcp` executable.
The server runs over local stdio on Node 20 or later. Its response is limited
to aggregate counts from the public commons. Render, export and individual
object access are outside this tool.

Code is [AGPL-3.0-only](../../LICENSE). Documentation is MIT.
