# Deployment

> Last Updated: 2026-10-18
> Boundary: public. Production operations are Enclii-first; this repository carries no break-glass
> procedure. Operator procedures and secret handling live in MADFAM's private ops repository.

## Shape

One Enclii project `pliego`, one Service `pliego`, one image `ghcr.io/madfam-org/pliego` built from
the root `Dockerfile` (context: repository root). Hosts (owner ruling, 2026-10-10), all routed by
the tunnel to Service `pliego` on port 80, i.e. container port 8000:

| Host | Serves |
|---|---|
| `pliego.madfam.io` | landing `/`, `/llms.txt` |
| `pliego-app.madfam.io` | studio `/studio/`, engine modules `/engine/`, OAuth callback `/auth/callback` |
| `pliego-api.madfam.io` | API `/api/v1/` |

Health: liveness `/health` (static 200; its `revision` is the git commit the image was built from,
passed by `build-deploy.yml` as the `PLIEGO_REVISION` build arg, `null` on a local build), readiness
`/ready` (503 until the catalog, stock cards and commons load). Metrics: `/metrics` on 9090, scraped through Service `pliego-metrics`, never routed.

## Rollouts and disruptions

The Deployment declares **2 replicas**, a `RollingUpdate` with `maxSurge: 1` and `maxUnavailable: 0`, a
soft anti-affinity across nodes, and PodDisruptionBudget `pliego` (`minAvailable: 1`, on the Service's
selector). A new pod must pass `/ready` before an old one stops, so a rollout is never an outage, even at
one live pod. `scripts/qa/verify_rollout_safety.py` fails the build if any of this regresses or if
`runtime.replicas` in `enclii.yaml` drifts from the Deployment.

An old pod waits 10 seconds (`preStop`) before gunicorn is told to stop. gunicorn closes its listener at
once on that signal, while requests can still be on their way to the pod; the pause lets it answer them
until the Service has stopped sending more. `terminationGracePeriodSeconds` (45) covers the pause plus
gunicorn's `graceful_timeout` (30). On 2026-12-23 two rollouts in a row each lost one `/health` sample at
the switch (1 of 27, then 1 of 50); the pause is the expected fix, to be confirmed with the sample below.
The rollout that introduces it still stops a pod without the pause, so judge it on the **next** one.

Two pods are safe because neither holds anything the other needs: each has its own render cache (a
per-worker memory tier and a disk tier in its private `/tmp`), so a repeat render may be cold once per
pod; the prerendered tier is baked into the image, so a fresh pod serves default views at once; the API
keeps no sign-in or session state (sign-in is not wired and the API refuses `Authorization` today; when
sign-in lands, its PKCE state and session must live in a signed cookie or a shared store, never in one
pod's memory); rate limits are per worker, per pod, so a client can reach `limit × workers × pods`
(`apps/api/ratelimit.py`).

**Enclii replica trap.** Enclii's Argo Application ignores `spec.replicas` on Deployments
(`RespectIgnoreDifferences`), so the `2` in git does **not** reach the live object on sync. The strategy,
the anti-affinity and the PodDisruptionBudget do. Until the owner scales, production runs **one** pod, and
the PodDisruptionBudget allows **no** eviction: a node drain waits on that pod. After the manifests sync,
the owner scales once, Enclii-first (`POST /v1/services/<id>/scale` with `{"replicas": 2, "env":
"production"}`, admin role), or `kubectl -n pliego scale deploy/pliego --replicas=2`.

Verify on the live objects, not in git: the Deployment's `spec.replicas` and `status.availableReplicas`
are both 2; PodDisruptionBudget `pliego` shows `ALLOWED DISRUPTIONS 1`; and a `/health` sample (every
second or two) taken across the next rollout shows no failed request and the `revision` changing over.

## Configuration contract

Env (set in `infra/k8s/production/deployment.yaml`): `PLIEGO_ENV`, `PLIEGO_PUBLIC_LANDING_HOST`,
`PLIEGO_PUBLIC_APP_HOST`, `PLIEGO_PUBLIC_API_HOST`, `PLIEGO_CORS_ORIGINS` (explicit allowlist),
`PLIEGO_JANUA_ISSUER`, `PLIEGO_JANUA_AUDIENCE` (`pliego-api`), `PLIEGO_JANUA_JWKS_URL`,
`PLIEGO_TRUSTED_PROXY_HEADER` (rate limits key on it, never on the first X-Forwarded-For hop),
`PLIEGO_METRICS_PORT`, and later `SELVA_BASE_URL`.

Secret `pliego-secrets` (names only, `infra/k8s/production/secrets-template.yaml`):
`AUTH_JANUA_CLIENT_ID`, `AUTH_JANUA_CLIENT_SECRET`, `PLIEGO_SESSION_SECRET`, later
`SELVA_API_TOKEN`. Values reach the store only through `enclii secrets intake`; every key is optional
at boot and the app fails closed while one is absent.

`scripts/qa/verify_canonical_host.py` keeps the hosts in `enclii.yaml`, the host and CORS env and the
Janua redirect URIs in lockstep.

## Cloudflare's analytics script

Cloudflare adds its analytics script to pages it proxies. Pliego's Content-Security-Policy blocks it, so
it collected nothing and logged an error on every page. Since 2026-12-23 every page answers with
`Cache-Control: no-cache, no-transform`, which asks the edge to pass it as built. The edge does not
compress such a page, so `apps/api/static_routes.py` gzips pages itself. The Cloudflare account was not
changed.

The check, asking for the page as a browser does (it prints `0`):

```bash
curl -s -H 'Accept: text/html' https://pliego.madfam.io/ | grep -c cloudflareinsights
```

## Build and pin

`.github/workflows/build-deploy.yml` is **dispatch-only** until onboarding. A preflight job checks
the commons pin (`verify_commons_pin.py --require --min-cartridges 1`) and the deploy path filter
(`verify_deploy_paths.py`), then calls Enclii's reusable `build-publish.yml` pinned to a full SHA on
Enclii `main`: buildx, GHCR push, keyless cosign sign and verify, and the digest pin for
`infra/k8s/production/kustomization.yaml`.

**A build does not deploy by itself.** `main` requires status checks, so the workflow proposes the
pin on a `ci/pin-…` branch (`pin_mode: pull-request`) and the run ends green with a "Not deployed
yet" warning. Open the pull request from the link in the run summary; its checks start at once, and
merging it deploys. If several are open, merge the newest and close the others. The lifecycle
callback that registers the Release is sent on the merge only by a workflow with a `push` trigger
for the kustomization, which this one does not have yet (step 8 below).

The all-zero digest in the kustomization is a placeholder that never resolves.

## First deploy: what must happen, in order

1. **Done: Enclii checks out submodules in build-publish.** enclii#714 added the optional
   `checkout_submodules` input (build job only, default `"false"`). Pliego passes `"true"`, so
   `projects/` is populated in the build context. The root Dockerfile still fails closed on an
   empty commons (`commons-in-image: cartridges=0`).
2. **Done: `apps/api` is on main** with `app.py` (Flask `app`), `requirements.txt` (including
   gunicorn), `/health`, `/ready`, `/api/v1`, and a metrics listener on 9090.
3. **Operator: repository settings** (secret scanning, push protection, private vulnerability
   reporting, Dependabot, squash-only, read-only workflow token, SHA pinning required, branch
   protection with CODEOWNERS).
4. **One dispatch** of Build & Deploy (agent or operator) so a digest is pinned (onboarding rejects unpinned
   manifests, and a first push has no previous commit to diff).
5. **Operator: Enclii onboarding** of project `pliego` (no database, no bucket), the repository
   secret `ENCLII_CALLBACK_TOKEN`, a services-sync dry run read on its own before any reconcile.
6. **Operator: domains and tunnel routes** for the three hosts, each verified.
7. **Operator: Janua client `pliego-web`** through Enclii's OIDC provisioner, then the secret intake
   for `pliego-secrets`.
8. Only then: a pull request that turns on push-on-main for Build & Deploy and sets
   `autoDeploy: true`.
