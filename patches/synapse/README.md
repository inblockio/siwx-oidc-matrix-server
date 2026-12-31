# Synapse vendored patches — the registry

This directory is the **complete, canonical list of every modification we apply to
upstream Synapse** before running it. `dockerfiles/Dockerfile` is the single build
source for the Synapse image, and it applies exactly the patches listed here with
`patch --forward --batch --fuzz=0`, so **a patch that stops applying fails the image
build loudly** — never silently at runtime.

**License.** The patch and its test in this directory are licensed AGPL-3.0-or-later,
not Apache-2.0 like the rest of the repository: the patch changes two Synapse files whose
headers license them AGPL-3.0-or-later, and the test only runs inside Synapse's own test
tree. The test's header says so (`SPDX-License-Identifier: AGPL-3.0-or-later`) and keeps
the copyright notice of `tests/rest/client/test_profile.py`, whose set-up code it reuses.
See [`NOTICE`](../../NOTICE) at the repository root.

The rules are the same as `patches/element-web/README.md`, and for the same reason:

1. **No patch without an entry here.** Every entry states *what*, *why*, the
   *evidence* that made it necessary, its *upstream status*, and its *retirement
   condition* — the observable fact that lets us delete it. A patch nobody can
   retire is a fork forever.
2. **No behavioral patch without test coverage.** The entry names the test.
3. **Upstream-first.** Same three classifications: UPSTREAM DEFECT,
   UPSTREAM-TRACKED, POLICY. Only POLICY is permanent.
4. **Bump procedure** — run this for every `FROM matrixdotorg/synapse:vX.Y.Z`
   change, *before* merging the bump:

   ```bash
   # Fetch the two files at the new tag and dry-run every patch against them.
   TAG=v1.167.1
   d=$(mktemp -d); mkdir -p "$d/synapse/config" "$d/synapse/handlers"
   for f in config/experimental handlers/profile; do
     curl -sSf "https://raw.githubusercontent.com/element-hq/synapse/$TAG/synapse/$f.py" \
       -o "$d/synapse/$f.py"
   done
   for p in patches/synapse/*.patch; do
     (cd "$d" && patch -p1 --dry-run --forward --batch --fuzz=0 < "$OLDPWD/$p") \
       && echo "OK   $p" || echo "FAIL $p"
   done; rm -rf "$d"
   ```

   For each failing patch, consult its retirement condition **before**
   forward-porting: a patch that no longer applies often means upstream changed
   that code — check whether they merged it, and if so DROP the patch rather than
   porting it by reflex.

   Then run the patch's own regression tests against an upstream checkout of the
   new tag carrying the patch, together with upstream's profile suites:

   ```bash
   cd <synapse-checkout-at-TAG>
   patch -p1 --forward --batch --fuzz=0 < "$REPO/patches/synapse/msc4133-profile-field-write-policy.patch"
   cp "$REPO/patches/synapse/tests/test_msc4133_write_policy.py" tests/handlers/
   poetry install    # --extras all needs pg_config; not required for SQLite tests
   poetry run trial -j8 tests.handlers.test_msc4133_write_policy \
     tests.rest.client.test_profile tests.handlers.test_profile \
     tests.storage.test_profile tests.config.test_experimental tests.rest.synapse.mas
   ```

   **4a.** Then run the directory module tests (risk R1). CI now runs them: the
   `Directory module tests` workflow (`.github/workflows/directory-module-tests.yml`)
   runs `synapse-modules/run-tests.sh` against the tag the Dockerfile's `FROM` line pins,
   on every pull request and push to `main` that touches `synapse-modules/`,
   `patches/synapse/`, `dockerfiles/Dockerfile`, `entrypoints/matrix_server.sh` or the
   workflow itself. A bump pull request therefore shows the result without anyone
   remembering this step, and is not merged while it is red. To run the same thing
   locally (a rehearsal before editing the Dockerfile, or to debug a red CI run):

   ```sh
   synapse-modules/run-tests.sh                        # the tag the Dockerfile pins
   SYNAPSE_TAG=vX.Y.Z synapse-modules/run-tests.sh     # a tag other than the pin
   ```

   It builds a Synapse checkout at the tag and runs the `inblock_directory` tests in
   Synapse's own framework, with module and tests taken from siwx-oidc at the commit the
   Dockerfile pins (a port of the module is made there, then the pin here moves). The run is
   red unless the expected number of tests ran and passed. The module
   calls Synapse internals (`UserDirectoryHandler.search_users`, the profile store's
   `get_profile_field`, `Ratelimiter`, `rc_user_directory`; the list is at the top of
   [`synapse-modules/inblock_directory/module.py`](https://github.com/inblockio/siwx-oidc/blob/main/synapse-modules/inblock_directory/module.py)),
   so a red test here after a bump means the module needs a port, not that the test is wrong.
   See [directory-search.md](https://github.com/inblockio/siwx-oidc/blob/main/docs/directory-search.md).

   The same script also runs the `inblock_agent_marker` tests (`synapse-modules/inblock_agent_marker_tests`,
   `docs/agent-marker.md`), and `synapse-modules/run-tests.sh --postgres` runs them on Postgres, prod's
   database (needs `SYNAPSE_POSTGRES_HOST`, `_PORT`, `_USER` and `_PASSWORD`; set
   `GUEST_POLICY_MODULE_PATH` to load the module next to the guest policy module). That module calls six
   Synapse internals, listed at the top of `synapse-modules/inblock_agent_marker/module.py` (the profile
   field read, `event_auth` power helpers, SQL on `profiles`, `room_memberships` and
   `local_current_membership`, and `Notifier.add_new_join_in_room_callback`). A red test after a bump means
   the module needs a port. `LogNoiseTestCase` also fails if the module (or the new Synapse) starts logging
   WARNING lines per event; its control test fails if Synapse stops logging them for an `on_new_event`
   callback, which means the module can go back to that public callback. Run both: SQLite and Postgres.

   **4b.** Then run step 4b of `patches/element-web/README.md` rule 4 (upstream-status
   refresh over both registries, no-drift check for every entry that mirrors a PR).
5. **`patch`, not `git apply`.** `matrixdotorg/synapse:v1.159.0` ships neither
   `git` nor `patch` (verified 2026-09-10), and the installed tree under
   `site-packages/` is not a git repository. The Dockerfile installs `patch` and
   resolves the `synapse` package directory at build time via
   `python -c 'import synapse'`, rather than hard-coding `python3.13` — a base
   image that bumps its Python would otherwise silently skip the patch.
6. **Do not COPY whole pre-patched files in.** That would silently pin our stale
   copy of `handlers/profile.py` across a Synapse bump, quietly reverting whatever
   upstream fixed in it — including security fixes. A `.patch` that fails the
   build is the point.
7. **The repo README mirrors this list.** Its "Upstream deviations (patches)" section
   carries one line per entry, and its "Dependencies" table carries the Synapse
   version from the `FROM` line. Adding or dropping a patch, or bumping the version,
   updates the README in the same commit.

**Where the patch is applied, and where it is not** (checked 2026-09-29):

| Build | Applies the patch? |
|---|---|
| `dockerfiles/Dockerfile` (the published `synapse` image that CI builds) | **yes**, in its `patch` step |
| `e2e-harness/images.sh` (local e2e harness) | **yes**: it builds `dockerfiles/Dockerfile` itself |
| `real-stack/Dockerfile.synapse` (local real-stack image) | **yes**, since 2026-09-29: it builds `FROM` the published image (default: the same tag-plus-digest ref `docker-compose.yml` defaults to), so it carries this patch, the startup guard and `entrypoints/matrix_server.sh`. Until then it had its own recipe with neither |
| `scripts/did-field-guard-accept.sh` | **no, on purpose**: it bind-mounts the guarded entrypoint into a STOCK image to prove the guard refuses to start |

---

## 1. `msc4133-profile-field-write-policy.patch` — allow/deny-list for custom profile fields

**Classification: UPSTREAM-TRACKED** ([element-hq/synapse#19980](https://github.com/element-hq/synapse/pull/19980)).

**What it does.** Adds two config keys, `experimental_features.msc4133_key_allowlist`
and `experimental_features.msc4133_key_denylist`, and a guard in
`ProfileHandler.set_profile_field` and `ProfileHandler.delete_profile_field` that
raises `403 M_FORBIDDEN` when a **non-admin** tries to write or delete a listed
custom profile field. Admins are exempt.

**Why we need it.** siwx-oidc publishes each user's DID into their Matrix profile
under the MSC4133 custom field `io.inblock.did`, as a provider-signed assertion, so
that others can look up which DID stands behind a Matrix ID. (siwx-oidc treats that
lookup as a discovery hint, never as authorization.) On stock
Synapse 1.159.0 that field is **freely user-writable with no value validation**:
`set_profile_field`'s only check is `if not by_admin and target_user != requester.user`,
which is simply *not an error* when a user writes their own profile. So any user
could overwrite their own `io.inblock.did` with **another user's DID** and
misrepresent their cryptographic identity to every client and every federating
server that reads it. The signed assertion (see the siwx-oidc repo) makes that
tampering *detectable*; this patch stops non-admin users from writing the field at
all.

**Evidence** (all read from the v1.159.0 source, 2026-09-10):

- `synapse/handlers/profile.py:700-704` — the only authorization on a custom-field
  write is the ownership check; there is no value validation anywhere in the path.
- `synapse/rest/client/profile.py:100-103` — the stable
  `/_matrix/client/v3/profile/{user}/{field}` route is registered
  **unconditionally**; `msc4133_enabled` gates only a redundant unstable alias. The
  field is writable out of the box.
- `synapse/config/server.py:561-563` — `require_auth_for_profile_requests` defaults
  to `False`, and custom fields federate via `handlers/profile.py:809 on_profile_query`.
  So a tampered value is world-readable and reaches remote servers.
- `synapse/api/auth/mas.py:274-275` — under MSC3861/MAS, `is_server_admin()` is
  literally `"urn:synapse:admin:*" in requester.scope`, which is exactly what
  siwx-oidc's minted admin token carries (`src/admin_token.rs`). Our write lands on
  the `by_admin` branch and is unaffected by the guard.
- `synapse/rest/synapse/mas/users.py:162,178,237,389,434` — the MAS shared-secret
  API passes `by_admin=True` unconditionally, so `provision_user` and the
  displayname writes are likewise unaffected.

**Upstream status** (checked 2026-09-30 with `gh pr view`). #19980 (author `Barry3D`)
is **OPEN but stalled**: `CHANGES_REQUESTED` from anoadragon453 on 2026-08-13, the
author's last push 2026-08-14, last activity a comment on 2026-09-11, and
`mergeable: CONFLICTING` against `develop`. It succeeds
[#18562](https://github.com/element-hq/synapse/pull/18562) by `anoadragon453`, which is
also still **OPEN**: no review since 2025-07-02, labels added 2026-09-23. Both implement
issue [#18525](https://github.com/element-hq/synapse/issues/18525). The maintainer has
said he may prefer to stabilise MSC4133 *first*. We should not expect this to land soon,
and we should not open a competing PR while the author is active.

**What we took, and what we deliberately left.** Only the
`synapse/config/experimental.py` and `synapse/handlers/profile.py` hunks, taken from
PR head `d4758f2d2`. Skipped: `synapse/rest/client/capabilities.py`, the three
upstream test files, and the changelog.

- The capability advertisement is **known-broken upstream** — anoadragon453 on
  `r3777635413`: once `allowed` is specified, MSC4133 says the whole thing becomes a
  whitelist, so advertising it would make clients 403 on every *other* custom field.
  That is a spec-level defect and it is the main thing blocking the PR. Skipping it
  insulates us from however upstream resolves it.
- **Accepted consequence:** enforcement without advertisement. A client that tries
  to edit the field gets a raw `M_FORBIDDEN` rather than a greyed-out control. For a
  server-managed field users should never touch, that is acceptable.
- Every skipped line is a line we do not forward-port.

**Take it from head `d4758f2d2` only.** An earlier revision of that branch lacked the
`not by_admin and` prefix (flagged by Copilot in `r3777481806` and fixed in
`f043c26fb`, 2026-08-14). Backporting an older revision would produce a guard that
blocks *our own* admin write.

**Forward-ported to v1.161.0 (2026-09-25).** Two `handlers/profile.py` hunks stopped
applying: upstream #20135 changed the tail of `set_field` (the helper's anchor), and
#20172 inserted a user-existence lookup (`404 M_NOT_FOUND` for a user that does not
exist) directly after the ownership check where our guard sits. The guard code and
its messages are byte-identical to the PR; only the anchors moved. The policy
decision, recorded in the patch header:

- **Our 403 runs before upstream's 404.** A non-admin write of a listed field is
  refused `403 M_FORBIDDEN` whatever the store says about the target user, with no
  database read. Authorization precedes resource lookup (upstream's own ownership
  403 also precedes the 404), and the policy is a property of the field, not of the
  user's row.
- **Admins are unchanged.** `by_admin` is still exempt, so siwx-oidc's minted admin
  token and the MAS API still write `io.inblock.did`; a write for a user that does not
  exist gets upstream's 404 exactly as on stock 1.161.0.
- **The status code stays 403 for PUT and DELETE.** Upstream #20173 moved its own
  "profile changes are disabled" refusals (`enable_set_displayname` /
  `enable_set_avatar_url`) from 400 to 403 per the spec, which is the code this guard
  always used, so we are now consistent with upstream rather than divergent. Upstream's
  own ownership check in `delete_profile_field` still says 400; it precedes our guard
  and is not ours to change.

No other 1.160/1.161 change adds a custom-field write path around the guarded methods
(every caller still funnels through `set_profile_field` / `delete_profile_field`,
replication included).

**Applied cleanly to v1.159.0** (the original backport) — verified, not assumed. The PR's merge base
(`c0357de4e`) carries `handlers/profile.py` and `config/experimental.py`
**byte-identical** to tag `v1.159.0`, so all five hunks land at their exact upstream
offsets under `--fuzz=0`. It does **not** apply to 1.157.x: `handlers/profile.py` is
791 lines there versus 995 at 1.159.0, and the anchors moved substantially.

**Config we set** (`entrypoints/matrix_server.sh`, `apply_did_field_protection`):

```yaml
experimental_features:
  msc4133_key_denylist: ["io.inblock.did"]
```

Denylist, **never** allowlist. `msc4133_key_allowlist` is a hard whitelist over
*every* custom profile field on the homeserver — configuring it would forbid every
other custom field our users might ever set, which is not our call to make for them.
Note also that `[]` is not `None`: an accidentally-empty allowlist bricks all
custom-field writes. Upstream's key names are kept **verbatim** so that adopting the
merged version is a no-op for our config.

**Two limits to know about, neither fixable here:**

1. **Enforcement is prospective, not retroactive.** The guard blocks new writes; it
   does not validate or migrate a value a user set *before* the config was applied.
   Upstream has the same gap (Barry3D, `r3783167037`). We close it from the other
   side: siwx-oidc re-asserts `io.inblock.did` on **every** sign-in, so a value
   written before this shipped self-heals at the user's next login without any
   janitor process.
2. **It does not cover `displayname` or `avatar_url`**, which route through
   `set_field` → `set_displayname`/`set_avatar_url` and reach the store directly,
   never touching the guarded methods. Putting `"displayname"` in the denylist would
   have zero effect. This is *desirable* here: `displayname` is the user's alias and
   must stay user-owned. The three-tier identity model (alias / MXID / DID) is
   therefore enforced structurally, not by convention.

**Test coverage.** `patches/synapse/tests/test_msc4133_write_policy.py` (7 trial
tests, run per the bump procedure above): the real field name on the stable REST route
for PUT and DELETE, the admin exemption, a stored value surviving a user overwrite and
delete, and the 403-before-404 ordering. It fails on unpatched 1.161.0 (3 failures) and
when the guard is moved after the existence lookup (verified by mutation, 2026-09-25).
Upstream's own PR tests (`tests/rest/client/test_profile.py`,
`tests/config/test_experimental.py` from #19980) also pass against the forward-port.
End to end: `siwx-oidc/tests/e2e_did_field_live.rs` (`--ignored`, run against
the local e2e harness): a user token's PUT and DELETE of `io.inblock.did` each answer
403 `M_FORBIDDEN`, while siwx-oidc's minted admin token still writes it successfully,
and an unprotected control field remains user-writable.

### Startup enforcement (added 2026-09-13)

Writing `msc4133_key_denylist` proves nothing on its own: on an **unpatched**
Synapse it is an unknown `experimental_features` key that Synapse silently
ignores, so the DID profile field stays user-writable with no signal anywhere.
`entrypoints/matrix_server.sh` therefore gates startup on three separate facts,
and refuses to start if any fails:

1. the field name satisfies Synapse's Common Namespaced Identifier Grammar (a
   name with a colon or uppercase is unreachable for *everyone*, including
   siwx-oidc's own admin PUT, which would make the denylist inert);
2. the `yq` write succeeded **and** the value is actually on disk at startup —
   re-read as the last step before `/start.py`, after every other `apply_*`
   function has had its turn, because this script runs without `set -e`;
3. the Synapse about to run genuinely enforces the key — probed by grepping
   `msc4133_key_denylist` in **both** `config/experimental.py` and
   `handlers/profile.py`, the two independent halves of "the key is parsed" and
   "the parsed key is read on the write path". The upstream *config key names*
   are the thing this repo commits to keeping verbatim, which is why the probe
   keys on them rather than on a private helper upstream may rename.

| Variable | Default | Meaning |
|---|---|---|
| `SIWX_DID_PROFILE_FIELD` | `io.inblock.did` | The protected field name. A **three-sided wire contract** — it must match siwx-oidc's `did_assertion::DID_PROFILE_FIELD` and the `siwx-oidc-auth` verifier. Changing it on one side alone silently unprotects the live field. |
| `SIWX_ALLOW_UNPROTECTED_DID_FIELD` | unset | Set to `1` to start anyway when the patch is **absent**. Downgrades that one check to a banner printed twice — once at detection and once immediately before `/start.py`, so it is the last thing in the log rather than something that scrolled away. It does **not** downgrade checks 1 or 2: a config write that did not land, or a field name that cannot be addressed, is never an intended deployment shape. |

Covered by `scripts/did-field-guard-accept.sh` (7 cases, 30 assertions), which
falsifies each gate rather than only exercising the happy path — including a `yq`
that exits 0 while writing the wrong value, which an exit-status check cannot see.

**Why a hard default is safe here:** this entrypoint is `COPY`'d into the same
image whose build applies the patch with `--fuzz=0`, so a build that loses the
patch produces no image at all. An image carrying the guard necessarily carries
the patched Synapse. The only way to pair the two is to bind-mount the entrypoint
into a stock image, which is exactly what the acceptance script does on purpose.

**Bump to v1.162.0 (2026-10-11).** Reason: MSC4502 (`is_joined`, behind
`experimental_features.msc4502_enabled`) for the patched lk-jwt-service. The patch is
unchanged and applies with `--fuzz=0` to `config/experimental.py` (2 hunks) and
`handlers/profile.py` (3 hunks); the patch header still names v1.161.0, the version it
was last forward-ported to. `SCHEMA_VERSION` 94 and `SCHEMA_COMPAT_VERSION` 84 are the same
at 1.161.0 and 1.162.0, and the two tags' `schema/main/delta/94/` listings are identical,
so 1.162 queues no background update of its own and a rollback to 1.161.0 is
schema-compatible without a check.

**Bump to v1.163.0 (2026-10-18).** Reason: routine upstream bump (1.163.0 is 1.163.0rc1 plus a
fix for starting with Redis enabled under pip). The patch applies unchanged with `--fuzz=0`
(hunk 2 of `config/experimental.py` moves by 3 lines, the other four hunks land at their
recorded positions), and the built image carries it. All seven tests of this entry pass
in the built image and fail (3 failures) on the stock image; with upstream's profile suites
(`tests.rest.client.test_profile`, `tests.handlers.test_profile`, `tests.storage.test_profile`,
`tests.config.test_experimental`, `tests.rest.synapse.mas`) 200 tests pass. 1.163 changes
nothing in the guarded methods: its only edit to `handlers/profile.py` is a docstring, and
the profile-updates stream (MSC4429) rework in `storage/databases/main/profile.py` sits
below `set_profile_field` / `delete_profile_field`. Two upgrade notes concern this
bundle: Synapse refuses to start when `limit_profile_requests_to_users_who_share_rooms` is
true without `require_auth_for_profile_requests` (this bundle sets neither), and the
Admin API refuses to create a user under MAS delegation (`PUT /_synapse/admin/v2/users/<id>`
for an unknown user answers 403). Nothing in this repository creates users that way: the
admin routes it uses are existing-user and media routes, and siwx-oidc provisions
through `/_synapse/mas/provision_user`.

**Bump to v1.164.1 (2026-10-30).** Reason: routine upstream bump; v1.164.1 is 1.164.0 plus the
msgpack fix GHSA-j586-36cw-2gc2 (memory exhaustion through the public room list) and a profile
`null` fix. The patch applies unchanged with `--fuzz=0`, offsets only (`config/experimental.py`
hunk 2 by +3 lines, the three `handlers/profile.py` hunks by +27). On an upstream v1.164.1
checkout carrying the patch, this entry's seven tests and upstream's profile suites
(`tests.rest.client.test_profile`, `tests.handlers.test_profile`, `tests.storage.test_profile`,
`tests.config.test_experimental`, `tests.rest.synapse.mas`) pass: 212 tests, 0 failures. The
`inblock_directory` tests (`synapse-modules/run-tests.sh`) pass at v1.164.1: 41 tests. What
1.164 changes for this bundle: `experimental_features.msc4222_enabled` is gone (MSC4222 is
stable), so the entrypoint deletes the key instead of setting it; the MSC4140 delayed-event
`cancel`/`restart`/`send` endpoints require an access token and answer 404 for another user's
`delay_id`, which lk-jwt-service meets from v0.8.0 with its application-service tokens (this
bundle builds v0.9.0 and requires them); profile fields reject `null` values (#20153); the
unstable MSC2965 auth metadata endpoint and well-known key are removed (the stable
`/_matrix/client/v1/auth_metadata` stays).

**Bump to v1.165.0 (2026-11-20).** Reason: routine upstream bump (1.165.0 is dated 2026-11-10 and
includes 1.164.2). Upstream lists no security advisory for it; its fixes are the TLS listener
key-exchange groups (#20374), event signature checks after a notary returns a sooner-expiring
key (#20406), a third-party invite error that became a 500 (#20401), an initial-sync membership
race (#20433) and 1.164.2's restored unstable `/auth_metadata` endpoint (#20460). The image's
installed packages differ from 1.164.1's in Authlib 1.6.12 -> 1.9.1 (joserfc added), pydantic
2.12.5 -> 2.14.1, tornado 6.5.9 -> 6.6, rpds-py 0.30.0 -> 2026.9.1 and typing_extensions; Python
is 3.13.18 at both tags (1.165 requires 3.11+, so the removal of 3.10 does not touch the image).
**The patch needed one re-anchor.** Hunk 2 of `config/experimental.py` stopped applying: upstream
rewrote the comment block above `msc4143_enabled` (MSC4143 stabilisation, #20425), and the hunk's
three trailing context lines were that block. Its start line (now -253) and those three context
lines were updated; the added lines are unchanged, so the behaviour is the same. The other four
hunks apply as before (`handlers/profile.py` at +27 lines). Upstream PR #19980 is still open at
head `d4758f2d2` (checked 2026-11-20), so the retirement condition is not met. Evidence: the
patch applies with the Dockerfile's own command (`patch -p1 --forward --batch --fuzz=0`) in a
throwaway container of the upstream image `matrixdotorg/synapse:v1.165.0@sha256:673b4223c81a…`;
on an upstream v1.165.0 checkout carrying the patch this entry's seven tests pass and fail
(3 failures) on the stock tag, and upstream's profile suites (`tests.rest.client.test_profile`,
`tests.handlers.test_profile`, `tests.storage.test_profile`, `tests.config.test_experimental`,
`tests.rest.synapse.mas`) run 212 tests with 0 failures (99 skipped); the `inblock_directory`
tests (`synapse-modules/run-tests.sh`) pass at v1.165.0: 41 tests. What 1.165 changes for this
bundle: nothing in `entrypoints/matrix_server.sh`. `GET /_matrix/client/v1/rtc/transports` is now
always served; `experimental_features.msc4143_enabled` (written every boot) still gates only the
unstable twin, and a `livekit` transport with `livekit_service_url` (what `apply_matrixrtc_config`
writes) is still valid. The new stable `m.livekit` transport type requires `url`, which this
bundle deliberately does not write (see the entrypoint comment on the application-service
registration), so it is not adopted here. The experimental server announcement rooms
(`synapse/config/server_announcements.py`) default to an empty list and are unset here.

**Bump to v1.167.1 (2026-12-18).** Reason: urgent security release (2026-12-17) fixing 5
critical federation vulnerabilities (`GHSA-8rmq-64fp-85fp`, `GHSA-gww6-985p-v6q7`,
`GHSA-x5rg-w87j-96q7`, `GHSA-85qm-j8xp-c5c8`, `GHSA-5932-7xvf-gh5q`), moderate legacy SSO
XSS (`GHSA-g6m5-2jr6-xcjx`), and `serde_json` `RUSTSEC-2026-0650`. Also carries `v1.166.0`
(Postgres 18 planner-stats delta `95/03`, sync/device-list fixes) and `v1.167.0` (built-in
MSC4195 LiveKit endpoints when no appservice proxies them; `matrix_rtc.advertise_msc4195_stable`
defaults to `false`). **The patch applies cleanly unchanged under `--fuzz=0`**, offsets only
(`config/experimental.py` hunk 2 at +55 lines; the three `handlers/profile.py` hunks at +54
lines). Upstream PR #19980 is still open at head `d4758f2d2` (checked 2026-12-18), so the
retirement condition is not met. Evidence: Python is 3.13.18 (unchanged from 1.165.0); the
Dockerfile build (`dockerfiles/Dockerfile`) applies the patch under `--fuzz=0` and imports
`inblock_directory` and `inblock_agent_marker` cleanly against
`matrixdotorg/synapse:v1.167.1@sha256:7349ce7195d8…`; on an upstream `v1.167.1` checkout
carrying the patch, this entry's seven tests pass (failing with 3 failures on stock `v1.167.1`)
and with upstream's profile/experimental/MAS suites (`tests.rest.client.test_profile`,
`tests.handlers.test_profile`, `tests.storage.test_profile`, `tests.config.test_experimental`,
`tests.rest.synapse.mas`) run 252 tests with 0 failures (153 successes, 99 skips);
`synapse-modules/run-tests.sh` (`inblock_directory` + `inblock_agent_marker`) passes 112/112
tests on SQLite. What 1.166/1.167 changes for this bundle: nothing in
`entrypoints/matrix_server.sh` (we keep `type: livekit` + `livekit_service_url`, and
`lk-jwt-service` stays on `v0.9.0` with `url: null` for MSC4502 only, so
`matrix_rtc.advertise_msc4195_stable` stays at its `false` default).

**Rollback (1.161.0 to 1.159.0).** Schema-compatible: `SCHEMA_VERSION` 94 and
`SCHEMA_COMPAT_VERSION` 84 at both tags. But 1.161 queues three background updates
that 1.159 has no handler for (`device_lists_changes_in_room_unconverted_idx`,
`e2e_cross_signing_signatures_remove_duplicates`,
`e2e_cross_signing_signatures_add_key_id_to_index`). If they are still pending, 1.159
logs `Error doing update` five times and stops running background updates altogether
(the server keeps serving). Check before rolling back:
the image has no `sqlite3` CLI, so
`docker compose exec matrix_synapse python -c "import sqlite3; print(sqlite3.connect('/data/homeserver.db').execute('SELECT update_name FROM background_updates').fetchall())"`
must not list any of the three.

**Rollback (1.163.0 to 1.162.0).** Schema-compatible without a check: `SCHEMA_VERSION` 94 and
`SCHEMA_COMPAT_VERSION` 84 at both tags. 1.163 adds one table,
`destination_rooms_sticky_events_backlog` (delta `94/11`: a per-destination, per-room backlog of
unsent MSC4354 sticky events, with a foreign key to `rooms` that cascades on delete), and queues
no background update. 1.162 ignores the extra table. Sticky events are experimental
(`msc4354_enabled`, off by default and not set here), so the table stays empty on this bundle.

**Rollback (1.164.1 to 1.163.x).** Schema-compatible: `SCHEMA_VERSION` 94 -> 95 and
`SCHEMA_COMPAT_VERSION` stays 84. Delta `95/01_foreground_event_edges_state_cleanup.py`
(Postgres only) forces the old background update `event_edges_drop_invalid_rows` (schema 71)
in the foreground at startup when it is still pending, which can lengthen the first start;
otherwise it is a no-op. Check before the bump with
`SELECT update_name FROM background_updates WHERE update_name='event_edges_drop_invalid_rows';`.
1.164 stops using `delayed_events_stream_pos`, so after a rollback 1.163 resumes delayed-event
handling from a stale position (low impact). 1.164 queues no background update 1.163 lacks.

**Rollback (1.165.0 to 1.164.1).** Schema-compatible: `SCHEMA_VERSION` 95 and
`SCHEMA_COMPAT_VERSION` 84 at both tags, so 1.164.1 starts on a database that 1.165.0 has
migrated. 1.165 adds two deltas, both under `95/`. `02_server_announcements.sql` creates the table
`server_announcement_rooms`, which 1.164.1 ignores and which stays empty here (the feature is
experimental and unset). `02_users_lower_name_index.sql` queues the background update
`users_lower_name` (an index on `lower(name)` of `users`), and **1.164.1 has no handler for it**:
while it is still pending, 1.164.1 logs `Error doing update` five times and stops running
background updates altogether (the server keeps serving; checked in 1.164.1's
`background_updates.py`, where an unknown update name is a `KeyError`). Check before rolling back
that `SELECT update_name FROM background_updates WHERE update_name='users_lower_name';` returns no
row; do not assume it has finished, it runs in the background after the first 1.165 start.

**Rollback (1.167.1 to 1.165.0).** Schema-compatible without a background-update wait:
`SCHEMA_VERSION` moves 95 -> 96 (readers of `state_groups_state` treat a NULL `event_id` as a
tombstone; nothing writes such rows yet) and `SCHEMA_COMPAT_VERSION` stays 84, so 1.165.0 starts
cleanly on a database 1.167.1 has touched. No new background updates are queued. The only new
SQL delta is `delta/95/03_device_lists_changes_in_room_stats.sql.postgres`, which updates
Postgres query-planner column statistics only (`SET STATISTICS 1000` on `room_id`,
`n_distinct = -0.05` on `stream_id` in `device_lists_changes_in_room`) and leaves table schemas
and data unchanged.

**Retirement condition.** #19980 (or a successor implementing issue #18525) merges
and ships in a Synapse release we have adopted, with the guard still exempting
`by_admin`. Then delete this patch; the `homeserver.yaml` denylist entry stays. If
upstream lands *different* config key names, the entrypoint's `yq` lines change with
the same commit that drops the patch.
