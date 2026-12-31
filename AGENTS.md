# AGENTS.md: rules for contributors to siwx-oidc-matrix-server

This file is the canonical rules file for human and AI contributors. Claude Code reads it
through `CLAUDE.md`; other agents read it directly. It holds what you must know before
changing this repository, and why each rule exists.

## What this is

A deployment bundle that runs a Matrix homeserver with
[siwx-oidc](https://github.com/inblockio/siwx-oidc) as its authentication service:
Docker Compose files, image recipes and configuration for Synapse, Element Web, Redis,
LiveKit and lk-jwt-service, plus the siwx-oidc image built in its own repository.
siwx-oidc acts as the auth service in Synapse's stable `matrix_authentication_service`
integration, the role the Matrix Authentication Service (MAS) plays in a default
deployment. The Synapse and Element Web images built here are **patched**; every patch has
a registry entry (see [Vendored patches](#vendored-patches)).

**Status:** this bundle belongs to siwx-oidc, a pathfinder project for agent identity on
Matrix, run by inblock.io assets GmbH on a non-commercial basis. It is provided as is,
without warranty (Apache-2.0 §§7–8). There is no support offering, no SLA, and no
commitment to maintain it for third-party deployments; the maintainers maintain it for
their own use, and interfaces may change without notice. There are no tagged releases
yet; `main` is what runs.

**Scope.** Synapse is the only homeserver this bundle runs or was tested with. Element Web
is built from source with vendored patches. Element X is used unmodified from the app
stores; nothing here can patch it.

## Repository map

| Path | Role |
|---|---|
| `start-matrix.sh` | First start: writes `.env` (mode 600) with generated secrets, then `docker compose up --pull always`. `--stop`, `--reset` (destroys all data). |
| `docker-compose.yml` | The deployable stack: `matrix_synapse`, `siwx-oidc`, `redis`, `element-web`, `livekit`, `lk-jwt-service` (our build of plain upstream from `dockerfiles/Dockerfile.lk-jwt`). No reverse proxy; it joins the external `portal-net` network, where the proxy runs. |
| `docker-compose.local.yml`, `Caddyfile.local` | Local HTTP-only stack that builds the images from source and includes a stock Caddy. `Caddyfile.local` is the public reference for every route a proxy must provide. |
| `docker-compose.qualify.yml` | Overlay for `docker-compose.local.yml`: every image by explicit reference (`*_IMAGE_REF`, refused when unset), no builds, the siwx-oidc environment of a production deployment. The lab for upgrade rehearsals; see the README's "Qualification lab". |
| `docker-compose.e2e.yml`, `Caddyfile.e2e`, `e2e-harness/` | Hermetic local end-to-end stack (podman). See [e2e-harness/README.md](e2e-harness/README.md). |
| `docker-compose.override.yml.example` | Template that binds Synapse's `/data` to a dedicated volume. |
| `dockerfiles/Dockerfile` | The Synapse image: pinned upstream base, pinned `yq`, the Synapse patches, `entrypoints/matrix_server.sh`. |
| `dockerfiles/Dockerfile.element` | The Element Web image: clones a pinned tag, applies the Element Web patches in order, builds, serves with unprivileged nginx and the runtime overlay. A stage `element-call` builds Element Call's embedded widget from a pinned tag with its patches and replaces the npm package's `dist/` that Element Web copies. |
| `dockerfiles/Dockerfile.lk-jwt` | The lk-jwt-service image: upstream at a pinned commit, unmodified (no patches in `patches/lk-jwt/` at present), built `FROM scratch`, runs as 65532. |
| `dockerfiles/Dockerfile.livekit` | The livekit-server image: upstream at a pinned commit with the patches in `patches/livekit/` (the relay policy), their tests run in the build, upstream's runtime stage. |
| `dockerfiles/Dockerfile.caddy-l4` | Caddy built with the `layer4` and `rate_limit` modules, for an edge that splits TURN-TLS by SNI and rate-limits `GET /resolve`. |
| `real-stack/Dockerfile.synapse` | Builds `FROM` the published Synapse image, for siwx-oidc's hand-run real-stack tests. |
| `entrypoints/matrix_server.sh` | Synapse entrypoint: writes `homeserver.yaml` (see [What runs on every boot](#what-runs-on-every-boot)), and in the optional secret store mode reads every secret from a file ([docs/synapse-secret-files.md](docs/synapse-secret-files.md)). Baked into the image, not bind-mounted. |
| `entrypoints/element_entrypoint.sh` | Element entrypoint: templates `config.json`, favicons, the theme stylesheet link. Bind-mounted by `docker-compose.yml`. |
| `synapse-modules/` | Our own Synapse modules baked into the Synapse image: `inblock_agent_marker` ([docs/agent-marker.md](docs/agent-marker.md)) with its tests, and `run-tests.sh`. The directory search module `inblock_directory` is also in the image, registered by `apply_directory_search` in the entrypoint; its code and tests live in siwx-oidc ([directory-search.md](https://github.com/inblockio/siwx-oidc/blob/main/docs/directory-search.md)) and `dockerfiles/Dockerfile` takes it from one fixed commit (`fetch-directory-module.sh`, with a checksum). |
| `config/` | Element config, nginx config and security headers, service-worker boot shim, theme CSS, LiveKit config, brand assets. |
| `patches/synapse/`, `patches/element-web/`, `patches/element-call/` | Vendored patches and their registries (`README.md` in the first two). The two Element Call patches are built into the Element Web image and registered in `patches/element-web/README.md` (entries 18 and 19). |
| `scripts/` | Registry, hunk and Copy Markdown vector checks and the Element patch unit tests (`element-patch-tests.sh`, run in CI), DID-field guard acceptance test, the secret store mode tests (`synapse-secret-store-accept.sh`, `synapse-secret-store-e2e.sh`, run in CI), localpart-vector check, deployment audits, the storage controller, e2e helpers. |
| `verify-deployment.sh`, `verify-theme.sh` | Probe of a live deployment's public endpoints, read-only unless `--e2ee` (which signs in and sends a message); static theme check. |
| `docs/` | Element theme contract, Element source build, the Copy Markdown algorithm and its conformance vectors, audits, drafts filed upstream. |
| `skills/` | Task guides for agents (see [Skills](#skills)). |

## Build and deployment model

- **Deployed images come from CI.** `.github/workflows/docker.yml` builds `synapse`,
  `element-web`, `caddy-l4`, `lk-jwt-service` and `livekit-server` on a push to `main` (and on tags, releases and manual
  dispatch) and publishes them to `ghcr.io/inblockio/siwx-oidc-matrix-server/<image>` with
  the tags `main`, `latest` and `sha-<commit>`. A push that touches only `docs/**` or
  `**.md` builds nothing. Images built locally (`docker-compose.local.yml`, the e2e
  harness) are for testing and are never deployed. An upgrade rehearsal runs the deployed
  images themselves, by digest, through `docker-compose.qualify.yml`.
- **Promote digests, not tags.** CI builds are not reproducible: the Element image stamps
  a build timestamp into `sw.js`, so every build has a new digest. `docker-compose.yml`
  defaults each first-party image to a `sha-<commit>` tag plus digest; a deployment pins
  its own `*_IMAGE_REF` values in `.env`, by digest.
- **A default can only name an earlier commit's build.** No commit can contain the digest
  of its own build. Bump the defaults deliberately, together with the README's
  Dependencies table and `real-stack/Dockerfile.synapse` (`ARG SYNAPSE_IMAGE`).
- **What a deployment serves is image plus bind mounts.** `docker-compose.yml` bind-mounts
  `config/element-config.json` and `entrypoints/element_entrypoint.sh` into `element-web`,
  so an Element config change needs no rebuild, and the image digest alone does not
  describe what is served. To know what runs, inspect the deployment, not a local daemon.

## What runs on every boot

`entrypoints/matrix_server.sh` has two parts, and which part owns a setting decides how a
change reaches an existing deployment.

| Part | Settings | How a change reaches an existing deployment |
|---|---|---|
| First boot only (`/data/homeserver.yaml` absent) | `/start.py generate`, `server_name`, `public_baseurl`, the listener, `serve_server_wellknown: false`, retention, server notices | Edit `/data/homeserver.yaml` in the `matrix_data` volume, then restart. Retention can also come from the optional `/data/conf.d/retention.yaml` (only key `retention`, replaces the whole `retention` section of homeserver.yaml, loaded only when valid, see the `Retention:` / `IGNORED` log line) |
| Every boot | `apply_mas_config` (delegated auth, and the migration off `experimental_features.msc3861`), `apply_matrixrtc_config` (MSC4108/4143/3266/4222, delayed events, `rc_*` limits, `matrix_rtc` transport), `apply_directory_search` (registers or removes the `inblock_directory` module from `DIRECTORY_ADMITTED_SERVICES`), in secret store mode `secret_store_preflight` (before anything is written) and `apply_secret_store_config`, `apply_did_field_protection`, admin promotion, the final on-disk denylist check | Change the entrypoint and rebuild the image; a restart re-applies it |

- **`apply_mas_config` refuses to write empty values.** With `SIWEOIDC_BASE_URL` (or
  `SIWEOIDC_INTERNAL_URL`) or `MAS_SHARED_SECRET` missing, it leaves the file untouched
  instead of replacing a working config with `endpoint: ""`, which Synapse refuses to
  boot on. Keep that guard.
- **`apply_did_field_protection` stays last among the `apply_*` functions**, so no later
  write can clobber the denylist. The final re-read before `/start.py` backs this up.
- **Secret store mode is explicit and must stay byte-neutral when off.** It is switched on
  only by `SYNAPSE_SECRETS_DIR` (see [Secrets and admin promotion](#secrets-and-admin-promotion)).
  With the variable unset, the rendered `homeserver.yaml` and `lk-jwt-as.yaml` must equal what
  the entrypoint rendered before the mode existed; `scripts/synapse-secret-store-accept.sh`
  compares them to a committed golden, and a deliberate change to the mode-off output
  updates that golden in the same commit. The one thing the mode-off path does besides: it
  refuses (writing nothing) a `homeserver.yaml` that a store-mode boot wrote, instead of
  adding an inline secret beside the `secret_path`.
- **Rolling Synapse back to before 1.157 is not just an image revert.** A migrated
  `homeserver.yaml` has no `msc3861` block, and an old entrypoint will not recreate it on
  an existing volume. Restore a pre-migration `homeserver.yaml` as well.

## Invariants: do not "simplify" these

### Vendored patches

- **No patch without a registry entry** stating what, why, evidence, upstream status and
  retirement condition: [patches/synapse/README.md](patches/synapse/README.md),
  [patches/element-web/README.md](patches/element-web/README.md). A patch nobody can
  retire is a fork forever.
- **One commit for a pin or patch change, its registry entry and the root README**
  (Dependencies table, Upstream deviations list). `scripts/check-patch-registry.sh`
  checks the patch half in CI: every patch on disk has a numbered registry entry, is
  applied by its Dockerfile and is listed in the README, all in the Dockerfile's order.
  The pin half is not checked; update the Dependencies row by hand.
- **Patches fail the build when they stop applying.** Synapse: `patch --forward --batch
  --fuzz=0`. Element Web: `git apply` without `--3way`. Never COPY pre-patched files
  instead: that pins our stale copy of an upstream file across a bump and silently
  reverts what upstream fixed in it, security fixes included.
- **Element patch order is load-bearing.** Several patches touch `en_EN.json`; entry 8
  depends on 7 and entry 10 on 9. Keep the Dockerfile, the registry and the README in
  the same order.
- **UPSTREAM-TRACKED and filed patches mirror their upstream PR byte for byte.** No
  exception is in force: Element entry 6 led its PR by named increments until that PR
  (#34718) was closed on 2026-11-05. Pushing to a mirrored PR is not finished until the
  vendored patch is re-copied.
- **A Synapse bump carries a forward-port obligation.** Run the dry-run in
  [patches/synapse/README.md](patches/synapse/README.md) rule 4 before merging a new
  `FROM matrixdotorg/synapse` line, and read each failing patch's retirement condition
  before porting it: a patch that stops applying often means upstream merged it.
- **An Element bump changes `ELEMENT_WEB_TAG` and `ELEMENT_WEB_COMMIT` together.** The
  build fails when the tag resolves to a different commit, so a moved upstream tag cannot
  change what we ship. Then run registry rule 4 over every patch, in order. The build
  also fails when the new tag installs another `@element-hq/element-call-embedded` than
  `ELEMENT_CALL_STOCK_VERSION`: rebase the `element-call` stage (registry rule 4, entries 18 and 19).

### The DID profile field (`io.inblock.did`)

siwx-oidc publishes each user's DID with a provider signature in the MSC4133 custom
profile field `io.inblock.did`. On stock Synapse any user can overwrite their own copy;
the MSC4133 write-policy patch (a backport of
[element-hq/synapse#19980](https://github.com/element-hq/synapse/pull/19980), open) makes
it read-only for non-admins.

- **The field name is a four-sided contract**: siwx-oidc's
  `src/did_assertion.rs::DID_PROFILE_FIELD`, the `siwx-oidc-auth` verifier's copy, the
  denylist written here (`SIWX_DID_PROFILE_FIELD`, default `io.inblock.did`) and the
  directory module's `did_field` setting, which `apply_directory_search` writes from the
  same variable with the same default. Renaming it is a migration across all four, not an
  edit; a denylist naming the old key leaves the new field user-writable, and a module
  still reading the old key serves rows without the DID or from a field users can write.
  The guest marker is a two-sided contract in the same way: `GUEST_POLICY_USER_TYPE`
  (default `io.inblock.guest`) for the guest policy and the module's `guest_user_type`;
  `scripts/directory-search-accept.sh` checks that the defaults in the entrypoint agree.
- **Denylist, never allowlist.** `msc4133_key_allowlist` restricts every custom profile
  field on the server, and an empty list (`[]` is not `None`) blocks them all.
- **The startup guard refuses to start** unless the field name fits Synapse's
  identifier grammar, the denylist is actually on disk, and the running Synapse carries
  the patch. `SIWX_ALLOW_UNPROTECTED_DID_FIELD=1` downgrades only the last check, to a
  banner. `scripts/did-field-guard-accept.sh` falsifies each gate; keep it passing.
- **The guard cannot cover `displayname` or `avatar_url`**, which bypass the guarded
  method. That is intended: the displayname is the user's own alias.
- **Enforcement is prospective.** The patch blocks new writes; siwx-oidc re-asserts the
  field at every sign-in, which repairs an older tampered value.

### Delegated auth: Synapse and siwx-oidc

- **`matrix_authentication_service` is the only delegation mode.** Synapse 1.157 removed
  `experimental_features.msc3861`, and a leftover block is a config error. `endpoint` is
  the only location setting: Synapse derives both the discovery and the introspection
  URL from it and ignores the metadata's own `introspection_endpoint`. The entrypoint
  sets it to `SIWEOIDC_INTERNAL_URL` when that is set (local and e2e stacks), otherwise
  to `SIWEOIDC_BASE_URL`; siwx-oidc builds its discovery document from its base URL, so
  an internal address still yields the public URLs. siwx-oidc reaches Synapse at
  `SIWEOIDC_SYNAPSE_ENDPOINT`.
- **Two credentials, two route families.** The shared secret (`MAS_SHARED_SECRET`, the
  same value as siwx-oidc's `…_MAS_SHARED_SECRET`) authenticates introspection and
  `/_synapse/mas/*`. The Synapse admin API needs an admin-scoped token that siwx-oidc
  mints for itself (`POST /oauth2/admin_token`). Synapse 1.157 dropped the old
  `admin_token` setting; do not reintroduce it.
- **`/_synapse/mas/*` is an internal Synapse API designed for MAS.** It changes between
  Synapse releases, so every Synapse bump is also a compatibility check of siwx-oidc.
- **The issuer must byte-match.** `m.authentication.issuer` in
  `/.well-known/matrix/client` must equal the issuer in siwx-oidc's discovery document
  byte for byte, trailing slash included (RFC 8414 §3.3). Element Web's discovery is
  strict and rejects a mismatch.
- **The proxy routes client login, logout, refresh and device deletion to siwx-oidc**
  (`/_matrix/client/v3/{login,logout,logout/all,refresh,delete_devices}` and
  `DELETE /_matrix/client/v3/devices/{id}`). Synapse does not serve login, logout or
  refresh under delegated auth, and siwx-oidc revokes a device's tokens when it deletes
  the device. Match the method on `devices/*`: siwx-oidc serves only `DELETE` there, so
  `GET` and `PUT` of a device must stay on Synapse. `Caddyfile.local` shows the routes.
- **Never expose `/_synapse/admin/*` or `/_synapse/mas/*` at the edge.** siwx-oidc reaches
  them over the Docker network; `Caddyfile.local` answers both with 404.
- **Strip siwx-oidc's CORS headers in the proxy** (`strip_upstream_cors` in
  `Caddyfile.local`). Two `Access-Control-Allow-Origin` headers make browsers reject the
  response, and OIDC fails without a clear error.
- **Rate-limit `GET /resolve` at the edge**, not in siwx-oidc. Stock Caddy has no rate
  limiter; the `caddy-l4` image carries `rate_limit`. Stock Caddy also cannot parse
  `layer4` or `rate_limit` blocks, which is why `Caddyfile.local` and `Caddyfile.e2e`
  carry neither. Deploy the image before a Caddyfile that needs it.

### Element Web

- **Login is Element's native OIDC flow only.** Do not add auth, redirect or callback
  scripts: an earlier redirect script raced the native flow. `sso_redirect_options.immediate`
  in `config/element-config.json` is Element's own setting and sends signed-out users
  straight to siwx-oidc.
- **Recovery setup is mandatory.** `force_verification: true` alone let users reach the
  app with no recovery key; patch 1 makes 4S setup mandatory on the first device. Do not
  weaken either half.
- **Service-worker hardening is load-bearing.** The per-build `sw.js` stamp makes a
  browser replace a wedged service worker on the next deploy; the Dockerfile greps the
  built `sw.js` for the markers of patches 9 and 10; the 8 s canary in
  `config/element-sw-boot.js` is coupled to patch 10's 5 s wait. Change coupled values
  together.
- **Theme rules** are in [docs/element-theme-customization.md](docs/element-theme-customization.md).
  The room-header presence-dot rule in `config/element-theme-overrides.css` is needed,
  not redundant. Run `./verify-theme.sh` before changing a theme.
- **Encrypted search (patch 6) is behind the labs flag `feature_web_event_index`**, off
  unless set. This repository's config sets it to `true`.

### Devices and cross-signing

The device lifecycle is implemented in siwx-oidc
([docs/matrix-integration.md](https://github.com/inblockio/siwx-oidc/blob/main/docs/matrix-integration.md)).
Guides and scripts here must not contradict it:

- Sign-in upserts a device and never deletes one. A device ID is never recycled, because
  Synapse keeps a deleted device's cross-signing signatures and will not replace them.
- `POST /oauth2/revoke` never deletes a device; an explicit logout or MSC4191
  `device_delete` does. `logout/all` does not deactivate the account.
- Every sign-in calls `allow_cross_signing_reset`, which opens a window in which the
  client may upload new cross-signing keys without interactive auth. It does not reset
  keys by itself.

### MatrixRTC (LiveKit)

- **The UDP media range 20100–20200 stays below the Linux ephemeral range** in
  `config/livekit.yaml`; it names what the SFU binds inside the container
  (embedded TURN relays to this host's own addresses only on those ports).
  Under the catch-all relay policy every client is relay-only over TURN/TLS
  through the edge, direct ICE (7881/tcp) and the plain TURN UDP listener 3478
  are unused and closed, but the media range itself is still carried by
  relayed calls: a client's relayed ICE checks address the SFU's advertised
  candidate (mapped IP, media port) and hairpin through the docker-proxy
  publish, so `docker-compose.yml` still publishes 20100-20200/udp. LiveKit
  patch 0003 tries to deliver those writes on an interface address instead; it
  is NOT qualified (three revisions each broke relayed joins on dev - see the
  registry entry), so the publish stays until local delivery is re-qualified.
  Closing a port means removing the `ports:` publish, never a ufw rule (Docker
  publishes bypass the host firewall).
- **`LIVEKIT_URL` stays the public `wss://` URL.** lk-jwt-service (verified through
  0.6.0) uses it both for the SFU URL it hands out and for its own room-creation call,
  which therefore comes back in through the proxy; the proxy admits
  `/livekit/sfu/twirp/*` only from private addresses.
- **`LIVEKIT_FULL_ACCESS_HOMESERVERS` names the homeserver explicitly**, never `*`, which
  would let users of any federated server create rooms on the SFU.
- **Keep `matrix_rtc.transports[0].livekit_service_url` and do not write `url`.** Synapse
  1.161 deprecates the first, but a client that sees `url` expects the LiveKit
  authorization service to be reached through the C-S API. lk-jwt-service's registration
  (`apply_lk_jwt_membership`) exists only for the MSC4502 membership look-up and has
  `url: null`.
- **lk-jwt-service fails closed.** Compose always sets `LIVEKIT_HS_SERVER_NAME` (from
  `MATRIX_HOST`), so without `LK_JWT_AS_TOKEN`/`LK_JWT_HS_TOKEN` it refuses to start; Synapse still starts
  without them (it logs `lk-jwt AS registration not configured`). The tokens come from
  `.env`, never from a committed file, and `LK_JWT_AS_TOKEN` can act as any local user.
- **Embedded TURN needs the `caddy-l4` edge.** `config/livekit.yaml` ships with TURN off
  and an example domain. It is built for TLS terminated at an edge that splits `:443` by
  SNI; port 5349 is never published on the host. Enable it (`turn.enabled: true`, a real
  `turn.domain`) only on a deployment with that edge.
- **The relay policy is mounted as a directory** (`config/relay-policy/`, read by our
  LiveKit image's `LIVEKIT_RELAY_POLICY_DIR`), never as a single file: a git checkout
  replaces a file's inode and a single-file bind mount keeps serving the old one. A bad
  policy file stops LiveKit at startup; the policy needs embedded TURN with its TLS leg
  and is ignored without it. See [config/relay-policy/README.md](config/relay-policy/README.md).
- **`rtc.ips.excludes` must list the proxy network's subnet** on a host where LiveKit sits
  on two networks, which otherwise makes it advertise a private address as external. The
  subnet is host-specific, so the shipped file sets none; its comment says how to find it.
- **The lk-jwt-service healthcheck is disabled in `docker-compose.yml`**; 0.6.0's image
  healthcheck cannot pass with any bind value. Re-enable it only together with an image
  it was verified against.

### Secrets and admin promotion

- **`.env` holds every secret**, mode 600, generated by `start-matrix.sh`. Never print
  it; compare two secrets by fingerprint (see the `siwx-matrix-troubleshoot` skill).
  Backups of `.env` are plaintext copies; `.gitignore` covers the common backup names.
- **The OIDC signing key lives only in `.env`.** Replacing it signs no one out (access and
  refresh tokens are opaque Redis entries), but ID tokens and every published DID proof
  signed with it stop verifying against the JWKS, unless its public half is listed in
  `SIWXOIDC_RETIRED_SIGNING_KEYS_PEM` (see siwx-oidc's configuration docs).
- **An admin's MXID is resolved, never derived from the DID.** New DIDs get opaque
  localparts, so `MATRIX_ADMIN_MXID` is used verbatim, otherwise the entrypoint looks the
  account up; `/set-admin` asks siwx-oidc's `/resolve`. Values reach Python through the
  environment, never interpolated into source.
- **Synapse secret store mode** (`SYNAPSE_SECRETS_DIR`, [docs/synapse-secret-files.md](docs/synapse-secret-files.md))
  reads the macaroon, form and MAS secrets and the application-service registration from
  read-only files, writes only `*_path` references, and starts Synapse with
  `--no-secrets-in-config`. Do not "simplify" these: (1) the refusal to run as root, because
  `/start.py` drops root with `gosu`, which clears the supplementary groups a group-readable
  secret file depends on, after this script's own readability check has already passed as
  root; (2) the refusal of a secret-looking environment variable (fixed names, secret-like names,
  URLs with a password), named and never valued; (3) the
  entrypoint never prints a value, so there is no `set -x`, no echo of a secret and no `cat`
  of a secret file; (4) the old rendered `/data/lk-jwt-as.yaml` is unlisted but never
  deleted, because Synapse's error for a duplicate `as_token` prints the token.
- **Retention is off by default.** `MATRIX_MESSAGE_LIFETIME` is only the upper bound a
  room may request; purging needs `MATRIX_RETENTION_ENABLED=true` and
  `MATRIX_RETENTION_MAX_LIFETIME`. Both are first-boot settings.

## How to test

```bash
scripts/check-patch-registry.sh          # patches, registries, Dockerfiles, README agree (CI)
python3 scripts/check-patch-hunks.py     # hunk headers match their bodies (CI)
python3 scripts/check-copy-markdown-vectors.py  # Copy Markdown vectors: docs copy == patch copy (CI)
docker build --target patch-tests -f dockerfiles/Dockerfile.element .  # unit tests the Element patches carry, on the patched tag tree (CI)
./verify-theme.sh                        # static theme invariants
node --test scripts/browser-eventindex-invariants.mjs
scripts/did-field-guard-accept.sh        # needs a container runtime; see its header
scripts/storage-controller-credential-test.sh  # where the storage controller reads the MAS secret from (CI)
scripts/synapse-secret-store-accept.sh   # secret store mode, no runtime; needs mikefarah yq v4 and python3 (CI)
scripts/synapse-secret-store-e2e.sh --image IMG  # secret store mode in containers, as 991:991 with group_add (CI)
scripts/directory-search-accept.sh       # apply_directory_search: registration, removal, refusals; needs mikefarah yq v4 and python3 (CI)
synapse-modules/run-tests.sh             # module tests in Synapse's own framework at the pinned tag; needs network, cargo, uv (CI, path-filtered)
scripts/check-did-localpart-vectors.sh   # needs `gh`; compares against siwx-oidc's fixture
e2e-harness/run.sh smoke                 # hermetic stack; needs podman and a siwx-oidc checkout
```

- `.github/workflows/checks.yml` runs the first three on every pull request and push to
  `main`, and the `patch-tests` build in a second job (it clones Element Web and installs
  its dependencies, so it needs network and a few minutes; `scripts/element-patch-tests.sh
  <tree>` runs the same thing on a local tag tree). A test red on the unpatched tag too goes
  in `patches/element-web/patch-tests-known-red.txt`; a test red only with our patches is a
  defect and is never listed.
- Synapse patch tests run inside a Synapse checkout: see
  [patches/synapse/README.md](patches/synapse/README.md) rule 4.
- The module tests also run inside a Synapse checkout, at the tag the Dockerfile pins
  (`inblock_directory` at the siwx-oidc commit the Dockerfile pins);
  `synapse-modules/run-tests.sh` sets that up, and
  `.github/workflows/directory-module-tests.yml` runs it in CI (path-filtered:
  `synapse-modules/`, the Synapse patches, the Dockerfile, the entrypoint). A Synapse bump is
  not merged while they are red (the modules use Synapse internals).
- Element patch behaviour is covered by Playwright suites in siwx-oidc (`e2e/element/`);
  each registry entry names its leg. The unit tests a patch carries run in CI as above.
- `scripts/element-deploy-audit.sh` and `verify-deployment.sh` probe a live deployment's
  public endpoints, read-only; both take the target as a required argument or variable,
  with no default. `verify-deployment.sh --e2ee` is **not** read-only: its test agent
  signs in (provisioning an account and a device on first use) and sends a message. Run
  either only against a deployment you operate.

## Conventions

- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) with a scope,
  as in the history: `fix(element): …`, `docs(patches): …`, `ci(checks): …`.
- **Comments and docs state what is true and why.** History belongs in commit messages,
  registry entries and `docs/audits/`. A "do not simplify" comment says what breaks.
- **Status wording:** siwx-oidc "takes the place of MAS as Synapse's auth service" or
  "acts as the auth service in Synapse's `matrix_authentication_service` integration".
  Not "replaces MAS entirely", not "drop-in", not "MSC3861 mode".

## Public-repo hygiene

This repository is public. Never commit infrastructure access details (host names or IPs
of maintainer machines, SSH users and ports, server paths, host keys), personal data (real
users' MXIDs, wallet addresses, IP addresses), secrets or key material, or maintainer
session notes. Use `example.org` / `example.com` and placeholders in examples. Maintainers
keep deployment-specific notes in an untracked `CLAUDE.local.md`. Report vulnerabilities
as described in [SECURITY.md](SECURITY.md).

## External repos

| Repo | Role |
|---|---|
| [inblockio/siwx-oidc](https://github.com/inblockio/siwx-oidc) | The OIDC provider and Matrix auth service; its image is `ghcr.io/inblockio/siwx-oidc`. Owns the device lifecycle, the DID assertion and `/resolve`. |
| [element-hq/synapse](https://github.com/element-hq/synapse) | Upstream homeserver, patched here. |
| [element-hq/element-web](https://github.com/element-hq/element-web) | Upstream web client, built from source and patched here. |
| [inblockio/element-web](https://github.com/inblockio/element-web) | Fork holding the branches the Element patches are generated from (named in each registry entry). |

## Skills

`skills/*.md` are task guides for agents, usable by humans too. Claude Code exposes them as
`/skill-name` through the symlinks in `.claude/commands/`.

| Skill | Purpose |
|---|---|
| `siwx-matrix` | How the services connect, login end to end, what runs when |
| `siwx-matrix-setup` | First deployment: DNS, reverse proxy, first sign-in |
| `siwx-matrix-troubleshoot` | Login, token, proxy and container problems |
| `siwx-matrix-device-verify` | E2EE device verification and cross-signing |
| `set-admin` | Promote a user to server admin by DID or MXID |
| `matrix-rtc-transport-specialist` | Element Call: MatrixRTC, LiveKit, TURN |
| `matrix-custom-themes-specialist` | Custom Element Web themes |
| `element-x-mobile-passkey-first` | Passkey-first login on Element X |
