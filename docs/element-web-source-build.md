# Building Element Web from source

`dockerfiles/Dockerfile.element` builds Element Web **from source at a pinned
tag** instead of consuming the prebuilt `vectorim/element-web` image, then layers
the inblock.io overlay (config, theme, favicons, service-worker boot shim) on top and
runs `entrypoints/element_entrypoint.sh`.

## Why from source

We carry seventeen vendored patches that cannot ship on the prebuilt
`vectorim/element-web` image, and an eighteenth and a nineteenth that patch Element Call, whose
embedded widget the image builds from source (stage `element-call`) because Element Web only copies
a prebuilt npm package. The **canonical list** — what, why, upstream status,
retirement condition, and the order they are applied in — is
[`patches/element-web/README.md`](../patches/element-web/README.md). A patch without an
entry there is a fork we will forget how to delete.

Two examples of why:

- `force-first-device-recovery.patch` (POLICY) makes a recoverable identity (4S)
  mandatory on first login (`MatrixChat.tsx`).
- `browser-eventindex.patch` (FEATURE, UPSTREAM DECLINED: element-hq/element-web#34718 closed 2026-11-05) gives
  hosted Element Web encrypted-room search through Element's EventIndex hook, behind
  the labs flag `features.feature_web_event_index` (off unless set). It retires when
  the upstream PR merges.

Source patches cannot be applied to a prebuilt image, so we build the source
ourselves.

## Pinned tag

- **Tag:** `v1.12.38` (`ARG ELEMENT_WEB_TAG` in `Dockerfile.element`), checked against
  commit `61a61fea4fe4…` (`ARG ELEMENT_WEB_COMMIT`, the commit the tag points at, not the annotated tag object): the
  build fails if the tag resolves to a different commit.
- Element Web v1.12.38 is a pnpm + nx monorepo (Node >= 22.18, pnpm `12.25.1`). It installs Element Call 0.30.2
  (`@element-hq/element-call-embedded`), which the `element-call` stage rebuilds with entries 18 and 19.
- Bumped from v1.12.35 on 2026-12-18 for six Element Web security advisories (`GHSA-4crj-gcvp-hvww` Critical,
  `GHSA-8fmh-74r3-896m` High, `GHSA-89q7-hxw8-r9wg`, `GHSA-p3h8-qrg2-7vv2`, `GHSA-rfx9-27rr-8754`, and
  `GHSA-j29r-r7hh-58p6` Moderate) plus `@matrix-org/matrix-sdk-crypto-wasm` `19.3.1` (`MATRIXSEC-2026-1882` /
  `GHSA-f7mj-mq4w-h54w`, `MATRIXSEC-2026-1897` / `GHSA-45gv-27rj-p9hg`, `MATRIXSEC-2026-1903` /
  `GHSA-847h-2gmw-xp5h`, `MATRIXSEC-2026-1894` / `GHSA-88h7-52fr-r3r8` Critical, and `RUSTSEC-2026-0650`). Nine
  Element Web patches were forward-ported or offset-refreshed (entries 5, 6, 8, 12, 13, 14, 15, 16, and 17), preserving
  upstream's MSC4388 step 7 deferral in `LoginWithQR.tsx` (entry 5) and `{ durability: "strict" }` in
  `StorageAccess.ts` (entry 12). The `element-call` stage moved from v0.28.2 to v0.30.2 (rebased entries 18 and 19,
  with entry 19 extended for `m.rtc.encryption_key` alongside `io.element.call.encryption_keys` under `matrix-js-sdk`
  `45.4.0`), retired former entry 20 (`0200-functional-members-ringing.patch`) because Element Call v0.30.0 merged
  `element-hq/element-call#4326` natively, and picked up upstream's `withoutMatrixCrypto({ withoutStoreWorker: true })`
  (`element-hq/element-call#4510`), stripping Rust crypto WASM and `IndexedDBWorker` from the embedded bundle. See
  `patches/element-web/README.md`, the "v1.12.35 -> v1.12.38 bump" section.
- Bumped from v1.12.33 on 2026-11-20 for the two security fixes of 1.12.34 (GHSA-jx97-gwvc-pfxx and
  GHSA-pqp6-f7wc-6498; their advisory texts were not public when this was written). 1.12.35 only adds a
  synchronous safeStorage fallback. Four Element Web patches were forward-ported (entries 6, 10, 13 and 14, context
  moves; entry 10 drops one hunk upstream now does itself), the `ClientViewGate` test got a stand-in `contentWindow` for
  happy-dom 21, and the Element Call stage moved from v0.26.1 to v0.28.2, whose media code lives in an `sdk/` layer
  (entries 18 and 19 attach there). See `patches/element-web/README.md`, the "v1.12.33 -> v1.12.35 bump" section.
- Bumped from v1.12.26 on 2026-09-25 for GHSA-9r5h-8m2x-w7q6 (URL-preview
  sanitisation, fixed 1.12.27) and GHSA-wqmv-r2qj-2j9p (XSS in HTML export,
  fixed 1.12.28). Two patches were forward-ported because upstream moved their
  jest tests into vitest (`src/**/*.test.tsx`); see `patches/element-web/README.md`
  entries 4 and 6. Since 1.12.29 most unit tests are vitest, and the jest
  suite needs `content-type` added to `transformIgnorePatterns` to run locally
  (matrix-js-sdk 42.4 pulls the ESM-only content-type 3.0.0).
  The builder uses `node:24.20.0-bullseye`, pinned by digest, to match upstream.
- Bumped from v1.12.20 on 2026-07-31. v1.12.24 carries upstream PR #33997,
  "Fetch authenticated media through the session". The vendored patch was rebased
  onto the new tag: upstream split the `IMatrixClientCreds` import out of
  `MatrixClientPeg`, so the import hunk no longer applied.

## Media and the service worker (debugging note)

Element authenticates ALL media inside its service worker (`sw.js`): the app
emits legacy `/_matrix/media/v3/*` URLs, and the worker rewrites them to the
authenticated `/_matrix/client/v1/media/*` endpoints and injects the bearer
token. Our Synapse enforces authenticated media, so **any** failure of that
worker makes media requests go out tokenless, Synapse answers 404, and
downloads/images fail silently — nothing appears in the page console, because
the worker logs to its own.

When debugging that: a **hard reload (Ctrl+Shift+R) makes media symptoms worse**,
since it loads the page uncontrolled by the service worker, which is exactly the
broken state. Use a normal reload. The worker's own errors are visible only under
DevTools → Application → Service Workers → inspect.

## How the build works

1. Shallow-clone `element-hq/element-web` at `${ELEMENT_WEB_TAG}` (keeps `.git`
   so version-stamping scripts can `git describe`).
2. `git apply --verbose` each vendored patch, in registry order. **The build fails
   loudly** if one does not apply cleanly, so a tag bump that breaks a patch is caught
   at build time.
3. `corepack enable && pnpm install --frozen-lockfile`. Steps 1 to 3 are the `deps`
   stage. The `patch-tests` stage starts from it and runs the unit tests our patches
   carry (`docker build --target patch-tests -f dockerfiles/Dockerfile.element .`, run
   by CI on every pull request); nothing copies from it, so it is never part of the
   image. Locally, `scripts/element-patch-tests.sh <tree>` does the same on a tag tree
   you patched and installed yourself.
4. `pnpm --filter element-web build` (the nx `build` target) produces the
   complete bundle at `apps/web/webapp/` (index.html, bundles, vector-icons/,
   themes, i18n, version). CI passes the commit as `SOURCE_REVISION`, and the
   version, baked into the bundle and written to `/version`, becomes
   `<release>+<7 hex>` (for example `1.12.29+c300ebd`). An open tab polls `/version`
   every 10 minutes and offers a reload when it differs from its own, so a deploy
   reaches open tabs even when the release stays the same. Without the argument the
   version is the release alone.
5. The build fails if the built `sw.js` lacks the markers of patches 9 and 10, or the
   bundle no longer exposes `window.mxMatrixClientPeg`.
6. Runtime stage: `nginx/nginx-unprivileged:1.31.9-alpine-slim`, pinned by digest
   (same base family as the old prebuilt image, serves on 8080 as the `nginx` user).
   The bundle is copied to `/app`, `/usr/share/nginx/html` is symlinked to `/app`, our
   overlay files are copied in, `sw.js` gets a per-build stamp, and
   `entrypoints/element_entrypoint.sh` is the entrypoint.

The runtime image fits the `element-web` service in `docker-compose.yml` (the same
`/app` layout, `/docker-entrypoint.sh`, 8080 listen port and healthcheck as the
prebuilt image). Deployed images are built by GitHub Actions
(`.github/workflows/docker.yml`, build context = repo root, so `patches/` is in
context); local builds are throwaway sanity checks only.

## Refreshing the patches when bumping the Element Web tag

When moving to a newer Element Web tag:

1. Change `ARG ELEMENT_WEB_TAG` and `ARG ELEMENT_WEB_COMMIT` in
   `dockerfiles/Dockerfile.element` together. Look the commit up with
   `git ls-remote https://github.com/element-hq/element-web 'refs/tags/<new-tag>^{}'`.
2. Run the tag-bump procedure, rule 4 of
   [`patches/element-web/README.md`](../patches/element-web/README.md): apply every patch
   in order to a fresh clone of the new tag. For a patch that fails, read its
   retirement condition before forward-porting it; upstream may have fixed the defect.
3. Forward-port a failing patch in that clone (for example
   `git apply --3way patches/element-web/<name>.patch`, then resolve the conflicts),
   re-export it with `git diff`, and run `python3 scripts/check-patch-hunks.py`. A patch
   that mirrors an upstream PR must stay identical to that PR.
4. Update the registry entries and the README's Dependencies rows in the same commit
   (see [CONTRIBUTING.md](../CONTRIBUTING.md)).
5. Rebuild locally to confirm every patch applies and the bundle is complete, then
   let CI build the image that is deployed.

## Rocket.Chat kit stage

The image also serves the Rocket.Chat view kit at `/kits/rocketchat/` (files in `/app/kits/rocketchat/`, entry
`index.html`). Stage `rc-kit` of `dockerfiles/Dockerfile.element` builds it; the final stage copies only its output
(`COPY --from=rc-kit /out/rocketchat /app/kits/rocketchat`). Nothing of the Rocket.Chat tree (4 GB) is in the image.

Pins, all in this repository:

| Pin | Where | Value |
|---|---|---|
| Rocket.Chat source | `ARG RC_COMMIT` in the stage | `057a927d903c83b5d61cf236d650c4500ebb4b66` (peeled commit of tag 8.9.0); fetched shallow by that sha, the stage fails if the fetched sha differs |
| Lockfile | `kits/rocketchat/rocketchat-8.9.0.yarn.lock` (+ `.NOTE`) | Rocket.Chat's own `yarn.lock` fails `yarn install --immutable` (YN0028, 8 lines still name `-rc.0` versions); ours is the same file re-resolved, copied over it before an `--immutable` install |
| Kit source | `kits/rocketchat/` (+ `PROVENANCE`, `MANIFEST.sha256`) | vendored from the private repo `inblockio/element-views-track`, commit `8b1463e025dce6509c9440a5c4e6cad2ec16406f`; a GitHub Actions build has no credentials for that repo |
| Node base | `FROM node:22.23.0-bookworm@sha256:...` | the multi-arch index digest; Rocket.Chat 8.9.0 needs `>=22.22.3 <23 \|\| >=24.15.0 <25` |

The checkout paths (`/work/rocket.chat`, `/work/kit`) are fixed: module ids in the output embed them. Two clean builds of
the stage give byte-identical files (verified: two `--no-cache` builds, 442 files, identical sha256 of every file); the stage has no network input except the pinned
git commit and the lockfile's registry tarballs (integrity-checked by yarn). The test kit `fixture-list` is not
vendored, and the final stage fails the build if a file named `fixture-list*` or `fixture-kit*` exists under `/app`, if
`/app/kits/rocketchat/index.html` or `kit.main.js` is missing, or if any file under `/app/kits` contains `fixture-list`.
`/kits/` is served with `Cache-Control: no-cache, must-revalidate` (`kit.main.js` is not content-hashed).

Refreshing (a new Rocket.Chat release or a new kit state):

1. Rocket.Chat: set `RC_COMMIT` to the peeled commit of the new tag. Check its `engines.node` against the node base.
2. Lockfile: in a clean container of the node base, fetch that commit and run
   `node .yarn/releases/yarn-<ver>.cjs install --mode=update-lockfile`; save `yarn.lock` as
   `kits/rocketchat/rocketchat-<version>.yarn.lock` (rename the file in the stage and in `.NOTE`), and prove it with a second
   clean checkout + `yarn install --immutable` (exit 0). A lockfile that already passes `--immutable` needs no re-resolution.
   Do not add a comment header: yarn compares the file byte for byte.
3. Kit source: `git archive <commit> kits/rocketchat` from the element-views repo into `kits/rocketchat/` (keep the lockfile
   and `.NOTE`), regenerate `MANIFEST.sha256` (`find . -type f ! -name PROVENANCE ! -name MANIFEST.sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum`),
   update `PROVENANCE`. The workspace package list in the stage (the `turbo --filter` loop) follows the kit's imports; a webpack
   "module not found" in `@rocket.chat/*` means a package is missing from it.
4. Node base: `curl -sI` the manifest of the tag on the registry for `docker-content-digest` (the index digest), put it behind the tag.
5. Build the stage twice with `--no-cache` and compare the output (`sha256sum` of every file); then the full image.
