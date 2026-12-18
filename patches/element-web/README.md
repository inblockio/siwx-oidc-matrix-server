# Element Web vendored patches — the registry

This directory is the **complete, canonical list of every modification we apply to
upstream Element Web source** before building, and to the Element Call embedded build
that the image serves (entries 18 and 19, whose patch files live in
[`patches/element-call/`](../element-call/)). `dockerfiles/Dockerfile.element` is the
single build source for the element-web image that CI publishes from `main`, and it
applies exactly the patches listed here, each with `git apply --verbose` so **a patch
that stops applying fails the image build loudly** — never silently at runtime.

**License.** The patches in this directory are not Apache-2.0 like the rest of the
repository. Each change is licensed like the Element Web file it changes, which for the
code the image ships means AGPL-3.0-only OR GPL-3.0-only. A docs file, an Apache-2.0 test
and two tests that adapt an AGPL-only harness differ; [`NOTICE`](../../NOTICE) lists them.
Entries 18 and 19 change Element Call, which is AGPL-3.0-only OR LicenseRef-Element-Commercial,
so those changes are AGPL-3.0-only (NOTICE).

Rules of this registry:

1. **No patch without an entry here.** Every entry states *what*, *why*, the *evidence*
   that made it necessary, its *upstream status*, and its *retirement condition* — the
   observable fact that lets us delete it. A patch nobody can retire is a fork forever.
2. **No behavioral patch without test coverage.** User-visible behavior gets a Playwright
   leg in the siwx-oidc repo's Element suite (`e2e/element/`); the entry names the spec
   file and the test IDs, and says plainly where there is none (entry 5 today).
   **Unit tests a patch carries run in CI.** Every test file a patch adds or modifies
   (`*.test.ts(x)`, `*-test.ts(x)`, `*.spec.*`, except Playwright specs under `playwright/`)
   runs on the patched tag tree in the `Element patch unit tests` job of
   `.github/workflows/checks.yml`, which builds `dockerfiles/Dockerfile.element --target
   patch-tests`, i.e. runs `scripts/element-patch-tests.sh`. The files are derived from the
   patches' `+++ b/` paths, never listed by hand, and each goes to the runner that owns it
   at the tag (vitest or jest; from v1.12.31 upstream has no jest, and vitest owns every
   file); a test file no runner would execute fails the job. A patch
   that adds a vitest config (entry 11's `vitest.browser.copy-md.config.ts`) has that config
   run too, in headless Chromium (the stage runs on bookworm, because Playwright 1.63 no
   longer installs Chromium on Debian 11). The only exception is
   [`patch-tests-known-red.txt`](patch-tests-known-red.txt): a test that is red on the
   unpatched tag as well, with reason and evidence. A test red only with our patches is a
   defect, not an exception. The script has one fixup, documented in its header: jest at
   v1.12.29 cannot load suites that import `matrix-js-sdk` until `content-type` joins its
   `transformIgnorePatterns` allowlist, so the script adds it on the command line. It is
   unused from v1.12.31, which has no jest.
   **Every entry also has a marker:** a fixed string, listed in
   [`markers.tsv`](markers.tsv), that is present in our build and absent from stock
   upstream at the same tag, with the proof under "Marker discrimination record" at the
   bottom of this file. A marker proves that the entry's code reached the built or served
   app, nothing more; it does not stand in for a leg. `scripts/check-patch-registry.sh`
   fails when an entry has no row or a row names no entry, `dockerfiles/Dockerfile.element`
   fails the build when a row is missing from the built webapp, and
   `scripts/element-patch-markers.sh <element_url>` runs the rows against a served
   deployment.
3. **Upstream-first.** Three classifications, and only one is permanent:
   - **UPSTREAM DEFECT** — interim carrier for an upstream bug. File the issue/PR and
     link it here.
   - **UPSTREAM-TRACKED** — a feature we are actively trying to get merged upstream.
     Also an interim carrier. The vendored patch and the upstream PR must be kept in
     sync; drifting them splits our deployment from what reviewers are reading.
     **One sanctioned exception existed** (a maintainer decision, 2026-09-13; it ended on 2026-11-05 when #34718 was closed, leaving no PR to keep in sync): entry 6's vendored
     patch deliberately LEADS PR #34718 by the non-blocking-load work, because prod
     needed that before upstream was ready to receive it. A deliberate lead is only
     allowed when it is (a) recorded in the entry, (b) pinned to a named provenance
     commit on a branch of our fork, and (c) carries a stated condition for closing
     the gap. Unrecorded drift is still forbidden — that is the whole point of the
     rule. A second, test-only exception for entry 9 (a maintainer decision,
     2026-10-05) closed on 2026-11-04 without ever taking effect; see that entry.
   - **POLICY** — deployment policy that is not upstreamable. The only permanent
     residents.
   Today no entry is UPSTREAM-TRACKED. Entry 6 (`browser-eventindex`) was, until
   [element-web#34718](https://github.com/element-hq/element-web/pull/34718) was declined and
   closed on 2026-11-05; it is now a FEATURE with a parked upstream route (see the entry).
   Entry 9 stays an UPSTREAM DEFECT, but its fix is filed as
   [element-web#35242](https://github.com/element-hq/element-web/pull/35242) (see the
   policy exception below) and its vendored patch is byte-for-byte the prepared PR diff,
   so the same no-drift discipline applies to it.
   Pushing to an upstream PR that a registry entry mirrors is not finished until the
   vendored patch is re-copied (and the entry's provenance updated) in the same change:
   on 2026-09-29 the SonarCloud follow-up to #35242 (`246724f407`) drifted entry 9 by
   24 lines because this step was missing.
4. **Tag-bump procedure** (do this for every `ELEMENT_WEB_TAG` change). Change
   `ARG ELEMENT_WEB_TAG` and `ARG ELEMENT_WEB_COMMIT` in `dockerfiles/Dockerfile.element`
   **together**: the build fails when the tag does not resolve to that commit, which is what
   stops a tag moved upstream from changing what we ship. Look the commit up with
   `git ls-remote https://github.com/element-hq/element-web 'refs/tags/<newtag>^{}'`.
   Then try every patch against a fresh clone of the new tag:
   ```bash
   ewcheck="$(mktemp -d)"
   git clone --depth 1 --branch <newtag> https://github.com/element-hq/element-web.git "$ewcheck"
   for p in $(grep -oE 'patches/element-web/[a-z0-9-]+\.patch' dockerfiles/Dockerfile.element); do
     git -C "$ewcheck" apply "$PWD/$p" && echo "OK $p" || { echo "FAIL $p"; break; }
   done
   ```
   Apply IN DOCKERFILE ORDER (several patches touch `en_EN.json`; order is load-bearing).
   The character class must admit digits: until 2026-09-29 it read `[a-z-]+`, which
   silently skipped entry 10 (`sw-media-401-token-retry.patch`), so the loop reported
   nine OKs and never tried the tenth. Check that it prints one line per numbered entry.
   For each failing patch, consult its retirement condition **before** forward-porting:
   an upstream-defect patch that no longer applies often means upstream changed that
   code — check whether they fixed it, and if so DROP the patch, don't port it by reflex.
   Once they apply, re-prove the markers against the new tag's stock image (last section of
   this file): the Dockerfile fails the build on a row that no longer holds, and a row that
   stock now also carries (upstream shipped the string) no longer discriminates.

   **Entries 18 and 19 are not in that loop**: they patch Element Call, not Element Web, and
   their patch files are in `patches/element-call/`. At every bump read the version of
   `@element-hq/element-call-embedded` in the new tag's `apps/web/package.json`. The build
   fails when it differs from `ARG ELEMENT_CALL_STOCK_VERSION` in `deps`, so a bump cannot
   silently serve an older Element Call than the one Element Web moved to. When it moved,
   rebase the `element-call` stage: new `ELEMENT_CALL_TAG` and `ELEMENT_CALL_COMMIT`
   together (`git ls-remote https://github.com/element-hq/element-call 'refs/tags/<tag>^{}'`),
   try the two patches, 18 and then 19, against a fresh clone of that tag (`git apply --check`
   of each after applying the one before it), and read the retirement conditions of entries 18 and 19 before
   forward-porting either (entry 19 names `element-call#4127` to check first; former entry 20,
   `0200-functional-members-ringing`, was retired on Element Call v0.30.0+ when `element-call#4326` merged).

   **4b. Upstream refresh (every tag bump, from the repo root).** First, refresh the
   upstream status of every upstream link in both registries and update each entry's
   upstream-status line with what it prints:
   ```bash
   grep -ohE 'github\.com/element-hq/[a-z-]+/(pull|issues)/[0-9]+' patches/*/README.md | sort -u \
     | sed -E 's#github\.com/([^/]+/[^/]+)/(pull|issues)/#\1 #' | while read r n; do
       gh api "repos/$r/issues/$n" --jq "\"$r#$n \(.state) merged=\(.pull_request.merged_at) last=\(.updated_at[0:10])\""; done
   ```
   Second, compare every entry under the no-drift discipline (rule 3) against its PR's
   current diff. The added/removed lines must be identical (the `index` lines and hunk
   offsets may differ); no output before the echo means no drift:
   ```bash
   pm() { grep -E '^[+-]' | grep -vE '^(\+\+\+|---) '; }
   diff <(gh api repos/element-hq/element-web/pulls/35242 -H 'Accept: application/vnd.github.diff' | pm) \
        <(pm < patches/element-web/sw-versions-no-cache-on-error.patch) && echo "entry 9: no drift"
   ```
   Entry 6 has no PR to compare against since #34718 was closed (2026-11-05); compare it
   against its named provenance commit only. The #34718 gate of the upstream filing
   policy below is resolved (FAILURE, 2026-11-05) and is not evaluated again.
5. **Non-`.patch` deltas count too.** The runtime stage of Dockerfile.element also
   modifies the served app; those deltas are listed at the bottom of this file.
6. **The repo README mirrors this list.** Its "Upstream deviations (patches)" section
   carries one line per entry, and its "Dependencies" table carries `ELEMENT_WEB_TAG` and
   `ELEMENT_WEB_COMMIT`.
   Adding, dropping or renumbering a patch, or bumping the tag, updates the README in
   the same commit.

---

## Upstream filing policy (ruling, 2026-09-01)

Three patches (2, 3, 4) are marked "not yet filed upstream". **Do not file them
yet.** Filing is gated on the outcome of entry 6.

**The reasoning:** upstream engagement has an unknown price here. Rather than
pay it three more times on faith, entry 6 (`browser-eventindex`,
element-hq/element-web PR **#34718**) is the pilot. Its outcome decides whether
filing is worth repeating.

- **If #34718 succeeds** -> file 2, 3 and 4. Entry 4 goes first: it is already
  PR-shaped and carries the upstream unit-test edit, so it is the cheapest.
- **If #34718 fails** -> do NOT file the others. Carry them as vendored patches
  and stop treating "not yet filed" as a TODO.

**The gate must be evaluable, so define the outcomes rather than eyeballing it:**

| Outcome | Meaning |
|---|---|
| SUCCESS | Merged, **or** a maintainer explicitly commits to merging it after changes. |
| FAILURE | Closed unmerged, explicitly rejected, **or** no maintainer engagement for 3 months. |
| AMBIGUOUS | Maintainers want a substantially different implementation. Engagement works but costs more than one PR's worth; re-decide, do not auto-file. |

**Exception (a maintainer decision, 2026-09-28): entry 9 is filed now** (issue #35241, PR #35242). This policy gates only entries
2, 3 and 4 on #34718; entry 9 (`sw-versions-no-cache-on-error`) is a defect that breaks
all media for users on servers that enforce authenticated media, and filing it was
ordered explicitly. Entry 10 is not covered by this exception (see its entry).

**Evaluate at the next Element tag bump, or 2026-12-01, whichever comes first.**
Without a date this becomes an indefinite wait and the three patches stay in
limbo by default.

**Evaluated 2026-10-18 (v1.12.29 -> v1.12.32 bump): no outcome yet, nothing filed.**
None of the three definitions holds. Not SUCCESS: #34718 is open and unmerged, and
no maintainer has committed to merging it. Not FAILURE: it is open, and the last
maintainer activity is 2026-09-13 (the assigned crypto reviewer, uhoreg, away "for a
couple weeks"), so the three-month mark falls on 2026-12-13. Not AMBIGUOUS: the one
review (CHANGES_REQUESTED, 2026-09-03, five points) asked for changes within this
design, and the author answered all five on 2026-09-12; no re-review since. GitHub
reports `mergeable_state: dirty` (it conflicts with `develop`, which now carries the
tokenizer-mode change to `initEventIndex`, #33048). 18 conversation comments, 5 review
comments, labels unchanged. Entries 2, 3 and 4 stay unfiled; re-evaluate on
2026-12-01 or at the next tag bump, whichever comes first.

**Evaluated 2026-11-05, on the event rather than the date: FAILURE. Entries 2, 3 and 4
are not filed.** Both FAILURE clauses hold. Explicitly rejected: after a team discussion
the assigned crypto reviewer, uhoreg, wrote that Element is "not willing to merge this at
this time", because it lacks the capacity to support it and message search on Element Web
is a lower priority
([comment](https://github.com/element-hq/element-web/pull/34718#issuecomment-6669961896)).
Closed unmerged: the author thanked both maintainers and closed it on 2026-11-05
([comment](https://github.com/element-hq/element-web/pull/34718#issuecomment-6671159155)).
Not AMBIGUOUS: the route Element offered (move message search, Seshat included, into the
module API) is not a different implementation of this feature for core but a separate,
generic change after which the feature lives outside Element; it is parked (entry 6).
As this policy says: carry 2, 3 and 4 as vendored patches and stop treating "not yet
filed" as a TODO. Entry 9's filing (#35242) is an exception outside this gate and is
unaffected. Repo issue #27 decides whether the gate extends to entry 11; this outcome is
an input to that decision, not the decision. The pilot measured a feature PR, while 2, 3
and 4 are defect fixes, so revisiting them is a maintainer decision this outcome does not
make.

**Baseline as of 2026-09-01** (so drift is measurable, not remembered):

- #34718 open, not draft, not merged. Opened 2026-08-15, last activity
  2026-08-31.
- CI **green** (4 passed, 2 skipped, 0 failed). `mergeable_state: unstable`
  reflects a pending required check, NOT a broken build. Nothing here is
  blocked on us.
- 9 conversation comments, **0 review comments**. Discussion is at the
  should-we/how-should-we level, not line-by-line review.
- Labels `T-Enhancement`, `Z-Community-PR`. Framed as a feature rather than a
  defect, and flagged as an outside contribution, both of which historically
  move slower than maintainer-authored fixes.

## Entry 5: keep (ruling, 2026-09-01)

`auto-approve-check-code` was challenged on cost/benefit: it is the only patch
here that fixes no defect, it modifies an MSC4108 device-linking security
ceremony, and it carries a standing re-review obligation at every Element bump,
all to remove one click. **Ruled: keep it.** The deliberate read-and-type of the
check code is the security property; the extra Continue click is not, and the
ceremony friction it removes is worth the maintenance. Recorded so this is not
re-litigated each time someone audits the registry.

## Summary

| # | Patch | Purpose | Gate |
|---|---|---|---|
| 1 | `force-first-device-recovery` | Makes 4S recovery-key setup **mandatory on the first device**, so every later device has cross-signing secrets to join against. Deployment policy, permanent. | none |
| 2 | `setup-encryption-busy-wedge` | Recovers from an upstream post-verification `Phase.Busy` dead end that is indistinguishable from "verification failed" to the user. | none |
| 3 | `honest-qr-disabled-reason` | When "Show QR code" is blocked by **this session's own** crypto state, stop reporting it as the account provider not supporting device link. The stock string is simply false for us and hides the actual remedy. | none |
| 4 | `offer-verify-current-session` | `DeviceVerificationStatusCard` gave an unverified **current** session a card with no action and no reason, leaving the destructive identity reset as the only visible exit. | none |
| 5 | `auto-approve-check-code` | MSC4108 QR device-link check-code auto-approves once both digits are typed. The deliberate read-and-type is the security property; the extra confirm click is not. | none |
| 6 | `browser-eventindex` | A `BrowserEventIndexManager` implementing `BaseEventIndexManager` so E2EE room search works in hosted Element Web, with a **non-blocking** load so a large index cannot delay app start, bounded crawl/memory/disk budgets, a chunked encrypted store, and a streamed cold scan for what is on disk outside the resident window. Upstream PR #34718 plus increments A, B, C, D-core and E, which lead it, and the fifth carry's edit and redaction fixes of the cold tier, and the sixth carry's (a deleted, edited message stays deleted across crawls; the disk budget counts each chunk once). Carried onto v1.12.32 on 2026-10-18, where Desktop's search tokenizer-mode choice is not offered for this index. | labs flag `feature_web_event_index` (off unless set; this repository's config sets it) |
| 7 | `show-attested-did` | Shows the provider-attested DID (`io.inblock.did`) under the MXID in the member panel and in All settings -> Account. | none |
| 8 | `resolve-did-search` | A DID typed into Spotlight or the invite/DM dialog resolves to the user's MXID. Depends on 7. | none |
| 9 | `sw-versions-no-cache-on-error` | The service worker never caches a failed `/versions` check, retries it anonymously, and shares one check per server. | none |
| 10 | `sw-media-401-token-retry` | A media request that 401s with the stored token waits (5 s bound) for the app's refresh and retries once. | none |
| 11 | `copy-markdown` | Right-click "Copy Markdown" directly above Pin: copies a text, notice or emote message as clean CommonMark + GFM, converted from `formatted_body` (no HTML emitted), instead of the lossy rendered-text copy or the JSON of View source. | none |
| 12 | `sw-idb-reconnect` | The IndexedDB connection the service worker reads the access token through is dropped on close and on version change and reopened once on a closing connection, so a failed connection no longer sends every media request without a token for the worker's whole life. | none |
| 13 | `room-retention` | Disappearing messages. A picker in Room Settings -> Security & Privacy writes `m.room.retention`, a timeline notice says who changed it, and events older than the room's `max_lifetime` are hidden in the client, also while the room is open. | config key `io.inblock.room_retention` |
| 14 | `client-views-host` | Host layer for alternate user interfaces ("kits", first: Rocket.Chat): a switch in the user menu mounts a kit from `/kits/<id>/` in a same-origin iframe fed by Element's own view models. Five small hunks (pin, room list, call notifications, settings rollback, picture-in-picture) also change stock behaviour. | config key `client_views` AND `features.feature_client_views: true` |
| 15 | `client-views-room-retention` | Disappearing messages in the Rocket.Chat face, on top of 13 and 14: a "Disappearing messages" entry in the Room Information card (opens Room Settings on Security & Privacy), an `expired` stub and one timer in the bridge for a message past the room's lifetime, and a notice line for a change of the lifetime. Forks three files of 14. | config key `io.inblock.room_retention` AND the two gates of entry 14 |
| 16 | `room-retention-indicator` | A room whose messages are deleted automatically says so: a clock before its name in the room list (label and tooltip "Messages are deleted after 2 weeks") and a line under the name in the room header ("Messages here are deleted after 2 weeks"), both from the room's `m.room.retention` and live; the Rocket.Chat face gets the same two through `ViewRoom.retention` and the kit. | config key `io.inblock.room_retention` (the face part also needs the two gates of entry 14) |
| 17 | `calls-open-in-aqua-meet` | A per-user setting "Calls open in" (Settings, Voice & Video; values "aqua-meet" and "Element call", starting on "Element call"). With "aqua-meet", a click on the call button, the header Join, the ring toast or the timeline call tile opens the room's call in ONE aqua-meet window (named `aqua-meet-call`, brought to the front, never reloaded by a second click) instead of starting Element's call; a video room keeps Element's call. Effective at the next click, no reload of Element. | config key `io.inblock.aqua_meet` (`{"url": "https://<aqua-meet>"}`); absent means no setting and stock behaviour |
| 18 | `0180-bt-audio-output` | Patch to the **Element Call** embedded build, not to Element Web (file in `patches/element-call/`, built by the `element-call` stage): calls stay audible with Bluetooth headsets. A Windows hands-free output rule, an audio-output guard that holds LiveKit's remote audio on the chosen output and replays it after device or microphone changes, and autoplay-block reporting. | none |
| 19 | `0190-media-key-recovery` | Second patch to the **Element Call** embedded build (file in `patches/element-call/`, built by the same `element-call` stage, applied after 18): a call recovers when a media E2EE key is lost. The widget client's call-key to-device sends are retried and sent again, and a watchdog re-sends our own call membership with a fresh `created_ts` when a remote stays undecryptable without a key. | none |

Entry 6 is gated by a labs flag:

```
feature_web_event_index === true   -> ON (config.json `features`, or per-device in Labs)
feature_web_event_index === false  -> off
feature_web_event_index unset      -> OFF. There is no hostname fallback any more.
```

`config/element-config.json` in this repository sets the key to `true`. The older key
`feature_inblock_encrypted_search` is dead: nothing reads it. Until 2026-09-13 the patch
also turned the feature on by hostname (`STAGING_HOSTS`); that fallback is gone, so a
note calling the feature "staging only" or "gated off by hostname" describes a gate that
no longer exists.

Entry 14 is gated twice: the `config.json` key `client_views` (a list of kits) and the labs setting
`feature_client_views`, which a deployment sets to `true` under `features` in `config.json`. Both absent means stock
Element (proved by `ClientViews.stockParity.test.tsx`), with the five ride-along exceptions named in entry 14. Neither
key is in `config/element-config.json`.

Entry 15 acts only inside the face: it needs the two gates of entry 14 and the `config.json` key `io.inblock.room_retention` of entry 13.
With that key absent no timer, stub or notice line exists and the Room Information card is as in entry 14.

Entry 16 is gated by the same key `io.inblock.room_retention` of entry 13: with it absent no clock, no header line and no
`ViewRoom.retention` exists, and nothing listens for retention events; a room without a positive integer `max_lifetime` looks
exactly like stock with the key set too. Its face part runs only under the two gates of entry 14.

Entry 17 is gated by the `config.json` key `io.inblock.aqua_meet`, an object whose `url` is the aqua-meet address
(`{"io.inblock.aqua_meet": {"url": "https://dev.meet.inblock.io"}}`; only its origin is used, http or https). With the key absent,
not an object, or without a usable `url`, the setting "Calls open in" is not shown and every call is Element's own, whatever an
account stored earlier; tests prove it. With the key set the setting starts on "Element call": nothing changes for an account
that never touched it. A deployment may change the starting value with `setting_defaults`
(`{"InBlock.callsOpenIn": "aqua-meet"}`); that is a decision of its owner, not of this entry. `config/element-config.json` in
this repository does not carry the key; a deployment's own config does (set through aqua-ops).

Entry 13 is gated by the `config.json` key `io.inblock.room_retention` (an object with the picker's
choices): key absent, null or not an object means stock Element, and tests prove it. `config/element-config.json`
in this repository does not carry the key; a deployment's own config does (set through aqua-ops).

Which build a given deployment runs, and so which of these entries it carries, is
recorded by that deployment, not here.

## Which Dockerfile applies what

**One Dockerfile, all nineteen patches.** `dockerfiles/Dockerfile.element` applies every
numbered patch below, in this file's order. **8 depends on 7** and **10 depends on 9**;
each must stay after the entry it depends on (see their Order notes). **11 is applied
after 1-10**: its `en_EN.json` hunk was generated against the tree with
1-10 applied. **18 patches Element Call, not Element Web**: it is applied in its own build
stage `element-call`, which precedes `deps`, to a clone of Element Call, and stage `deps`
then replaces the `dist/` of the installed `@element-hq/element-call-embedded` package with
that stage's build, right after `pnpm install`. It touches no Element Web file, so it is
independent of 1-17 and of their order. **19 patches Element Call too**: it is applied in the
same stage right after 18, because it is generated on top of the tree with 18 applied (the two
change no file in common). Until 2026-09-01 a
separate `dev` branch applied a different subset; that branch was merged into `main` and
deleted, so there is a single Dockerfile.

A tag bump must try every Element Web patch (1-17) in this file's order, and check entries
18 and 19 as rule 4 says. **12 is applied after 11**; it touches
only `apps/web/src/utils/StorageAccess{,.test}.ts`, no file of 1-11. **13 is applied after 12**;
of the stock files it changes only `en_EN.json` is also changed
by an earlier entry (1-8, 11), in a different place (its hunk is generated on the tree with 1-12
applied), so a tag bump that moves the `room_settings` or `room_list` neighbourhood of that file
needs only a context port. Entry 13 is gated by the `config.json` key `io.inblock.room_retention`
(not by a labs flag): key absent means stock Element.
**14 is applied after 13**: it shares four stock files with 1-13
(`MatrixChat.tsx`, `MatrixChat.test.tsx`, `en_EN.json`, `settings/Settings.tsx`), in different places, and
changes `packages/shared-components` (`UserMenu.tsx` and its `en_EN.json`), so the `patch-tests` stage rebuilds that
package's `dist/` after the patches. Entry 14 is gated by `client_views` and `features.feature_client_views`.
**15 is applied after 14**: it changes four files that entry 14 added or changed
(`ViewModelBridge.ts`, `types.ts`, `RoomSummaryCardView.tsx`, `RoomSummaryCardViewModel.ts`, plus their tests) and `en_EN.json`.
It is gated by `io.inblock.room_retention` and by the two gates of entry 14.
**16 is applied after 15**: it changes two files of entry 14 that entry 15 also changed
(`ViewModelBridge.ts`, `types.ts`, in other places), `en_EN.json` next to the `room_retention` keys of entries 13 and 15, and
`packages/shared-components` (the room list item view), so the `patch-tests` stage rebuilds that package's `dist/` as for 14.
It is gated by `io.inblock.room_retention`.
**17 is applied after 16**, last of the Element Web patches: it changes `RoomViewStore.tsx` and `settings/Settings.tsx`
(both also changed by entry 14, in other places), `VoiceUserSettingsTab.tsx` (no other entry) and `client-views/ClientViewGate.tsx` (added by entry 14), `en_EN.json` (the `settings|voip`
and `voip` groups, next to keys of 1, 3-8, 11 and 13-16), and adds files only it uses. It changes no `packages/shared-components` file.
It is gated by `io.inblock.aqua_meet`.

---

## Source patches (applied to the upstream tree, in Dockerfile order)

### 1. `force-first-device-recovery.patch` — POLICY (permanent)

- **What:** makes 4S recovery-key setup mandatory on the first device
  (`MatrixChat.tsx` + setup flow), carries the raw-authed-GET 4S probes with the
  **body-read fix** (`!!r?.key` so a `{}` tombstone is never mistaken for active 4S),
  guards `onCompleteSecurityE2eSetupFinished` with a single-modal / re-entrancy mutex
  (`forceRecoveryInFlight || Modal.hasDialogs()`, preventing stacked modals or preemption of
  an active MSC4312 approval card), re-evaluates `shouldForceVerification()` after initial
  sync on restore (eliminating post-`Done` re-prompts), and hardens `ResetIdentityBody.tsx`
  with a quantified backup-key loss preview (`reset_backup_loss_count`) plus `try/catch/finally`
  error recovery so cancelling interactive auth never wedges Continue disabled.
- **Why we maintain it:** every later device joins via cross-signing secrets that must
  exist somewhere durable; without forced first-device recovery, accounts are created
  that can never verify a second device (the MSC4108/QR prerequisite is client-side and
  invisible to the server). The body-read fix is the root-cause fix of the
  owner-reported prod reset failure (2026-08-01).
- **Evidence:** two siwx-oidc maintainer write-ups of 2026-08-01 and 2026-08-02 (the
  Element X verification open question, §4, and its resolution walk), no longer in that
  repository's published tree.
- **Upstream status:** the forced-setup half is NOT upstreamable (deployment policy).
  The `{}`-tombstone half IS an upstream defect and is already reported.
- **Tracking:** [element-hq/element-web#29133](https://github.com/element-hq/element-web/issues/29133)
  "Element offers to verify with Security Key when security key has been deleted",
  **open**, `T-Defect S-Minor A-E2EE-Cross-Signing`, filed by **richvdh (Element's
  crypto lead)** 2025-01-29, no activity since. Its repro sets
  `m.secret_storage.default_key` to `{}`: the exact tombstone our probes handle.
  Do not file a duplicate.
- **No upstream fix is coming for the root cause.** MSC3391 ("API to delete account
  data", matrix-spec-proposals#3391) was **closed after FCP with no maintainer
  interest**, and matrix-js-sdk `setDefaultKeyId` documents the `{}`-as-delete
  convention as deliberate. So the tombstone half of this patch is effectively
  permanent, not "carry until fixed". Verified 2026-09-01.
- **Retirement:** only if upstream ships an equivalent forced-recovery deployment option.
- **Coverage:** siwx-oidc `e2e/element/`. Gating: `ew-journey-reset-after-no-recovery.spec.mjs`
  EW-R1 (cancel recovery, log out, log in again, reset the identity); `ew-journey-exits.spec.mjs`
  EW-J1, EW-J4 and EW-J5 (every screen of the forced wizard offers an exit; cancelling or
  dismissing it neither strands the user nor exempts them), and EW-J2 for the reload path;
  `ew-recovery-entry.spec.mjs` EW-R1-0 (after the wizard, the cross-signing master is in 4S)
  and EW-R1-1 (a reload restores the app or offers a recovery-key entry that works);
  `ew-login.spec.mjs` EW-L1b; `ew-clickpath.spec.mjs` EW-C1 (a fresh user is walked through
  the wizard: `wizard === true`); `ew-u3prime-no-forced-reset.spec.mjs` EW-U3P-0 (control: a
  real `M_NOT_FOUND` takes the create path); `ew-pr133-reset-popup.spec.mjs` EW-PR133-1..2
  (first-device 4S setup, quantified backup-key loss preview, 401 -> `/account` popup ->
  `authDone` auto-retry, popup-blocked / cancel recovery); `ew-window-occlusion.spec.mjs`
  EW-WIN-1, EW-WIN-3 (single-modal unoccluded journey, post-`Done` reload stability,
  indeterminate 502 4S probe unlock-only guard). Unit tests carried in `MatrixChat.test.tsx`
  and `ResetIdentityPanel.test.tsx` (backup-count loss preview and cancel/error recovery).

### 2. `setup-encryption-busy-wedge.patch` — UPSTREAM DEFECT (carry until fixed)

- **What:** recovers from the post-verification `Phase.Busy` dead end in
  `SetupEncryptionBody`/`SetupEncryptionStore` (verification succeeds cryptographically
  while the view sits busy with zero buttons), incl. the `usePassPhrase` 4S-unlock path.
  When the 10 s readiness poll exhausts without `getCrossSigningKeyId()`, transitions out
  of buttonless `Phase.Busy` back to `Phase.Intro` with `verificationTimeout = true` and a
  visible alert (`busy_timeout_title`) so Retry / Reset / Sign out exits are restored
  without ever claiming `Phase.Done`.
  Log marker: `cross-signing not ready 10s after verification` (used by deploy audits).
- **Why:** the wedge is indistinguishable from "verification failed" for the user; it
  was amplifier-class in the verify-session-loop forensics.
- **Evidence:** `ew-verify-sas.spec.mjs` header (assertion [8] fails on `Phase.Busy` unpatched,
  observed at 1.12.20); still applies cleanly at 1.12.24 **and at 1.12.26** (2026-08-30
  bump) — i.e. upstream has NOT restructured or fixed the Busy handling, so the
  retirement condition below is NOT met and the patch is carried forward unchanged.
- **Upstream status:** related upstream report exists; ours is not separately filed.
- **Tracking:** [element-hq/element-web#29553](https://github.com/element-hq/element-web/issues/29553)
  "In verification dialog, 'Verify with Recovery Key or Phrase' does nothing if 4S
  secrets are encrypted with the wrong 4S key", **open**, **`S-Major`**, filed by
  **richvdh**, last updated 2025-08-22, still unfixed after a year. Same symptom class
  (recovery-key verification silently dead-ends) but a **different trigger**: theirs is
  a 4S key mismatch, ours is `Phase.Busy` after a verification that already SUCCEEDED.
  Treat as related, not identical. #30551 was closed as a duplicate of it.
  Verified 2026-09-01.
- **Retirement:** a tag bump where the patch no longer applies because upstream
  restructured/fixed the Busy handling, or an upstream fix lands. Drop, don't port.
- **Coverage:** siwx-oidc `e2e/element/`: `ew-h3-second-device-walk.spec.mjs` H3-C (a
  B-initiated "Use another device" walk reaches a verified session) is the leg that gates.
  `ew-verify-sas.spec.mjs` EW-V1 has assertion [8] (the second session reaches a usable app
  shell after SAS); it is an assertion inside EW-V1, not a test of its own, so a failure in
  it names EW-V1. `ew-recovery-entry.spec.mjs` EW-R1-2 and `ew-journey-add-device.spec.mjs`
  EW-D1 sample the ceremony view for the wedged state (`T_C_Wedged`);
  `ew-window-occlusion.spec.mjs` EW-WIN-2 asserts the 10 s busy-timeout transition back to
  `Phase.Intro` with `setup-encryption-busy-timeout` and unoccluded controls. Carries a
  vitest unit test in `SetupEncryptionStore.test.ts` pinning 10 s timeout exit from
  `Phase.Busy` to `Phase.Intro`.

### 3. `honest-qr-disabled-reason.patch` — UPSTREAM HONESTY DEFECT (carry until fixed)

- **What:** when "Show QR code" (Link new device) is blocked because *this session's own
  crypto is not ready* or is in a **half-reset** state (local master key / 4S secrets
  diverged from the server's published `/keys/query` master key), upstream shows
  **"Not supported by your account provider"** (or enables QR linking into an orphan
  device). Patch adds `probeQrCryptoReadiness()` (checking `isCrossSigningReady()`,
  local-vs-server master key consistency, and `exportSecretsBundle()` readiness),
  re-evaluates on `devices` + `CryptoEvent.UserTrustStatusChanged` / `KeysChanged` AND at
  click time in `SessionManagerTab`, blocks QR with *"Your encryption identity reset didn't
  finish..."* + a working **Finish identity reset** route on half-reset, and shows *"This
  session isn't verified yet..."* + **Verify device** when unverified.
- **Why:** the false message blames the server and hides the actual remedy; users stall
  or file server bugs for a client-side state.
- **Evidence:** siwx-oidc repo
  `docs/audits/2026-07-25-verify-with-other-device-gap-evaluation.md` §4.2.3 + §6.2(6).
- **Upstream status:** not filed, and **searched 2026-09-01: no upstream match exists**,
  so filing fresh carries no duplicate risk. Searched the literal
  "Not supported by your account provider" string, `SessionManagerTab`,
  `isCrossSigningReady`, and MSC4108 QR disabled-reason. Nearest adjacent item is
  [#28371](https://github.com/element-hq/element-web/issues/28371), **closed as
  not-planned**, which is about the *login* flow rather than the Link-new-device
  section, so it is not our bug. Filing is gated: see "Upstream filing policy" above.
- **Retirement:** upstream replaces the blanket "not supported" string with a
  crypto-state-aware reason.
- **Ported to v1.12.32 (2026-10-18).** Retirement condition not met:
  `LoginWithQRSection.tsx` still shows the blanket `sign_in_with_qr_unsupported` string for
  every reason, and both source hunks apply unchanged. Only the `en_EN.json` hunk's trailing
  context moved (upstream's EN string collections, #35115 and #35289, reworded the
  neighbouring `sign_out_all_other_sessions` from "sessions" to "devices"); the
  added/removed lines are identical. Wording drift: upstream now says "device" throughout
  the session manager, and the button key this patch reuses, `settings|sessions|verify_session`,
  now reads **"Verify device"**. Our own string still says "session" (the PH legs match
  it). PH-1, and the siwx-oidc legs that click "Verify session" on another session's tile
  (`ew-journey-add-device.spec.mjs` D1, `ew-verify-sas.spec.mjs`), look for that label and
  fail on a v1.12.32 build until they also accept "Verify device".
- **Coverage:** siwx-oidc `e2e/element/ew-patch-honesty.spec.mjs` PH-0 and PH-1 (unverified
  session sees honest QR reason + Verify action) and `ew-half-reset-qr-guard.spec.mjs`
  EW-HR-QR-1 (half-reset master-key divergence disables QR, blocks stale clicks, and offers
  Finish identity reset). Carries vitest unit tests in `LoginWithQRSection.test.tsx`.

### 4. `offer-verify-current-session.patch` — UPSTREAM DEAD END (carry until fixed)

- **What:** `DeviceVerificationStatusCard` treated the **current** session's
  `isVerified === null` as "doesn't support encryption and thus can't be verified" —
  false for any Element session — leaving destructive identity reset as the only
  visible exit. Patch: for the current device, offer **Verify session** whenever it is
  not verified; for *other* sessions keep the correct gate (an unverified session must
  not vouch for another) but say so honestly ("Verify your current session first…").
  Includes the matching upstream unit-test edit.
- **Why:** removing the only non-destructive exit funnels users into cross-signing
  identity resets — the amplifier pattern of the 2026-06-12 incident.
- **Evidence:** siwx-oidc repo `docs/audits/2026-07-25-R4-recheck-verdict.md`; the
  2026-06-12 login incident is summarised in siwx-oidc's `docs/matrix-integration.md`
  ("Session teardown").
- **Upstream status:** not filed, and **searched 2026-09-01: no upstream match exists**.
  Patch is already PR-shaped (carries the upstream unit-test edit), so it is the
  cheapest of the three to file. Nearest adjacent item is
  [#30755](https://github.com/element-hq/element-web/issues/30755) "Don't offer to
  verify other devices if we don't have all the secrets", **open**, which is the
  *inverse* concern (other devices, not the current one) and does not cover ours.
  Filing is gated: see "Upstream filing policy" above.
- **Follow-up before the next bump:** [#29258](https://github.com/element-hq/element-web/issues/29258)
  closed via **merged PR #30596** (2025-09-12), a redesign of the verify-device modal
  that landed in the same UI area this patch touches. It reportedly does not alter the
  `isVerified === null` branch, but that could NOT be confirmed from source (GitHub code
  search requires login). **Manually diff `DeviceVerificationStatusCard.tsx` against this
  patch at the next Element bump.** This is the one patch whose clean application is
  strong evidence of continued necessity, because it edits an upstream unit test, so a
  silent shift here matters more than elsewhere.
- **Forward-ported to v1.12.29 (2026-09-25).** `DeviceVerificationStatusCard.tsx` is
  byte-identical at v1.12.26 and v1.12.29 (the follow-up diff above is therefore done:
  no upstream change to the `isVerified === null` branch). The only port is the test:
  upstream moved `test/unit-tests/.../DeviceVerificationStatusCard-test.tsx` to vitest at
  `src/components/views/settings/devices/DeviceVerificationStatusCard.test.tsx` (#34848),
  and the hunk now targets that file. Added/removed lines are identical to the v1.12.26
  patch.
- **Empty actions div, FIXED 2026-10-08.** Until then the patch rendered
  `{blockedByCurrentSession && ...}` beside the button, so `DeviceSecurityCard` received
  the children array `[false, false]`, which is truthy, and rendered an **empty**
  `mx_DeviceSecurityCard_actions` div on every card with no action, where stock renders
  none. Four upstream snapshots failed on it (2 in `DeviceVerificationStatusCard.test.tsx`,
  2 in `SessionManagerTab.test.tsx`); this entry used to call them "known red upstream",
  but all four were caused by this patch, and prod has served the empty div since the
  patch landed. The patch now passes ONE child (`actions`, `null` when there is nothing to
  offer; the button and the reason are exclusive; with the `type JSX` import React 19's
  types require, which `tsc` caught and vitest, which does not type-check, did not), so the
  DOM matches stock and the upstream snapshots pass unchanged: 62/62 across both files on v1.12.29 with all eleven
  patches applied (before: 2 failed in each file). Found by the `patch-tests` CI job, the
  first time the tests this patch carries ran anywhere. Patches 1 and 5 carry red tests
  of a different kind, in files no patch carries (so `patch-tests` does not run them):
  `MatrixChat.test.tsx` "unskippable verification" x2 (forced 4S recovery replaces the
  Complete Security screen) and `LoginWithQR.test.tsx` "reciprocate" x2 (check-code
  auto-approve changes the props). Patch 1's `MatrixChat.test.tsx` reds are fixed (2026-11-08):
  the patch now carries that file's mock additions (entry 1), so `patch-tests` runs it and
  it is 90/90 on v1.12.33; the `LoginWithQR.test.tsx` pair (patch 5) is still red and unrun.
- **Ported to v1.12.32 (2026-10-18).** `DeviceVerificationStatusCard.tsx` is byte-identical
  at v1.12.29 and v1.12.32, so the component hunk applies unchanged and the
  `isVerified === null` branch is still upstream's (retirement not met). Two context ports:
  the `en_EN.json` hunk (its neighbours were reworded "session" -> "device"), and the test
  hunk, whose upstream assertions now read "Verify your current device ..." and "This device
  doesn't support encryption ..." (#35115, #35289); the patched test asserts the new stock
  copy for the current device, so the only added/removed lines that differ from the
  v1.12.29 patch are those two strings. Upstream's #35204 ("Show but disable unusable
  verification buttons") and #35211 change `SetupEncryptionBody.tsx`, not this card.
- **Retirement:** upstream accepts the PR or fixes the null-handling equivalently.
- **Coverage:** siwx-oidc `e2e/element/ew-patch-honesty.spec.mjs` PH-0 (served strings) and
  PH-2 (the current session with a null verification status gets a verify exit instead of the
  encryption claim). In the patch, `DeviceVerificationStatusCard.test.tsx` (vitest) carries
  the matching test edit; it and `SessionManagerTab.test.tsx` pass with their upstream
  snapshots unchanged since the 2026-10-08 fix above, and the `patch-tests` CI job runs it.

### 5. `auto-approve-check-code.patch` — UX POLICY (review at each bump)

- **What:** MSC4108 QR-link check-code step auto-approves once both digits are typed and
  blurs the input (no stranded caret). The deliberate read+type is the security
  property; the extra Continue click is not.
- **Why:** removes a pointless interaction from the QR device-link ceremony.
- **Evidence:** dev-staging QR walk friction, 2026-08-01.
- **Upstream status:** UX opinion; could be proposed upstream as behavior or option.
  **Searched 2026-09-01: no upstream issue or PR exists** for MSC4108 check-code
  auto-approval, in element-web, element-desktop, the archived matrix-react-sdk, or
  matrix-authentication-service. Filing fresh is safe. See also the keep ruling above.
- **Ported to v1.12.32 (2026-10-18).** Retirement not met: `LoginWithQRFlow.tsx` is
  unchanged from v1.12.29 and the check-code step still needs the Continue click.
  `LoginWithQR.tsx` was refactored for the v2025 version of MSC4108 (#35249: the state field
  `rendezvous` became `flow`), which moved the context of our one-line `verificationUri`
  prop hunk; the `en_EN.json` hunk's neighbours were reworded ("sign in" -> "sign-in").
  Added/removed lines are identical. Re-review (the keep ruling's standing obligation): the
  auto-approve still goes through upstream's `onClick(Click.Approve, code)` and
  `approveLogin`, which compares the typed code with `flow.checkCode` under both MSC4108
  versions, so reading and typing the code remains the gate.
- **Ported to v1.12.38 (2026-12-18).** MSC4388 step 7 re-review passed: upstream deferred
  `deviceAuthorizationGrant()` until after check-code entry and added
  `Phase.OpenVerificationUri` in `LoginWithQR.tsx`. Our patch preserves both intact (never
  exposing `verificationUri` before check-code confirmation) and widens the `verificationUri`
  prop to `Phase.OpenVerificationUri || Phase.WaitingForDevice` so the fallback
  `open_approval_page` link still renders in `Phase.WaitingForDevice`. Retirement not met:
  `LoginWithQRFlow.tsx` still requires clicking Continue after typing both digits.
- **Retirement:** upstream streamlines the check-code step.
- **Coverage: none.** No leg in `e2e/element/` types a check code. The QR and device-link
  legs (`ew-qr-second-device.spec.mjs`, `ew-h3-second-device-walk.spec.mjs` H3-A and H3-B) stop
  before that step, because it needs a second MSC4108 client to scan the QR code and the lab has
  none (`ew-qr-second-device.spec.mjs` says so in its header). This is a rule-2 exception,
  registered as a gap (a human walk, or a second client, closes it). No unit test ships with the patch either:
  upstream's `LoginWithQR.test.tsx` has two cases (reciprocate) that this patch turns red, as
  entry 4's note records. The marker (`open_approval_page` in the served English strings)
  proves only that the patch's string hunk reached the build.

### 6. `browser-eventindex.patch` — FEATURE, UPSTREAM DECLINED (PR #34718 closed 2026-11-05; carry; module-API route parked)

- **Applied by:** `dockerfiles/Dockerfile.element` (the only one), SIXTH.
- **What:** a `BrowserEventIndexManager` implementing Element's
  `BaseEventIndexManager` so `WebPlatform.getEventIndexingManager()` is
  non-null and `supportsEventIndexing()` is true. The stock Search UX and
  Security → Message search pane light up. The query engine is an in-page
  inverted index (AND of tokens, prefix on every token ≥ 2 chars, accent
  fold, mid-word substring fallback for queries ≥ 3 chars); indexed text is
  message body + filename + caption, never media bytes. At rest it is
  AES-GCM records in a dedicated IndexedDB, **`element-eventindex`**, schema
  **v2**. The DEK is a non-extractable `CryptoKey` derived with HKDF-SHA256
  from the session pickle key and bound to user + device (destroyed on
  logout); every record is AAD-bound to its own primary key, so a record
  cannot be re-filed under another user or event id and still decrypt; and
  **checkpoint records are named by an HMAC** under a separate HKDF subkey,
  so no room id, token or crawl direction is on disk in the clear. The
  v1 → v2 migration **resets** the index rather than converting it — v1
  named checkpoints by a cleartext tuple and the HMAC key cannot be computed
  for records written before it existed. ~1,000 lines of documentation ride
  along, including a threat model in the manager's header that says exactly
  what is still cleartext (event ids, hence *which rooms are indexed*), what
  the checkpoint HMAC does and does not buy (equality and count still leak),
  and that none of it defends against XSS in this origin.
- **The gate is now an upstream-shaped labs flag, `feature_web_event_index`,
  default OFF.** This REPLACES the old `feature_inblock_encrypted_search`
  key and the `STAGING_HOSTS` hostname fallback; neither name exists in the
  patch any more. Its levels are `CONFIG, DEVICE` (config prioritised), so
  `features.feature_web_event_index: true` in `config.json` turns it on for
  a whole deployment and a user can turn it on for one device under Labs.
  The gate is enforced **inside the manager**, on every path that writes,
  because `EventIndexPeg` reads `supportsEventIndexing()` once and caches
  it: a manager handed back after the flag went off would otherwise keep
  indexing and keep a database alive. `WebPlatform` deliberately keeps
  returning an already-constructed manager whatever the setting now says,
  because `Lifecycle.clearStorage()` wipes localStorage *before* it asks the
  manager to delete the index; and on a session where the flag is off and no
  manager was ever constructed it deletes a database left behind by a
  previous one, at most once. A manager is only ever *constructed* while the
  flag is on, so an untouched Element Web never opens the database at all.
- **It no longer patches `RoomSearchAuxPanel.tsx`.** Earlier versions
  rendered their own "still indexing" banner there and shipped a
  `room|search|still_indexing` string. Upstream now renders an equivalent
  warning from `SearchWarning.tsx` via `useIsIndexIncomplete`, and that
  function **is present at v1.12.26**
  (`apps/web/src/components/views/elements/SearchWarning.tsx:67`; it renders
  `seshat|warning_kind_search_partial` for `WarningKind.Search` as a polite
  live region) — re-verified against a pristine tag tree on 2026-09-12, and
  `RoomSearchAuxPanel.tsx` at the tag is byte-identical to the PR branch's
  copy. So the deletion is correct against what we build, not only against
  `develop`; without that check the deployed build would have lost the
  warning entirely. **Consequence for the markers
  (`markers.tsv`):** they are the database name `element-eventindex` and the
  labs flag `feature_web_event_index`, both in `bundles/<hash>/init.js`; the
  old `inblock-ew-eventindex` and `still_indexing` strings find nothing, and
  the code is emitted into `init.js`, not `bundle.js`.
- **Why we maintain it:** every inblock room is E2EE; upstream Web has no
  EventIndex, so Search is N/A. Product client is hosted Element Web, not
  Desktop. A Seshat WASM port was evaluated and rejected (SQLCipher /
  Tantivy 0.12 / native threads / Neon).
- **Evidence:** audit `docs/audits/2026-08-14-encrypted-search-eventindex-audit.md`
  (threat model, invariants, and the UX1–UX8 run on staging). It predates the labs-flag
  and schema-v2 rework and describes the hostname gate and the
  `inblock-ew-eventindex` database; read it as the record of why the feature exists,
  not of how it is gated today.
- **Regenerated against the PR, 2026-09-12.** The PR had moved substantially
  (labs gate, schema v2, checkpoint HMAC, teardown hardening, rewritten
  tests, docs) while the vendored copy still carried the 2026-08 form, which
  is exactly the drift rule 3 forbids. Rebuilt from the PR's true current
  state — the feature commit plus its uncommitted working tree, diffed
  against the `develop` commit the branch last merged, which is the
  merge-base with upstream `develop` — then re-expressed against a v1.12.26
  tree with patches 1–5 already applied, so the `en_EN.json` context stays
  correct for sixth-in-order application. The added/removed lines are
  **byte-identical** to the PR's own net diff; only context and hunk offsets
  differ. Ten files at that point (up from five), `+4167/-1`, patch 4290 lines
  (was 1412; the 2026-09-12 export was `+4142/-1` / 4265 lines, before the
  2026-09-13 resync below). The one real base difference is `apps/web/src/settings/Settings.tsx`:
  `develop` has dropped `feature_custom_themes` and `LabGroup.Themes`, which
  v1.12.26 still has, three lines from our insertion point. Resolved by a
  3-way apply against the PR's own pre-image blob, not by hand-editing hunk
  headers; `en_EN.json` and `docs/labs.md` differ only by offset, and
  `WebPlatform.ts`, `WebPlatform.test.ts`, `playwright/global.d.ts` and
  `AUTHORS.rst` are identical at the tag and on `develop`.
- **Re-synced to the pushed PR head `db54789c08`, 2026-09-13.** The 2026-09-12
  export was taken from the PR checkout's *uncommitted working tree*; that work
  was then committed and pushed as `2aeafdd443` + `db54789c08` on
  `inblockio:feat/web-event-index`, and one file moved in between. Re-derived
  from the pushed head (`git diff d06fc35ab2^2 db54789c08`, i.e. against the
  `develop` commit the branch last merged) onto a pristine v1.12.26 tree with
  patches 1-5 applied, exported with `git diff HEAD`. **Nine of the ten files
  are byte-identical to the previous export**; the only change is
  `apps/web/playwright/e2e/crypto/web-event-index.spec.ts`, 146 -> 171 added
  lines. That file is a Playwright spec and is **not** part of the built
  webapp, so the shipped artifact is unchanged by this resync; it is done
  because rule 3 requires the vendored patch and the PR to stay in sync, not
  because the deployment behaviour moved. The spec's substantive change: the
  reload test now signs in through the UI (`logIntoElement`) instead of taking
  the `user` fixture, because that fixture writes `mx_has_pickle_key: "false"`
  and an index in a session with no pickle key is memory-only by design, so the
  old form asserted persistence against a deliberately-disabled path; plus
  `test.slow()` for the 30s `searchUntilFound` poll. Verified: all eight
  patches still apply in Dockerfile order to a pristine v1.12.26 tree, and
  `node --test scripts/browser-eventindex-invariants.mjs` is 12/12.
- **NOW CARRIES THE NON-BLOCKING LOAD, AHEAD OF UPSTREAM (a maintainer decision,
  2026-09-13).** The vendored patch is no longer a mirror of the PR head. It is
  regenerated from an integration branch on our fork that merges the PR head with
  the non-blocking-load work, because prod could not ship with encrypted search
  off and the blocking load was not acceptable on prod hardware. This is the
  sanctioned exception named in rule 3 above; read that rule before "fixing" the
  divergence.

  - **Provenance commit: `27e660e434`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20260913),
    branch **`integration/web-event-index-prod-20260913`** — a merge of
    `feat/web-event-index` @ `500f348525` (the PR head plus its docs commit) and
    `feat/web-event-index-nonblocking-load` @ `27e9537a8c`. The merge was clean
    (docs vs src, no overlapping hunks). **That branch is NOT merged into
    `feat/web-event-index`**: the PR's own line stays what upstream reviews, and
    where the non-blocking work should land upstream is a separate open question.
  - **What the non-blocking load changes.** `initEventIndex` no longer awaits a
    full read of the persisted index before returning, so opening Element with a
    large index no longer blocks app start — which was the binding constraint
    recorded in the maintainers' EventIndex bounded-memory ruling (not published:
    ~0.18 ms/event of startup decryption, not memory, is what hurts). Hydration now runs in the background behind a
    `hydrating` flag, surfaced to callers as a new `IIndexStats.loading`;
    `SearchWarning` polls it so the "results may be incomplete" notice appears
    and, unlike the checkpoint signal, **clears itself** when hydration finishes;
    reads are paged with a slice deadline and epoch-guarded teardown so a logout
    mid-hydration cannot resurrect decrypted events into cleared maps. Six files
    of the fifteen are new to the patch relative to the 2026-09-12 export:
    `SearchWarning.tsx`, `SearchWarning-test.tsx`, `BaseEventIndexManager.ts`,
    `docs/web-event-index.md`, `docs/.vitepress/config.ts`, and the enlarged
    `en_EN.json` hunk. All three newly-touched upstream source/test files are
    **byte-identical at `v1.12.26` and at the develop commit the PR branch last
    merged**, so they apply at the tag with offset differences only.
  - **Evidence it is safe to carry.** Adversarial review verdict **SHIP** at
    `27e9537a8c`, all thirteen findings fixed and each fix re-verified as
    load-bearing by isolated mutation (maintainer review notes `review-pr-a.md` and
    `measurements-pr-a.md`, not published). Re-run on the
    integration branch itself before the patch was regenerated: **vitest
    121/121** (`BrowserEventIndexManager.test.ts` + `WebPlatform.test.ts`),
    **jest 37/37** across `SearchWarning-test.tsx`, `EventIndexPanel-test.tsx`
    and `RoomSearchAuxPanel-test.tsx`, Playwright 3/3. Two residuals were
    accepted as non-blocking: F9's fix has no test (mutant M16 survives), and
    `useIsIndexIncomplete`'s last `await` sits outside its try/catch (latent
    only — our `isRoomIndexed` is a pure Map read and cannot reject, but
    Seshat's is a native call).
  - **Patch size: fifteen files, `+6116/-32`, 6411 lines.** The added/removed
    lines are byte-identical to `git diff 3028880631 27e660e434`, verified
    per-file; only context and hunk offsets differ.
  - **Bundle markers for this form** (the built code lands in
    `bundles/<hash>/init.js`, never `bundle.js`). Present only in the
    non-blocking build, and all four verified absent from the 2026-09-12
    blocking build's served bundle: **`waitForHydration`** (1),
    **`hydrationFailure`** (4), **`hydration failed`** (1), and the reworded log
    string **`a stored checkpoint could not be decrypted`** (1). Also present,
    from the feature itself: `feature_web_event_index` (3),
    `element-eventindex-v1`, `element-eventindex-cpmac`,
    `supportsEventIndexing` (4). Absent, as retired:
    `feature_inblock_encrypted_search`, `inblock-ew-eventindex`.

    > **Do NOT use `stored ciphertext could not be decrypted` as a negative
    > marker.** An earlier revision of this entry named it as "absent in the
    > non-blocking build" because the diff shows that line being deleted. It is
    > **moved, not deleted** — `initEventIndex` now logs the reworded *"a stored
    > checkpoint…"* variant while the original wording reappears verbatim inside
    > `hydrate()`'s failure path, so the string is present in **both** builds
    > and discriminates nothing. Caught by the live grep during the 2026-09-13
    > promotion, before it was trusted. `BrowserEventIndexManager` is also
    > useless as a marker: the class name is minified away, and greps for it
    > return 0 on a perfectly good bundle.
  - **Condition for closing the gap:** the non-blocking work lands on
    `feat/web-event-index` (and so into #34718), or #34718 merges without it and
    the work is re-filed as its own PR. Until one of those happens, every
    regeneration of this patch must come from the integration branch, and the
    tag-bump procedure in rule 4 must rebase that branch first, not the PR head.
- **SECOND CARRY, 2026-09-13: the patch now carries increments A, B and C, all
  ahead of upstream.** Same sanctioned-exception rule as the first carry (rule 3
  above); this entry is the record it requires.

  - **Provenance commit: `eee0f8a755`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20260913b),
    branch **`integration/web-event-index-prod-20260913b`** — `feat/web-event-index`
    @ `500f348525` merged with `feat/web-event-index-bounds` @ `af6fec256c`, which
    is the top of the A -> B -> C stack and already contains A and B. Supersedes
    the first carry's provenance `27e660e434`. Still **not** merged into
    `feat/web-event-index`; the PR's own line stays what upstream reviews.
  - **A** (carried since the first pass): non-blocking `initEventIndex`, so a
    large index cannot block app start.
  - **B:** batched writes, `getStats()` made O(1), a sorted vocabulary searched by
    binary search instead of scanned, and a per-record folded-text memo.
  - **C:** a crawl window and room cap behind a small `shouldCrawl` hook added to
    the **shared** `apps/web/src/indexing/EventIndex.ts`; a hot-window byte budget
    whose eviction **never deletes disk rows**; a disk budget; an encrypted
    recency manifest in `meta` with a self-healing migration pass for databases
    written before it existed; `navigator.storage.persist()`; and the "Search
    covers messages newer than {date}" line.
  - **Two things operators need to know**, because users will see both:
    1. **Existing browser databases run a one-time background migration pass on
       first load** — about **10 s at 200k events**, and deliberately **off the
       start path**, so the app opens normally while it runs. It is self-healing:
       a database that predates the recency manifest gets one built rather than
       being wiped.
    2. **Events outside the hot window are not searchable** until the cold-scan
       increment lands. This is a real, deliberate reduction in what search
       reaches, not a bug: the bound is what keeps memory and disk finite. The UI
       is honest about it — the search warning states the coverage date
       (`seshat|warning_kind_search_windowed`, "Search covers messages newer than
       %(date)s"), and `docs/labs.md` states the window (90 days) and the room cap
       (100 desktop / 20 on memory-constrained devices).
  - **Evidence:** reviews **SHIP** after several rounds — maintainer review notes
    `review-pr-b.md` and `review-pr-c.md` (C took five passes; final SHIP at
    `af6fec256c`), proofs in `measurements-pr-b.md` and `measurements-pr-c.md` (not
    published). Gates re-run on the
    integration branch itself: **vitest 183/183** (`BrowserEventIndexManager`,
    `WebPlatform`, `eventIndexBounds`, `EventIndex`), **jest 44/44**
    (`SearchWarning`, `EventIndexPanel`, `RoomSearchAuxPanel`), `tsc --noEmit`
    **0 errors in project sources** (3 pre-existing inside
    `node_modules/matrix-js-sdk`), `oxlint` clean, `oxfmt --check` clean,
    `lint:knip` clean, and `pnpm run i18n` regenerating to **zero git diff**.
  - **Patch size: nineteen files, `+10476/-37`, 10892 lines** (was fifteen,
    `+6116/-32`). Added/removed lines byte-identical per file to
    `git diff 3028880631 eee0f8a755`.
  - **One merge conflict, in `docs/labs.md`**, resolved by keeping **both** sides:
    the docs commit's recency-window and CJK paragraph, then C's concrete numbers,
    then the link to `web-event-index.md`. General-to-specific, re-read as a whole
    so the section does not say the same thing twice.
  - **New base-drift risk, checked and clear.** C is the first increment to touch
    the shared `apps/web/src/indexing/EventIndex.ts`, and that file is **not**
    byte-identical at `v1.12.26` and at the develop commit the PR branch last
    merged: develop added two `await`s in front of `addRoomCheckpoint`
    (`:262`, `:296`) after the tag. The 3-way apply resolved against the PR's own
    pre-image, and the result was checked line by line: the applied tree still has
    v1.12.26's **unawaited** calls and the only delta is our `shouldCrawl` work
    (+47/-3). Upstream's fix did **not** leak in. Re-check this at every tag bump:
    a patch that silently imports unrelated develop changes is the failure mode
    here, and it is invisible unless you look.
  - **Bundle markers for this form**, on top of the A markers below:
    **`shouldCrawl`**, **`runManifestMigration`**, **`manifestCeilingBytes`**, and
    the i18n key **`warning_kind_search_windowed`**. All four are absent from the
    first-carry build (`@sha256:785ab46c…`), so they are what tells the two apart.
- **THIRD CARRY, 2026-09-14: the patch now carries increments A, B, C, D-core and
  E, all ahead of upstream.** Same sanctioned-exception rule as the first two
  carries (rule 3 above); this entry is the record it requires.

  - **Provenance commit: `7280a73f90`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20260914),
    branch **`integration/web-event-index-prod-20260914`** — `feat/web-event-index`
    @ `5ae9fdf3dd` (the PR head: review fixes plus the refreshed design doc) merged
    with `feat/web-event-index-cold-tier-core` @ `c61dba1135`, which is the top of
    the A -> B -> C -> D-core -> E stack. Supersedes the second carry's provenance
    `eee0f8a755`. Still **not** merged into `feat/web-event-index`; the PR's own
    line stays what upstream reviews.
  - **D-core:** IndexedDB schema **v3** — events are stored as binary AES-GCM
    **chunks** rather than one record per event, so event ids are no longer in the
    clear on disk, hydration reads each chunk once, and the budget heap orders by
    chunk `maxTs`. The online v2 -> v3 conversion was deliberately **dropped**
    (it stays on `feat/web-event-index-chunks` for reference).
  - **E:** a **cold tier** — content that is on disk but outside the resident
    (hot) window is found by a streamed **newest-first scan**, walked one chunk at
    a time inside a scan **session** held behind an opaque `next_batch` token
    (bounded at four live sessions; an unknown token yields an empty page), with a
    **1 s budget per page** (`COLD_SCAN_BUDGET_MS`) so a miss can never hang the
    UI; the scan is cancelled when a new query arrives. The coverage date in the
    search warning is sourced from the **oldest indexed** event rather than the
    oldest resident one. Item 0 of E is the tier fix: `navigator.deviceMemory` is
    Chromium-only, so **Firefox and Safari desktop users used to fall to the small
    tier**; absent `deviceMemory` on a non-mobile UA (decided with
    `navigator.maxTouchPoints`, which also keeps iPadOS on the constrained tier)
    now means **desktop**.
  - **What operators and users will see, and it is the thing to announce:**
    1. **Every existing browser database is RESET once on first load.** Schema v2
       is not converted to v3 — it is dropped and re-crawled, bounded by C's crawl
       window and room cap, exactly as the first enablement was (the maintainers' original
       ruling; the window is what makes it affordable). Nothing is lost, the
       homeserver is the source of truth. **Visibly:** search coverage restarts
       from the crawl window, and the coverage date in the search warning
       ("Search covers messages newer than …") **moves forward** at the reset and
       then **back** again as the crawler refills the window.
    2. **Older messages beyond the hot window are searchable again.** Since the
       second carry, content outside the resident window was on disk but not
       reachable; E reaches it with the streamed newest-first scan described
       above. A query that has to go to disk costs seconds, not milliseconds
       (measured ~3.1 s over 200k events in 4 pages, ~7.7 s over 500k in 8), which
       is why the per-page budget exists and why the warning says the result set
       may be partial.
    3. **Firefox and Safari on the desktop get the desktop tier** rather than the
       49k-event small tier they were getting from the missing `deviceMemory`.
  - **Evidence:** reviews **SHIP** — maintainer review notes `review-pr-d.md` (four
    sections, D-core SHIP at `2c04b3b562`) and `review-pr-e.md` (four sections,
    E-core SHIP at `c61dba1135`, both HIGH findings of the previous round verified
    fixed in both directions), proofs in `measurements-pr-d.md` and
    `measurements-pr-e.md` (not published). Gates re-run **on the integration branch itself**:
    **vitest 294/294** (`BrowserEventIndexManager`, `WebPlatform`,
    `eventIndexBounds`, `ElectronPlatform`, `PWAPlatform`, `EventIndex`), **jest
    48/48** across `SearchWarning`, `EventIndexPanel` and `RoomSearchAuxPanel`
    (5 snapshots), `tsc --noEmit` **0 errors in project sources** (the 3
    pre-existing ones are inside `node_modules/matrix-js-sdk`), `oxlint` clean,
    `oxfmt --check` clean, `lint:knip` clean, `pnpm run i18n` regenerating to
    **zero git diff**.
  - **Patch size: nineteen files, `+14883/-39`, 15304 lines** (was nineteen,
    `+10476/-37`). Added/removed lines byte-identical per file to
    `git diff 3028880631 7280a73f90`, verified for all nineteen.
  - **One merge conflict, in `docs/labs.md`** again, and for the same reason: the
    docs refresh reworded the labs entry while C and E each added a sentence to
    it. Resolved by keeping the refreshed wording, then C's window/room-cap
    sentence extended with E's cold-scan sentence, then D-core's reset sentence,
    then the link to `web-event-index.md`; the whole section was re-read
    afterwards, and the refreshed "recency window" sentence was adjusted to say
    the crawler stops at the window, because with E on board "old messages are out
    of reach" is no longer true of everything on disk. `docs/web-event-index.md`
    exists only on the PR side and came through untouched.
  - **Base-drift re-check (the `indexing/EventIndex.ts` hazard from the second
    carry) is clean again:** the applied tree still has v1.12.26's **unawaited**
    `addRoomCheckpoint` calls at `:294` and `:328`, and the only delta is our
    `shouldCrawl` work (`+47/-3`). All nineteen files applied cleanly with
    `git apply --3way`; all eight patches apply in Dockerfile order to a pristine
    `v1.12.26` tree; `node --test scripts/browser-eventindex-invariants.mjs` is
    **12/12**.
  - **Bundle markers for this form, counted on the served
    `bundles/<hash>/init.js` with the second-carry build (`@sha256:162f82bf…`,
    `bundles/616d93df8ad1b8214909/init.js`) as the control** — not predicted from
    the source, because what survives minification is not obvious and this file
    has been wrong about a marker before:

    | marker | this build | second-carry control | what it proves |
    |---|---|---|---|
    | `chunkId` | 27 | **0** | D-core chunk store |
    | `"chunks"` | 17 | **0** | D-core object store name |
    | `ColdScanSession` | 3 | **0** | E scan session |
    | `searchPartial` | 8 | **0** | E partial-result signal |
    | `coldTouched` | 3 | **0** | E cold tier touched |
    | `isSearchPartial` | 1 | **0** | E signal reaching the UI |
    | `maxTouchPoints` | 2 | **0** | E item 0, the Firefox/Safari tier fix |
    | `shouldCrawl` | 2 | 2 | C, still carried |
    | `manifestCeilingBytes` | 2 | 2 | C, still carried |
    | `waitForHydration` / `hydrationFailure` | 1 / 4 | 1 / 4 | A, still carried |
    | `feature_web_event_index` / `element-eventindex` | 3 / 3 | 3 / 3 | the gate and the database |
    | `runManifestMigration` | **0** | 2 | see below |
    | `COLD_SCAN_BUDGET_MS`, `migrateToV3` | 0 | 0 | useless as markers |
    | `feature_inblock_encrypted_search`, `inblock-ew-eventindex`, `still_indexing` | 0 | 0 | retired |

    Two things in that table are worth remembering rather than re-deriving.
    **`runManifestMigration` going from 2 to 0 is correct, not a regression:** the
    v3 reset replaced the manifest-migration pass it named, so its absence is a
    *positive* discriminator for D-core. And **`COLD_SCAN_BUDGET_MS` and
    `migrateToV3` read 0 in a perfectly good build** — a module-level const and a
    module-level function both get mangled, exactly like `BrowserEventIndexManager`
    before them. Do not grep for them and conclude the increment is missing.
    The interface name `ColdScanSession` nevertheless reads 3, because it survives
    inside *method and field* names the minifier leaves alone —
    `coldScanSessions` (the session `Map`) and `pageColdScanSession` — not as the
    type itself, which TypeScript erased. Property names, method names, store
    names and string literals are the reliable class of marker here.
- **TAG BUMP to v1.12.29, 2026-09-25 (same A+B+C+D-core+E content, no new
  increment).** Provenance is unchanged (`7280a73f90`); the added/removed lines are
  byte-identical to the third-carry patch except for the three mechanical ports below,
  so every gate and bundle marker of the third carry still describes this code.
  1. `apps/web/src/settings/Settings.tsx`: the interface hunk's trailing context line
     was `"feature_custom_themes": IFeature;`, which upstream deleted (#34703, custom
     themes promoted to devtools). Context re-pointed to the next line
     (`"feature_exclude_insecure_devices"`); the inserted `feature_web_event_index`
     entry, its labs group, levels and default are unchanged.
  2. `SearchWarning-test.tsx` was deleted in the Jest->Vitest move (#34839). The hunks
     now target `apps/web/src/components/views/elements/SearchWarning.test.tsx`, with
     `jest.useFakeTimers` / `jest.advanceTimersByTimeAsync` -> `vi.*` and `vi` added to
     the vitest import. **All SearchWarning coverage is now VITEST**, so the old
     "SearchWarning is jest, run both runners" gotcha no longer applies at this tag.
  3. Patch regenerated from the applied tree (`git diff -O <original file order>`) so
     offsets and index lines match v1.12.29.
  - **Base-drift re-check (the `indexing/EventIndex.ts` hazard):** v1.12.29 now itself
    contains develop's two `await this.addRoomCheckpoint(...)` (#34586,
    no-floating-promises). The patch applied **without** `--3way`, and the only delta
    in the file is still our `shouldCrawl` work (`+47/-3`), so nothing else leaked in.
    The upstream `await`s do not touch the lines the crawl bound changes.
  - **Gates on v1.12.29 with all eight patches applied:** vitest **294/294**
    (`BrowserEventIndexManager`, `WebPlatform`, `eventIndexBounds`, `ElectronPlatform`,
    `PWAPlatform`, `EventIndex`) and **48/48** (`SearchWarning`, `EventIndexPanel`,
    `RoomSearchAuxPanel`, all vitest now), the same totals as the third carry; `tsc
    --noEmit` 0 errors in project sources (7, all inside `node_modules/matrix-js-sdk`);
    `oxlint` clean on every touched file; `pnpm run i18n` regenerates to zero diff;
    `node --test scripts/browser-eventindex-invariants.mjs` 12/12. One timing test
    (`per-flush cost ... < 10 ms`) read 12.4 ms under a 28-file parallel run and passed
    3/3 in isolation.
- **FOURTH CARRY, 2026-10-05: E-core's review cleanup on top of the same A+B+C+D-core+E
  content.** Same sanctioned-exception rule as the earlier carries (rule 3 above); this
  entry is the record it requires. No new increment, no schema change, no i18n string.

  - **Provenance commit: `cae2496d7c`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20261005),
    branch **`integration/web-event-index-prod-20261005`** — the third carry's
    provenance `7280a73f90` plus a clean cherry-pick of `1fde9ffe2b` ("Fix E4-F1 M21
    fixture no-op, stale SearchWarning docstring, count over-report", the one commit on
    `feat/web-event-index-cold-tier-core` after `c61dba1135`). `git diff 7280a73f90
    cae2496d7c` is byte-identical to `git show 1fde9ffe2b`. Supersedes `7280a73f90`.
    Still **not** merged into `feat/web-event-index`.
  - **What the cleanup changes** (3 files, `+38/-12`):
    1. **Behaviour, one line of it:** a cold-scan page's `count`, before the cold tier is
       touched, was `hotHits.length`, the size of a snapshot that is never pruned on
       redaction, so it over-reported once a snapshotted hit was redacted or removed. The
       hot delivery loop's existing liveness predicate is factored into
       `isSnapshotHitLive()` and reused for that tally, so `count` now counts only hits a
       page could still serve. Delivery itself is unchanged (same predicate, now named).
    2. **Test (E4-F1):** the "M21/I8 ... never exceeds the requested limit" case used
       `chunkTargetBytes = 150`, so the chunk-boundary check always fired first and
       mutant M21 was a no-op. One wide chunk, 10 matches, `limit` 6, asserted `=== 6`.
    3. **Docs only (E3-F3):** `SearchWarning.tsx`'s `searchPartial` docstring and the
       warning-branch comment no longer mention a "page cap" the manager no longer has.
  - **How it was regenerated (the 2026-09-25 method):** pristine `v1.12.29` + entries 1-5
    committed as the base, the old entry 6 applied (regenerating from that state with
    `git diff --abbrev=7 -O <the patch's own file order>` reproduces the old patch
    **byte for byte**, which proves the method), then `git diff 7280a73f90 cae2496d7c`
    applied on top **without** `--3way` (clean, all 3 files), then re-exported the same
    way against the 1-5 base.
  - **Verification:**
    - **Patch size: nineteen files, `+14910/-40`, 15339 lines** (was `+14884/-40`, 15313
      lines; the third carry's `+14883/-39` figure was taken at v1.12.26, before the
      tag-bump ports). Per file, the added/removed lines equal `git diff 3028880631
      cae2496d7c` for **18 of 19** files; the 19th is the recorded tag-bump port
      (`SearchWarning-test.tsx` -> `SearchWarning.test.tsx`, jest -> vitest), whose
      section is **byte-identical** to the previous patch.
    - **Old -> new patch delta is exactly the cleanup:** only the sections of the 3
      cleanup files change; 0 context lines differ; the +/- interdiff is 12 lines gone
      and 38 lines new, and those sets are exactly the cleanup's `-` and `+` lines. The
      applied-tree delta is byte-identical to `git show 1fde9ffe2b`.
    - **Apply check (rule 4 loop, fresh `--depth 1` clone of `v1.12.29`,
      `2d90d6b7b6`):** eleven `OK` lines, one per entry, in Dockerfile order.
    - **Gates on v1.12.29 with all eleven patches applied:** vitest **294/294**
      (`BrowserEventIndexManager` 194, `ElectronPlatform` 47, `WebPlatform` 29,
      `eventIndexBounds` 15, `EventIndex` 5, `PWAPlatform` 4; same total as the tag
      bump, the cleanup changes a test rather than adding one, and the M21/I8 case
      passes), and **48/48** (`SearchWarning` 34, `EventIndexPanel` 10,
      `RoomSearchAuxPanel` 4, all vitest; 6/6 snapshots); `tsc --noEmit` **0 errors in
      project sources** (7, all inside `node_modules/matrix-js-sdk`: 3 in
      `MSC4108SignInWithQR.ts`, 4 in `embedded.ts`, as at the tag bump); `oxlint` and
      `oxfmt --check` clean on the 3 touched files; `node --test
      scripts/browser-eventindex-invariants.mjs` **12/12**.
    - **Playwright `web-event-index.spec.ts` was NOT verified for this carry.** Against
      a local `CI_PACKAGE=1` build of v1.12.29 + all eleven patches it failed 3/3 because
      the feature never came on (the search panel offered "Use the Desktop app to search
      encrypted messages", i.e. `supportsEventIndexing()` was false), which points at the
      local harness (labs flag not reaching that build), not at this cleanup, which
      touches neither the gate nor the platform wiring. Not chased within the time box;
      the last green Playwright run (3/3) is the third carry's, on the integration
      branch itself.
  - **Positive bundle marker:** **`isSnapshotHitLive`**, a method name (the minifier
    keeps method names): **3** in `bundles/<hash>/init.js` of a production
    (minified, `pnpm --filter element-web build`) build of v1.12.29 + all eleven
    patches, one definition plus its two call sites, and **0** possible in the current
    (`7280a73f90`) build because the identifier does not exist anywhere in that
    source. The cleanup adds **no string literal**, so there is no i18n or log-string
    marker. In the same build the third-carry markers read exactly as in its table
    (`chunkId` 27, `"chunks"` 17, `ColdScanSession` 3, `searchPartial` 8,
    `coldTouched` 3, `isSearchPartial` 1, `maxTouchPoints` 2, `shouldCrawl` 2,
    `manifestCeilingBytes` 2, `waitForHydration` 1, `hydrationFailure` 4,
    `feature_web_event_index` 3, `element-eventindex` 3, `runManifestMigration` 0).
- **FIFTH CARRY, 2026-10-08: edit and redaction correctness of the cold tier, on top of the
  same A+B+C+D-core+E content.** Same sanctioned-exception rule as the earlier carries (rule
  3 above); this entry is the record it requires. **No schema change** (`EVENTINDEX_DB_VERSION`
  untouched), so existing indexes are kept on upgrade and on rollback; no i18n string.
  - **Provenance commit: `d37876a72b`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20261008),
    branch **`integration/web-event-index-prod-20261008`**: the fourth carry's provenance
    `cae2496d7c` plus the UX3 fix (`192e9c2312` and `f0ea812219` from
    `fix/web-event-index-edit-removal`, cherry-picked as `63e54e1d35`, `a52c82a6f8`) and the
    fixes of three adversarial reviews (2026-10-03, and 2026-10-08 twice). Supersedes `cae2496d7c`.
    Still **not** merged into `feat/web-event-index` (the PR branch has no cold tier).
  - **What it fixes** (all live on prod since the third carry, none caused by the fourth):
    1. **UX3:** the cold scan served a resident record's stale chunk copy, so an edited
       message was found by its old text while the edit waited to be flushed. The cold tier
       now serves the resident record.
    2. **Eviction dropped a pending edit (S3, permanent):** the resident budget evicted a
       record whose edit was still in `liveWriteBuffer`, a queued flush or a crawler batch
       being assembled, so the edit never reached disk and the old text stayed findable after
       every reload. Eviction now defers exactly the records with an uncommitted write (they
       are evicted in the pass after their commit; holds are released in `finally`).
    3. **A cold hit's context showed a redacted neighbour's body (S2):** context lines came
       from the decrypted chunk snapshot. They now come from the current index and drop ids
       whose disk delete is pending or that left the manifest.
    4. **A redacted edit stayed findable (N2):** a redaction naming an edit whose original is
       not resident was parked in memory only and dropped at hydration end. The cold scan now
       skips and removes such a record, and the parked ids persist in ONE encrypted,
       AAD-bound row of the existing `meta` store while non-empty (no new cleartext beyond
       what the header lists; capped at `PENDING_REDACTIONS_MAX` = 4096). A parked id is
       forgotten only after the chunk rewrite that removes the record has committed; a
       redaction parked under the record's own id is applied too; an unreadable row is left
       alone for the session rather than overwritten (that session's parked ids are then
       memory only). Hydration's drain forgets only parked ids no pending rewrite has
       claimed, so the ordering holds on the hydration path too.
    5. **A message deleted before hydration reached its chunk came back (pre-existing since
       `0912b6b299`):** hydration reloaded it from its own read, so it stayed searchable for
       the rest of the session. Hydration now skips ids whose disk delete is queued.
    6. A wall-clock test (a flush under 10 ms, load-sensitive since `f9b0fac601`) now counts
       the manifest pages a flush re-encrypts instead (at most two per flush).
  - **Known limitations, next increment (documented in the manager's header):** a deleted
    message that had been edited comes back with its edited text after a backward crawl
    (Element redacts only the original; the edit stays on the server and the crawler rebuilds
    the record from it; needs bounded tombstones); on large accounts the parked set lives at
    its cap, so a parked edit-redaction lasts about 4096 later unmatched redactions (remedy:
    a background sweep of the chunks when the set passes half the cap); a deferred oldest
    record makes the eviction pass evict newer records in its place.
  - **Rollback note:** rollback, then a logout and login on the older build, then forward
    again: the older build cannot read the parked-redactions row the newer one wrote, and that
    user's index is wiped once (privacy-safe; one re-crawl).
  - **How it was regenerated (the 2026-09-25 method):** pristine `v1.12.29` + entries 1-5
    committed as the base, the fourth-carry patch applied (re-exporting it with
    `git diff --abbrev=7 -O<the patch's own file order>` reproduces it **byte for byte**),
    then `git diff cae2496d7c d37876a72b` applied on top **without** `--3way` (clean), then
    re-exported the same way against the 1-5 base.
  - **Verification:**
    - **Patch size: nineteen files, 16954 lines** (was 15339). Old -> new patch: only the
      sections of `BrowserEventIndexManager.ts` and `BrowserEventIndexManager.test.ts`
      change; both files in the applied tree are byte-identical to `d37876a72b`.
    - **Apply check:** eleven `OK` lines, one per entry, in Dockerfile order on a pristine
      `v1.12.29` (`2d90d6b7b6`).
    - **Gates on v1.12.29 with all eleven patches applied:** the `patch-tests` job script
      (`scripts/element-patch-tests.sh`): 14 files, **1838** tests passed, 0 failed
      (`BrowserEventIndexManager` 230); `tsc --noEmit` 0 errors in project sources (the 7
      known ones in `node_modules/matrix-js-sdk`); `node --test
      scripts/browser-eventindex-invariants.mjs` 12/12. In the fork: vitest 279/279 three
      times, jest 44/44, oxlint and oxfmt clean.
    - **Mutation checks:** every fix and part-fix reverted in turn fails its new tests (S3,
      S2, N2 whole and by part; N1, N2 own-id, N3, N8, the hydration drain, the queued-delete
      skip, the post-encrypt session check, the count test); the reviews' own mutants are
      killed, including M11 (forget the parked id before the rewrite commits) and RR-N7d
      (a flush re-encrypting 3 of 4 pages), which survived until their tests were added.
    - **Upstream's own Playwright spec `web-event-index.spec.ts`: 3/3 on Chromium against
      the provenance branch at `07a8bb4613`** (before the review follow-ups, which the vitest
      cases above cover). The fourth carry's 3/3 failure was the local harness, not
      the code: `routeConfigJson` routes only `http://localhost:8080/config.json*`, so with
      port 8080 taken the `labsFlags` never reached the app; restoring that route reproduces
      the old "Use the Desktop app" failure exactly.
    - Reviews: `SHIP WITH FOLLOW-UPS` twice (2026-10-08, the carry and its follow-ups); the
      follow-ups in this list are in the provenance commit, the rest are the limitations above.
- **SIXTH CARRY, 2026-10-15: a deleted, edited message stays deleted, and the disk budget
  counts each chunk once, on top of the same A+B+C+D-core+E content.** Same
  sanctioned-exception rule as the earlier carries (rule 3 above); this entry is the record
  it requires. **No schema change** (`EVENTINDEX_DB_VERSION` untouched), so existing indexes
  are kept on upgrade and on rollback; **no i18n string** (`en_EN.json` is not touched; the
  delta from the fifth carry changes six files, none of them a string file).
  - **Provenance commit: `cf8dde88d2`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20261015),
    branch **`integration/web-event-index-prod-20261015`**: the fifth carry's provenance
    `d37876a72b` plus 12 commits (`git log d37876a72b..cf8dde88d2`). Supersedes
    `d37876a72b`. Still **not** merged into `feat/web-event-index` (the PR branch has no cold
    tier).
  - **What it fixes:**
    1. **Disk-byte double count (DC).** The disk-chunk heap gets an entry on every chunk
       rewrite, and the budget pass skipped an entry only when its chunk was gone or its
       `maxTs` had moved, so a chunk with several live entries was selected once per entry
       and its bytes were subtracted once per selection. The persisted total
       (`meta.diskBytes`, restored at every open) then fell below what the chunk rows add up
       to, the shortfall was persisted and compounded across reloads, and a budget pass
       could stop with the real disk size still above the budget. The pass now counts each
       chunk once. Profiles that already drifted are recounted ONCE, in the
       background: 32 chunk rows per slice, each slice an operation on the persist chain,
       chained behind hydration, never on the app-start path, summing the stored ciphertext
       lengths without decrypting anything, then setting the `diskBytesHealed` flag. A
       brand-new, reset or wiped profile is created with the flag set and never scans. A
       chunk deleted under a reader (a budget pass, or a redaction emptying it) is no longer
       re-created as bookkeeping by that reader (`deletedChunkIds`), and
       `setUserVersion` now goes through the persist chain, so it cannot discard the
       recount's figure and flag.
    2. **A deleted message that had been edited came back with its edited text (S1).**
       Element redacts only the original of an edited message; the server never redacts the
       edit. A backward crawl meets the redaction first (nothing indexed, so a no-op), then
       the still-unredacted edit, which the crawler rebuilt into a record under the
       original's id with the edited text. Now `deleteEvent` always records the id it was
       given in a bounded tombstone set, and an arrival whose own id or edit target is
       tombstoned is dropped before it can create or change a record (gated in
       `upsertEvent`, `addEventToIndex` and `addHistoricEvents`). The set is mirrored to one
       encrypted `meta` row (purpose-tagged key, ids inside the ciphertext, capped at
       `REDACTION_TOMBSTONES_MAX` = 4096, FIFO, evictions counted and logged once per
       session), written through the persist chain, and merged at load before any arrival is
       checked. A tombstone is released when a backward crawl meets the id already redacted,
       and only while no other checkpoint of its room is queued. Redactions in a room's
       live timeline are applied before the no-token checkpoint adds its events.
    3. **An epoch re-check after every await in the arrival paths:** an arrival held across
       a close and a re-init for another account no longer resumes into the new account's
       index.
  - **Known limitations (residuals of the reviewed state, documented in
    `docs/web-event-index.md`):**
    - A late federated edit that reaches the server after a backward crawl released the
      tombstone of its original is not recognised.
    - A long-lived profile in active encrypted rooms sits at the 4096 cap, because live
      redactions are never released; every new redaction then evicts the oldest tombstone,
      which can be a real one.
    - A crash before the tombstone row write commits loses that tombstone.
    - A profile that already rebuilt a deleted message from its edit on an older build keeps
      that record until its index is reset. There is no heal for that.
    - The disk-byte recount runs once for EVERY existing profile (there is no persisted
      evidence to skip drift-free ones), in the background.
    - A forward crawl can deliver an edit before the redaction of its original; the S1
      limitations in the provenance doc say when the edit stays searchable.
  - **Rollback note** (read from the code; baseline is the fifth carry `d37876a72b`, paths
    in `apps/web/src/vector/platform/BrowserEventIndexManager.ts`): the older build
    IGNORES both new meta items and does NOT wipe the index. It opens the same database at
    the same version (`:168`; the upgrade step only runs for older versions, `:910`),
    reads the `meta` row by key and uses only the fields it knows (`:2038-2044`), and
    nothing in it refers to the tombstone row's key. Two consequences. (1) The older build
    puts the `meta` row back as `{ ...meta, diskBytes, ... }` on its chunk writes (`:4053`,
    `:4566`, `:5682`), which keeps `diskBytesHealed`, but with the old accounting: the
    double count returns while it runs, and going forward again the flag is still set, so
    the newer build does not recount, and the shortfall accrued meanwhile stays until the
    index is reset (the disk budget is enforced loosely, nothing is lost). (2) Rollback,
    then a LOGOUT and login on the older build, then forward again: the older build's wipe
    (`:5746-5760`) deletes the `meta` row, the manifest pages, the oldest-indexed row and
    the parked-redactions row, but not the tombstone row (it does not know the key), so an
    encrypted orphan is left. The newer build, at its next start on that profile, cannot
    decrypt the orphan with the new index's key and takes its existing "could not be
    decrypted; wiping leftover" branch (`:5124-5129` of the sixth carry,
    `loadRedactionTombstones` at `:5678`): that user's index is wiped once (privacy-safe;
    one re-crawl), and the wipe removes the orphan (`:6384`). Without that logout, forward
    again reads the same tombstone row (same key) and carries on.
  - **How it was regenerated (the 2026-09-25 method):** pristine `v1.12.29` + entries 1-5
    committed as the base, the fifth-carry patch applied (re-exporting it with
    `git diff --abbrev=7 -O<the patch's own file order>` reproduces it **byte for byte**,
    `cmp` clean), then `git diff d37876a72b cf8dde88d2` applied on top **without**
    `--3way` (clean), then re-exported the same way against the 1-5 base.
  - **Verification:**
    - **Patch size: nineteen files, 19662 lines** (was 16954). Old -> new patch: only the
      sections of `BaseEventIndexManager.ts`, `EventIndex.ts`, `EventIndex.test.ts`,
      `BrowserEventIndexManager.ts`, `BrowserEventIndexManager.test.ts` and
      `docs/web-event-index.md` change (six of nineteen; the other thirteen sections are
      byte-identical); each of the six files in the applied tree is byte-identical to
      `cf8dde88d2`.
    - **Apply check:** eleven `OK` lines, one per entry, in Dockerfile order on a pristine
      `v1.12.29` (`2d90d6b7b6`), `git apply --verbose` without `--3way`.
    - **Repository checks:** `scripts/check-patch-registry.sh` OK (17 marker rows cover
      every entry; entry 6's two rows, `element-eventindex` and `feature_web_event_index`,
      are present in the new patch), `python3 scripts/check-patch-hunks.py` OK,
      `python3 scripts/check-copy-markdown-vectors.py` OK, `node --test
      scripts/browser-eventindex-invariants.mjs` 12/12.
    - **Gates on v1.12.29 with all eleven patches applied:** the `patch-tests` job script
      (`scripts/element-patch-tests.sh`, run with `--skip-browser`; the one Chromium suite
      is entry 11's and unrelated): 14 files, **1900** tests passed, 0 failed
      (`BrowserEventIndexManager` 281, `EventIndex` 16); `tsc --noEmit` in `apps/web`: 0
      errors in project sources (the 7 known ones in `node_modules/matrix-js-sdk`).
- **TAG BUMP to v1.12.32, 2026-10-18: the sixth carry's content, plus one port for
  upstream's tokenizer mode.** Same sanctioned-exception rule (rule 3); this entry is the
  record it requires. **No schema change** (`EVENTINDEX_DB_VERSION` untouched, existing
  indexes are kept on upgrade and rollback) and **no i18n string** (the `en_EN.json` hunk is
  the sixth carry's, byte for byte in its added lines).
  - **Provenance commit: `97ddf739ec`** on
    [`inblockio/element-web`](https://github.com/inblockio/element-web/tree/integration/web-event-index-prod-20261018),
    branch **`integration/web-event-index-prod-20261018`**: the `v1.12.32` tag
    (`ed0a1239e8`) plus two commits. Supersedes `cf8dde88d2`. `d6ecef89a5` carries the
    sixth carry's content onto the tag: `BrowserEventIndexManager.ts`, `eventIndexBounds.ts`
    and its test, `docs/web-event-index.md` and the Playwright spec are byte-identical to
    `cf8dde88d2`, and the three mechanical ports are the test-helper import (upstream moved
    `test/test-utils` to `src/test/test-utils` behind the `test-utils` alias, so
    `BrowserEventIndexManager.test.ts` and `EventIndex.test.ts` import it from there) and
    `docs/labs.md` (our section now follows upstream's new `feature_element_call_react`
    one). `97ddf739ec` is the port below. Still **not** merged into `feat/web-event-index`
    (#34718's branch, now `mergeable_state: dirty` against `develop`).
  - **The port: Desktop's tokenizer mode is not offered for this index.** v1.12.30 added a
    search tokenizer mode (#33048, language-based or N-gram) as a third, optional
    `initEventIndex` argument, a `tokenizerMode` device setting and a radio group in the
    Manage dialog, whose confirmation says the index will be deleted and rebuilt and then
    re-runs `EventIndexPeg.initEventIndex()`. It is a Seshat setting. This index has one
    fixed tokenizer and ignores the argument, so offering the choice promised a rebuild that
    changes nothing, and confirming it re-initialised a running index from the dialog.
    `BaseEventIndexManager` gains `supportsTokenizerModes()` (true, so Seshat and any other
    backend keep the choice), `BrowserEventIndexManager` returns false, and the Manage
    dialog shows the tokenizer section only where it applies. The rest of #33048 needs
    nothing from us: the index never reports `wasRecreated`, and `EventIndexPeg` now also
    sets `forceAddInitialCheckpoints` on an empty index, which only repeats what
    `EventIndex.init()` already decides from the same `isEventIndexEmpty()` answer (the
    honest disk read the sixth carry documents). The sixth carry's semantics (redaction
    tombstones, each chunk counted once by the disk budget) are untouched.
  - **Base-drift re-check (the `indexing/EventIndex.ts` hazard):** upstream changed the file
    between v1.12.29 and v1.12.32 only for #33048 (the `forceAddInitialCheckpoints` flag in
    `onSync`, which our `addInitialCheckpoints` and its `shouldCrawl` call serve unchanged)
    and an unused loop index. Our delta in the file has exactly the sixth carry's
    added/removed lines (+96/-3), applied without `--3way`.
  - **How it was regenerated (the 2026-09-25 method, at the new tag):** pristine `v1.12.32`
    with ported entries 1-5 committed as the base, then `git diff v1.12.32 97ddf739ec`
    applied on top **without** `--3way` (clean), then re-exported with
    `git diff --abbrev=7 -O<the old patch's file order>`; the two newly touched files
    (`ManageEventIndexDialog.tsx` and its test) come last.
  - **Verification:**
    - **Patch size: twenty-one files, 19853 lines** (was 19 and 19662). Old -> new
      added/removed lines are identical for `EventIndex.ts`, `Settings.tsx`,
      `WebPlatform.ts`, `SearchWarning.tsx`, `en_EN.json` and the rest; they differ only in
      the files of the two commits above (`BaseEventIndexManager.ts`,
      `BrowserEventIndexManager.ts` and its test, `EventIndex.test.ts`, `docs/labs.md`,
      `docs/web-event-index.md`) and the two new sections.
    - **Apply check:** eleven `OK` lines, one per entry, in Dockerfile order on a pristine
      `v1.12.32` (`ed0a1239e8`), `git apply` without `--3way`.
    - **On the fork branch:** vitest 456/456 across the 13 EventIndex-related files
      (`BrowserEventIndexManager` 282, `ElectronPlatform` 49, `SearchWarning` 34,
      `WebPlatform` 29, `EventIndex` 16, `eventIndexBounds` 15, `EventIndexPanel` 10,
      `ManageEventIndexDialog` 6, `EventIndexPeg` 5, `RoomSearchAuxPanel` 4, `PWAPlatform` 4,
      `ConfirmTokenizerChangeDialog` 1, `SeshatIndexManager` 1). One timing test ("pins the
      bounded per-query cost ... B-F1", `< 20 ms`) read 29.9 ms in a 13-file parallel run and
      2 of 3 times alone, on a loaded host; `patch-tests` retries a red vitest case twice.
      `tsc --noEmit` 0 errors, `oxlint` and `oxfmt` clean on every touched file, `knip`
      clean, `pnpm run i18n` regenerates to zero diff.
    - **On v1.12.32 with all eleven patches applied:** `tsc --noEmit` in `apps/web` 0 errors;
      the repository checks (`check-patch-registry.sh`, `check-patch-hunks.py`,
      `check-copy-markdown-vectors.py`, `browser-eventindex-invariants.mjs` 12/12) pass;
      the `patch-tests` result is under the v1.12.32 bump record below.
    - **Not run here:** the in-patch Playwright spec (upstream's harness needs a Synapse
      container) and the siwx-oidc UX1-UX8 leg, which run against a built image.
- **Upstream status: DECLINED AND CLOSED on 2026-11-05; the module-API route is PARKED.**
  After a team discussion, uhoreg (Element crypto team, the assigned reviewer) declined to
  merge #34718: Element lacks the capacity to support it, and message search on Element Web
  is a lower priority
  ([comment](https://github.com/element-hq/element-web/pull/34718#issuecomment-6669961896)).
  He offered another route if the Web App team agrees: a PR that moves message searching
  into the module API, including switching the existing Seshat-based search over, so a
  custom build can add this feature. t3chguy (Web App team) replied "I imagine it'd be
  reasonable". The author thanked both, parked that route and closed #34718 unmerged
  ([comment](https://github.com/element-hq/element-web/pull/34718#issuecomment-6671159155)),
  promising an issue first and a link back if it is picked up. The branch
  `inblockio:feat/web-event-index` stays on the fork, and
  [element-meta#3294](https://github.com/element-hq/element-meta/issues/3294) stays open.
  The keep-in-sync rule in the history below no longer applies: there is no PR to mirror.

  **The parked route, as evaluated on 2026-11-05 (nothing built):**
  - One upstream PR, interface only: expose the existing `BaseEventIndexManager` contract
    (18 methods) through the module API as a provider registration, on the pattern of
    `UrlPreviewApi.registerPreviewHandler`. Seshat's IPC manager becomes the built-in
    provider; Element keeps the crawler (`EventIndex.ts`) and the search UI. No behaviour
    change, and none of this patch's engine. Closest precedent: element-web#35440 (the
    document viewer exposed through the module API, +750/-167).
  - This patch's engine then ships as an out-of-tree module. Element Web loads modules at
    runtime from the `modules` list in `config.json` (`loadModules` in
    `apps/web/src/vector/init.tsx`), so the deployment becomes a stock image plus one
    config line, and this entry retires.
  - Key material: a module cannot reach the session pickle key this patch derives its DEK
    from. Candidate: a module-owned non-extractable `CryptoKey` in IndexedDB, deleted in
    `deleteEventIndex` (which `Lifecycle.clearStorage()` calls on logout). Check it against
    I1–I8 ("session-bound key") before choosing it; if they require derivation from the
    session, the interface has to hand the provider a derived per-provider secret instead.
  - The crawl and stats hooks (`shouldCrawl`; loading and coverage-date fields for
    `SearchWarning`) follow as separate, small, optional additions.
  - The same interface later takes matrix-sdk-search compiled to WASM as a module swap.
  - Order if resumed: an element-web issue first (CONTRIBUTING requires a linked issue for
    all but trivial PRs, and the closing comment promised one), then the PR. A human opens
    and writes both (Element policy since 2026-10-02). Address the shape question to
    `@t3chguy`, not `@t3guy`, which is a different, real account.

  **Re-entry triggers:** re-vendoring this patch at an Element tag bump becomes costly or
  conflicts; Element adds a search or event-index surface to the module API on its own
  (read `packages/module-api/element-web-module-api.api.md` at each bump);
  element-meta#3252 (Element X search) gains Web subtasks; a maintainer decides to retire
  this patch. Do not restart the route without a maintainer decision.

  **History, superseded on 2026-11-05. Was: FILED AND ACTIVELY TRACKED, trying to get this
  merged.** [element-hq/element-web#34718](https://github.com/element-hq/element-web/pull/34718)
  "Add a browser EventIndex so encrypted-room search works on the web"
  (`inblockio:feat/web-event-index` → `element-hq:develop`, author
  FantasticoFox, opened 2026-08-15). Fixes
  [element-meta#3294](https://github.com/element-hq/element-meta/issues/3294).
  Labelled `T-Enhancement` + `Z-Community-PR`. The shape of the current
  revision is a direct answer to reviewer-facing objections: an ordinary
  labs flag instead of a deployment-specific config key and a hostname
  allowlist, an upstream-neutral database name, and the gate enforced where
  it cannot be bypassed.

  This is the **one patch in this registry with a live upstream merge path**,
  so unlike the POLICY entries it is an interim carrier, not a permanent
  resident. Keep the vendored patch and the PR in sync: a change to one that
  is not mirrored in the other splits our deployment from what upstream is
  reviewing.

  Still NOT a Seshat port — the interface is upstream's, the store is ours. Do
  not describe it as "Seshat for Web" (the PR body says so explicitly, because
  the native-Seshat comparison is what makes reviewers assume WASM/SQLCipher).

  **Status as of 2026-08-31:** mergeable, CI green (6/6 check-runs + CLA), but
  **zero reviews submitted**. GitHub reports `mergeable_state: unstable`, which
  for a community PR usually means workflows awaiting maintainer approval to
  run.

  **Open reviewer-side question worth chasing:** on 2026-08-28 the maintainer
  (t3chguy) reported "I don't see any messages whatsoever" with a screenshot
  while testing, and the PR's author replied suspecting a federation delivery problem
  on our side. That is the SAME symptom class as the MSC4284 policy-server refusal
  tracked in the maintainers' notes (our sends to policy-server
  rooms are refused with a bare 400). If a reviewer cannot see test messages,
  they cannot evaluate a *search* feature — so unblocking the federation issue
  may be on the critical path to this merge. Unproven link; check it before
  assuming.
- **Deployments that used the old key must rename it.** The patch stopped reading
  `features.feature_inblock_encrypted_search` on 2026-09-12, so a bind-mounted config
  that still sets only that key serves encrypted search **off**. Rename the key to
  `feature_web_event_index: true` in the same change that moves the element image to a
  build of this patch. A single-file bind mount follows the inode: rewrite the file in
  place rather than replacing it, then check the served `config.json`. To turn the
  feature off, set the key to `false` or remove it; with the hostname fallback gone,
  removing it means off by design rather than off by accident.
- **Order:** applied SIXTH. Its `en_EN.json` hunk was generated against the
  tree with entries 1–5 applied; entry 7's `en_EN.json` hunk absorbs the two
  lines this one now adds in the `labs` section (it lands at offset +1,
  cleanly). Verified 2026-09-12 by applying all eight in Dockerfile order to
  a pristine v1.12.26 tree.
- **Retirement (rewritten 2026-11-05, #34718 closed):** when this engine runs as a module
  on a stock Element Web tag we deploy (the parked route under Upstream status), or when
  upstream ships its own browser search in such a tag, PROVIDED the replacement still
  meets I1–I8 (ciphertext at rest, session-bound key, logout wipe); verify those against
  what actually ships. Also retires if product stops requiring hosted-Web search.
- **Coverage:** the patch now carries its own Playwright leg,
  `apps/web/playwright/e2e/crypto/web-event-index.spec.ts` (3 tests under
  `labsFlags: ["feature_web_event_index"]`, driving the **real** room-info
  search box rather than calling the manager: a message sent through the
  composer into an encrypted room is found with one line of context either
  side and nothing further out; a term that was never sent reports "No
  results", asserted only after the index is proven live so the test cannot
  pass against an index that never started; and an indexed message is still
  found after a full page reload, i.e. rebuilt from the encrypted records).
  Element-tree vitest `BrowserEventIndexManager.test.ts` — 75 cases across 8
  suites including the labs gate and **two 5,000-event scale suites**
  (`SCALE_EVENT_COUNT = 5000` over four rooms, in-memory and persisted) —
  plus 8 new `WebPlatform.test.ts` cases pinning `getEventIndexingManager()`
  (never constructs while off, same instance once on, keeps handing one back
  after the flag is gone so logout can delete, one-shot cleanup of an
  orphaned database). Repo `scripts/browser-eventindex-invariants.mjs`
  re-states the crypto and search algorithms independently of the Element
  tree; it was written against the old HKDF info string and is updated here,
  but it does NOT yet cover the checkpoint HMAC or the v1 → v2 reset — a
  known gap, and the reason it is a supplement to the vitest rather than the
  proof. The siwx-oidc leg rule 2 asks for is
  `e2e/element/ew-encrypted-search.spec.mjs`, test `UX1-UX8 encrypted search on
  hosted Element Web`, on that repository's `main` (commit `2c80f2a`). It drives
  a deployed build with throwaway accounts: the search is offered (UX1), a
  unique token is found (UX2), an edit moves the hit (UX3: the old text leaves
  the index, the new text is searchable, the hit keeps the original event id),
  logout leaves no index (UX4) and no plaintext in browser storage (UX5), a
  second account cannot search the first (UX6), a reload keeps the index (UX7),
  and the siwx login is unchanged (UX8). **UX3 failed on the fourth carry** (the
  cold-tier defect the fifth carry fixes); its result on a built image is recorded by
  the promotion that ships it, and entry 6 counts as covered once UX1-UX8 passes there.
  The in-patch Playwright spec covers the same journey against upstream's own harness:
  3/3 on the fifth carry's provenance branch (see that carry for the commit). Upgrade continuity (the
  index survives an image swap in both directions) is the siwx-oidc T2 element swap
  (`upgrade-survival.sh` with `T2_SWAP=element-web`). Default `enableEventIndexing`
  stays upstream's `true` (same as Desktop).

---
- **Ported to v1.12.35 (2026-11-20).** `WebPlatform.ts` and `WebPlatform.test.ts`, no behaviour change. Upstream added
  `private updateCheckInterval?: number` right under `registerServiceWorkerPromise`, so the field hunk that added
  `eventIndexManager` and `disabledEventIndexCleanedUp` now follows that line; the import hunk and the
  `getEventIndexingManager` hunk are unchanged. The test file now wraps every `new WebPlatform()` in
  `tearDownAfterTest(...)` (upstream's lint rule `require-test-teardown` covers `*Platform` classes), and the
  eight platforms the added tests create follow that convention. Every other added/removed line is identical.
- **Ported to v1.12.38 (2026-12-18).** Pure context rebase (`Settings.tsx`, `docs/labs.md`), 0 added/removed line
  delta. `indexing/EventIndex.ts` is unchanged upstream at v1.12.38 (our only delta remains the `shouldCrawl` work),
  and `module-api` still has no search surface.


### 7. `show-attested-did.patch` — POLICY (permanent, deployment-specific)

- **What:** renders the provider-attested DID (`io.inblock.did`, MSC4133 custom profile
  field) in the TWO places Element shows an identity: directly under the MXID in the
  member-info panel, and under the Matrix ID in **All settings → Account** (the user's
  own profile). Both use Element's own `CopyableText` affordance and label it `DID` or
  `DID (unsigned)`. The settings row renders the DID **in full and case-sensitively** —
  it is the user's own identity page, and a `did:key` multibase payload is key material
  whose middle bytes an elision hides; the width-constrained member panel abbreviates it
  and carries the full value in a tooltip/title. Adds
  `src/hooks/useAttestedDid.ts`, JSX in `UserInfoHeaderView.tsx`, an `AttestedDidBox` in
  `UserProfileSettings.tsx`, two small CSS blocks, two `en_EN.json` strings.
- **Why both surfaces:** the member panel answers "who is *that*", the settings page
  answers "who am *I*" — and the second is the one a user reaches when they want to hand
  their own identifier to somebody. Shipping only the first meant the only way to read
  your own DID in Element was to open your own member panel from a room, which most
  users never do.
- **`AttestedDidBox` is a twin of upstream's `UsernameBox`, not a refactor of it.**
  Leaving upstream's component untouched means a tag bump can change it freely without
  this patch fighting the change, and reusing its class names makes the row inherit the
  section's spacing and type. The only new CSS is `overflow-wrap` — a DID is roughly
  three times an MXID's length and has no spaces. That rule is **load-bearing** on the
  settings row, which shows the whole unbroken string; it would merely be defensive if
  the value were abbreviated there.
- **Why we maintain it:** siwx-oidc publishes each user's DID into that field and the
  homeserver refuses a write to it from anyone but the provider (see
  `patches/synapse/README.md`), but **no Element surface reads it**. Verified against
  the v1.12.26 source: the only extended-profile consumers upstream are `m.tz`
  (timezone) and `org.matrix.msc4426.status`, both specific keys — there is no generic
  custom-field rendering, so without this patch the identity that the whole
  attested-DID feature exists to publish is invisible to every user of the deployment
  that publishes it.
- **Trust framing is load-bearing, and the patch states it in code:** the row is a
  **discovery hint**, not an authorization source. It does NOT verify the ES256 proof
  client-side; what makes the value trustworthy here is the homeserver write-ACL, and a
  relying party still verifies offline (`siwx-oidc-auth --verify-did`). `DID (unsigned)`
  is shown when the provider's key was ephemeral and no `proof` was minted, so the two
  cases are never conflated in the UI.
- **Failure behaviour:** every failure path renders nothing — no published field (a
  404, which is the COMMON case for users of other homeservers), a server without
  extended-profile support, a malformed value, a network error. Logged at `debug`, never
  `warn`: this hook runs for every member panel opened against every homeserver.
- **Evidence:** siwx-oidc `docs/audits/2026-09-10-msc4133-acl-probe.md` (the field is
  world-readable and provider-owned); siwx-oidc `docs/identity-model.md` for the field
  itself.
- **Upstream status:** not upstreamable as-is — `io.inblock.did` is OUR field name, and
  upstream would need a generic custom-profile-field UI (or MSC4133 field registration)
  before anything like this could land. If upstream ships generic custom-field
  rendering, this patch should be **dropped**, not ported.
- **Ported to v1.12.32 (2026-10-18).** `UserProfileSettings.tsx` context only: upstream
  removed the legacy customisation API (#33941), so the `UserIdentifierCustomisations`
  import and the `userIdentifier` memo are gone and the username box is rendered
  unconditionally with `client.getSafeUserId()`. The `useAttestedDid` import now follows
  `CopyableText`, and the `AttestedDidBox` still sits directly under the username box.
  Added/removed lines are identical to the v1.12.29 patch.
- **Retirement:** upstream renders custom profile fields generically, OR the
  `io.inblock.did` contract is retired.
- **Order:** applied SEVENTH in `Dockerfile.element` (it was last until entries 8-10
  landed). Its `en_EN.json` hunk was generated against the tree with entries 1-6
  already applied; moving it earlier breaks that hunk. Entry 8 depends on it and must
  follow it.
- **Coverage:** siwx-oidc `e2e/element/ew-attested-did.spec.mjs` (`@ew-p7`, on that
  repository's `main` since `869921c`): EW-DID1 (the member panel) and EW-DID2 (All
  settings → Account) sign in a fresh wallet, whose binding siwx-oidc publishes at first
  sign-in, and assert the DID row (label, the wallet's `did:pkh` prefix, the copy button
  copies the full DID). Negative control `EW_DID_NEGATIVE=hide-field` (the DID profile
  reads answer 404) fails both. The marker (`did_label_unsigned`, `DID (unsigned)`) proves
  only that the code reached the build.
  Note that there is no unit-test cover to fall back on either: `apps/web/test/unit-tests/**` looks like a test
  tree but is NOT executed at v1.12.26 — the vitest project includes only
  `src/**/*.test.{ts,tsx}`, and those files use the older `*-test.tsx` spelling. Do not
  add a case there expecting it to run.

### 8. `resolve-did-search.patch` — POLICY (permanent, deployment-specific)

- **What:** makes a DID typed into a search box resolve to the Matrix user it belongs
  to, in both surfaces that accept an identifier: Spotlight (via `hooks/useProfileInfo`)
  and the invite / start-DM dialog (via `InviteDialog.updateSuggestions`). Accepts a bare
  `did:key:z6Mk…` (looked for on the searcher's own homeserver) or
  `did:key:z6Mk…@peer.example.org`, which pins the homeserver to look on. Adds
  `src/utils/didLocalpart.ts` (the derivation + `resolveDidToUserId`) and its unit test,
  and moves the shared `DID_PROFILE_FIELD` constant there from entry 7's hook, which now
  re-exports it.
- **Why we maintain it:** a DID can never *be* an MXID, so without a resolution step
  there is no way to address a user by their key at all. Synapse 1.159.0's
  `MXID_LOCALPART_ALLOWED_CHARACTERS` is `a-z 0-9 - / _ . = +`: no colon — and the first
  colon in an MXID structurally ends the localpart anyway — and no uppercase, which alone
  rules out `did:key`, whose multibase payload is case-sensitive key material. Nor can the
  directory help: `user_directory_search` is an FTS index over **user ID and display name
  only** (verified in the live dev schema), and custom profile fields are not in it. The
  forward derivation is the only handle, and siwx-oidc owns it.
- **The derivation is never trusted on its own — this is the security property.**
  `resolveDidToUserId` derives both candidate localparts (modern hash-shaped and
  grandfathered legacy), then reads `io.inblock.did` back off each candidate and requires
  it to match the DID that was searched for, under the same method-aware canonicalisation
  the account is keyed on (`did:pkh` case-folded because EIP-55 is a checksum; `did:key`
  byte-for-byte because case is key material). This matters because the file is the
  **third hand-maintained mirror** of siwx-oidc's `src/mxid.rs` and a previous hand-copy
  already diverged by lowercasing everything (siwx-oidc#17). With the read-back check, a
  drifted mirror yields **no result** — it can cost a false negative, it can never point
  at the wrong person. `didLocalpart.test.ts` additionally pins the same vectors as
  `mxid.rs`'s own tests, so drift fails in CI before it ships.
- **Why the `@server` suffix, and why `@`:** a DID names a KEY, not a server, so a bare
  DID is only expressible against one homeserver — the searcher's own. The suffix is the
  smallest thing that makes a federated lookup sayable at all. `@` is unambiguous as the
  separator because W3C DID Core's method-specific-id grammar does not admit it, for any
  method (`did:pkh`'s own colons are therefore safe). The transport needs nothing new:
  Synapse's `on_profile_query` returns custom profile fields over federation, so our
  homeserver proxies the read. A 10s bound wraps the whole resolution, because a pinned
  peer that is slow or down would otherwise stall the search box.
- **What a match proves: the proof is verified in the browser (2026-09-28).** The
  field alone is only as good as the homeserver's write ACL (`patches/synapse/`), which
  holds for our own server by construction and for a peer only when it runs this stack.
  So, per a maintainer decision of 2026-09-28, Element now verifies the ES256 compact JWS in
  the field's `proof` member itself (`src/utils/didProof.ts`, a port of
  `siwx-oidc-auth`'s `verify_did_assertion`; wire contract in siwx-oidc
  `src/did_assertion.rs`):
  - header `alg` must be ES256, no `crit`, a `kid` present; checked before any key is
    fetched, so `none`/HS* downgrades never reach a key;
  - `sub` must be the searched DID and `mxid` must be byte-equal to the candidate MXID.
    The `mxid` check is the replay guard: a genuine proof copied into another profile
    fails here;
  - `iss` is PINNED to the issuer the candidate MXID's OWN homeserver advertises in its
    `/_matrix/client/v1/auth_metadata` (ours via the client; a peer's via its
    `.well-known/matrix/client` -> `base_url`). Keys are never looked up from the
    token's own `iss`;
  - keys come from that issuer's discovery `jwks_uri` (same origin as the issuer),
    selected by `kid`, no fallback. siwx-oidc's `/jwk` lists retired keys
    (`oidc::jwks`), so proofs minted before the 2026-09-27 prod key rotation still
    verify. An unknown `kid` forces one JWKS refresh before it counts as a failure;
  - the signature is raw r||s, 64 bytes, verified with WebCrypto over the RECEIVED
    signing input;
  - discovery and JWKS are cached per issuer (10 min, failures not cached), and those
    requests carry only server names and issuer URLs, never the searched DID, with
    `credentials: "omit"` and no referrer.

  Outcomes, as rendered (a marker beside the MXID in the invite dialog and Spotlight,
  never in the display name, which the found user controls):

  | Outcome | When | Shown? |
  |---|---|---|
  | VERIFIED | every check passed | yes, "DID verified" |
  | UNVERIFIED (unchecked) | proof present and the network-free checks passed, but discovery or JWKS unreachable (CORS, network, 4 s budget, malformed document) | yes, "DID unverified: signing key unreachable" |
  | UNVERIFIED (unpublished) | OUR OWN homeserver's `/resolve` named the account, but it has no signed DID yet (field absent, or no `proof`) | yes, "DID unverified: not yet published" |
  | REJECTED | proof present and fails any check: malformed, bad signature, `sub`/`mxid`/`iss` mismatch, unknown `kid` on a reachable JWKS | no |
  | no proof, formula or remote hit | field without `proof`, or no field, on anything but an own-server `/resolve` hit | no |

  The unverified-unpublished row is maintainer decision 1 (2026-09-28) and applies to
  own-server resolver hits ONLY: the formula is a guess and a remote resolver is another
  organisation's word, so neither names an account on its own. The published `did`
  member must still match the searched DID in every row, so a lying resolver still
  gets no result.

  **Honest limit, read before trusting a VERIFIED remote result:** the signature
  proves that the issuer the candidate's homeserver advertises attested the binding.
  It removes the dependency on that server's profile ACL; it does NOT protect against
  a malicious remote OPERATOR, who controls both the homeserver and the issuer it
  advertises and can sign any DID-to-MXID binding it likes. Only a signature by the
  DID's own key would close that, and the wire format carries none. Likewise an
  attacker who can make the keys unreachable gets at most "unverified", never
  "verified", which is why the two markers must stay visibly distinct.

  **Browser traffic this adds:** verifying a REMOTE candidate fetches that peer's
  `.well-known/matrix/client`, `auth_metadata`, discovery document and JWKS from the
  searcher's browser (the peer learns the searcher's IP and that someone looked up one
  of its users shortly before, but not which DID). The remote RESOLVER (which would
  receive the DID) stays off by default (maintainer decision 2). For this to verify rather
  than show "unverified", the peer's `/jwk` and discovery must admit the searcher's
  origin in CORS; for our own issuer on prod that is branch `feat/public-jwks-cors`
  (ACAO `*` on those two paths only; today prod already admits `element.inblock.io`,
  so our own users verify on our own Element either way).
- **Deliberate limits:** on a federated server (or when our own resolver cannot answer)
  only accounts that have published a signed field are findable; an account that has
  not signed in since publication started becomes findable by itself with no migration,
  because siwx-oidc re-asserts the field on every sign-in. On our own server such an
  account IS found through `/resolve`, marked "not yet published" (see the table above). The derivation is also our provider's, so a homeserver running this build with
  a different identity provider will not place its users where this computes. Typing a DID
  and pressing enter in the invite dialog does not convert it to a target
  (`convertFilter` is synchronous and resolution is not); the resolved suggestion must be
  clicked.
- **One upstream behaviour change beyond the DID path:** Spotlight's profile lookup is
  gated on `filter === Filter.People`, which is right for an MXID but would hide the only
  result a DID has, so the gate is widened by `|| looksLikeDid(trimmedQuery)`. MXIDs keep
  upstream's behaviour exactly. The hit lands in Spotlight's Suggestions section, which
  upstream renders only under the People filter, so with NO filter the section is shown
  holding the DID hit alone (fixed 2026-09-29: before that the lookup ran but its result
  was never rendered). A DID naming someone we already have a DM with shows that DM,
  which upstream would drop because the DID is in no room or member name.
- **Failure behaviour:** never throws. No extended-profile support, no such user, an
  absent or malformed field, a network error — all resolve to "no result", and a DID that
  names nobody is reported as a successful empty search, not an error.
- **Evidence:** the live dev probe behind it — `user_directory_search` holds only
  `@user:server` plus the display name; `MXID_LOCALPART_ALLOWED_CHARACTERS` read out of
  the running 1.159.0; and a full round trip on the dev homeserver from a `did:pkh` DID
  to its 16-character localpart and on to the published `{did, proof}`.
- **Upstream status:** not upstreamable as-is, for the same reason as entry 7 —
  `io.inblock.did` and the localpart derivation are both ours.
- **Resolver first, formula as fallback (2026-09-27, branch `feat/did-search-resolve-plus-federation`).**
  The lookup now asks the provider's own `GET /resolve` (siwx-oidc c5ed83b) before it
  derives anything. Order, per searched server:
  1. **Own homeserver:** the resolver is found in our own `auth_metadata` under
     `io.inblock.resolve_endpoint` (siwx-oidc branch `feat/advertise-resolve-endpoint`
     adds it; Synapse forwards unknown issuer-metadata keys, `extra="allow"`), else
     `{issuer}/resolve`. The issuer guess is allowed for our own server only.
  2. **Pinned remote homeserver:** only when `config.json` sets
     `"io.inblock.did_search": {"remote_resolvers": true}` (default OFF). Discovery is
     the peer's `.well-known/matrix/client` -> `base_url` -> `auth_metadata` ->
     advertised key, never a guess. Off by default because it is the only step where the
     searcher's BROWSER contacts another organisation (their IP + the searched DID go to
     the peer), and it needs the peer's edge to admit our origin in CORS.
  3. **When a resolver answers, its answer is final:** "account X" means only X is
     checked; "no account" means no result. It applies the real derivation and the real
     grandfathering rule (legacy first), so it cannot drift and it names the canonical
     account in the split-brain case where both shapes publish the DID (the formula alone
     would take the modern one).
  4. **When no resolver answers** (none discovered, CORS refusal, the edge limiter's 429,
     503/5xx, a 4 s budget, a malformed body, or an answer naming a different server)
     the hand-copied formula runs as before, over federation for a pinned peer, now
     LEGACY-first to match the provider's grandfathering order.
     That is what keeps cross-server search working with no browser-to-peer traffic.
  **Every candidate, from either path, is accepted only if its `io.inblock.did` read
  through our homeserver matches**, and then its proof is verified as described above.
  A lying resolver or a drifted formula yields no result, never the wrong user.
- **Why the formula copy stays:** it is the only path to a federated server whose
  resolver we cannot or should not call from the browser, and the fallback when our own
  resolver is rate-limited or down. Its drift is now checked end to end: siwx-oidc's
  `tests/fixtures/localpart-vectors.json` is proven equal to `mxid.rs` by
  `tests/localpart_vectors.rs` (siwx-oidc), the patch's test embeds that file verbatim
  and asserts `didLocalpart.ts` reproduces it, and `scripts/check-did-localpart-vectors.sh`
  proves the embedded copy is byte-identical to the fixture.
- **Ported to v1.12.32 (2026-10-18).** Two ports, no behaviour change. `DMRoomTile.tsx`:
  #33941 removed `UserIdentifierCustomisations`, so `userIdentifier` is now the bare user id;
  the DID marker is still appended to the caption. The Spotlight test hunks: upstream moved
  `test/unit-tests/components/views/dialogs/SpotlightDialog-test.tsx` to vitest at
  `src/components/views/dialogs/spotlight/SpotlightDialog.test.tsx` (#35079); the import,
  the `resolveDid` mock and the six DID cases now target that file, with `jest.mock` /
  `jest.requireActual` / `mocked` / `jest.advanceTimersByTime` -> `vi.mock` /
  `vi.importActual` / `vi.mocked` / `vi.advanceTimersByTime`. Every other added/removed line
  is identical.
- **Ported to v1.12.33 (2026-10-30).** Context only, no behaviour change: upstream replaced
  `import * as Email from "../../../email"` in `InviteDialog.tsx` with `emailLooksValid` from
  `@element-hq/element-web-shared-utils`, so the import hunk's last context line and its
  position (line 17 -> 18) changed. Every added/removed line is identical.
- **Retirement:** the `io.inblock.did` contract is retired. (The previous retirement
  condition, "siwx-oidc grows `/resolve`", is met, and the answer was to put the resolver
  in front, not to delete the formula: deleting it would drop DID search on federated
  servers, because our `/resolve` answers only for its own homeserver and has no way to
  reach a peer's.)
- **Order:** applied AFTER entry 7 and depends on it. It moves `DID_PROFILE_FIELD` out of
  `useAttestedDid.ts` into `utils/didLocalpart.ts` and rewrites that line into a
  re-export, so dropping 7 or swapping the two fails the build.
- **Load-order hazard (found 2026-11-08, Element-views K2 host tests):** `utils/didSearchMember.ts` runs
  `class DidSearchMember extends DirectoryMember` at module load, and `utils/direct-messages` reaches it through
  `createRoom` -> `RoomInvite` -> `InviteDialog`, so any module that enters `direct-messages` before `InviteDialog`
  fails with "Class extends value undefined". The served bundle's entry order is safe (the markers boot green); a
  new import order, or a test that mocks or imports `direct-messages` first, is not (import `InviteDialog` first).
  A lazy base class would remove it.
- **Coverage:** `didLocalpart.test.ts` ships inside the patch (60 vitest cases): the
  pinned vectors plus the 6 embedded golden vectors, the pkh/key case rules, shape,
  no-DID-leak, the legacy shape, the `looksLikeDid` boundary, `parseDidQuery`, the
  resolver path (advertised endpoint, issuer fallback, legacy-first formula fallback
  matching the provider, "no account" is final, a lying resolver is rejected without a
  formula second guess, fallback on 429/503/malformed/wrong-server/no-OAuth/hung
  resolver, discovery caching, remote resolver default-off, remote discovery chain, no
  remote issuer guess, remote wrong-server answer), and 22 proof-verification cases on
  keys generated inside the test (no real server's key material): verified by the live
  key, by a RETIRED key, on the formula path and for a remote user; rejected for a
  replayed proof (valid JWS, wrong `mxid`), wrong `iss` with the attacker issuer never
  fetched, our issuer signing for a remote user, another `iss` under the pinned key,
  unknown `kid` (after one refresh), bad signature, wrong `sub`, `alg` none/HS256 and
  `crit` (before any key fetch); unverified for a CORS-refused JWKS and an unreachable
  remote discovery; own-server `/resolve` hit unpublished or proof-less -> unverified;
  formula and remote-resolver hits without a proof hidden; per-issuer caching. Plus
  `DMRoomTile.test.tsx` (4: the three markers, and none for a display name that
  imitates one) and 2 `useProfileInfo` cases for the marker's data path. Mutation-
  checked: disabling the `mxid`, `sub`, `iss`, `alg`, signature, pinning, `kid` refresh,
  own-only or published-`did` check each fails at least one case. Verified against
  v1.12.29 with all eight patches applied in Dockerfile order: 97/97 across
  `didLocalpart`, `useProfileInfo`, `InviteDialog` and `DMRoomTile`; `tsc --noEmit` adds
  no errors; oxlint/oxfmt clean; `pnpm --filter element-web build` succeeds.
  **Playwright (siwx-oidc `e2e/element/`):** `ew-upgrade-capture.spec.mjs` EW-U5 and
  `ew-upgrade-assert.spec.mjs` EW-UA6, each "Spotlight resolves a DID to its MXID", run on the
  baseline before and on the candidate after an element-web swap (helper
  `spotlightFindsDid` in `helpers/upgrade.mjs`). They cover Spotlight only: the invite /
  start-DM dialog and the DID verification markers have no leg, and the two tests run only
  as part of the upgrade-survival walk, not as a patch leg of their own.
- **Stale profile cache (2026-09-29):** matrix-js-sdk's `getExtendedProfileProperty` is
  cache-first: the first read of `io.inblock.did` is written through to the client store
  (IndexedDB) and every later read returns that copy, which only an MSC4429 sync update
  for a sync-filter key would refresh (this key is not one). So a DID removed, a proof
  re-issued under a new key, or an account deactivated after the first search kept
  answering from the cache. The candidate read now uses `getExtendedProfile` (never
  cached), and writes the fresh answer back over any cached copy: a re-issued proof
  overwrites it (an account's DID itself never changes, so there is no "changed DID"
  case), a missing field is removed from the cached
  profile (the whole entry when nothing else is left), an account the server answers 404
  for loses its cached profile (any errcode: an erase-deactivated account answers
  `404 M_UNKNOWN "No row found (profiles)"` on Synapse 1.161, found by the dev browser
  run, where an `M_NOT_FOUND`-only check fell back to the stale cached copy). Only when the homeserver cannot answer (network, 5xx, unreachable
  peer) is the cached copy read, and a cached copy whose proof is REJECTED is evicted.
  No js-sdk patch needed. Not covered: `useAttestedDid` (entry 7) still reads cache-first,
  so a user-info panel opened with no DID search in between can show a deactivated
  account's DID or a proof that no longer verifies; a DID search for that user corrects
  it. 9 vitest cases (mock client modelled on js-sdk's cache-first read); disabling the
  fresh read fails 8, the proof overwrite 1, the reject eviction 1, the 404 eviction 2.
- **Spotlight coverage (2026-09-29; vitest since the v1.12.32 port, see above):** 6 jest cases in `SpotlightDialog-test.tsx`
  (verified hit with no filter and with People, unverified marker with no filter, no
  other Suggestions leak in with no filter, existing DM shown, no-results). The Spotlight
  jest suite does not load at v1.12.29 as shipped (`content-type@3` is ESM and missing
  from `transformIgnorePatterns`); run it with a local config that adds `content-type`
  to that allowlist: 37/37 with the fix, 4 of the new cases fail without it.
- **Ported to v1.12.38 (2026-12-18).** Ported `DMRoomTile.tsx` to upstream's `Member` interface
  (`member.isEmail`), `SpotlightDialog.tsx` (`shownPublicRooms`, `userMovedSelection`,
  `UIComponent.CreateDM`), and `SpotlightDialog.test.tsx` (replaced `@ts-ignore` with typed
  `importOriginal`, added `setupLeakDetection.ts` teardown).

### 9. `sw-versions-no-cache-on-error.patch` — UPSTREAM DEFECT (carry until fixed)

- **What:** in `apps/web/src/serviceworker/index.ts`, the check behind
  `tryUpdateServerSupportMap` now (a) retries `GET /_matrix/client/versions` **without**
  the `Authorization` header when the authenticated call is not `ok`, (b) never caches a
  non-`ok` or malformed answer (no `versions` array): it throws, the caller's existing
  catch serves that one request as before, and the next media request checks again,
  and (c) shares one in-flight check per server between concurrent media requests. The
  bodies of discarded error responses are cancelled. Ships the co-located vitest file
  `serverSupport.test.ts` (7 tests). Markers in the built `/app/sw.js`: `not caching
  server support`, `retrying without one` (rows of `markers.tsv`, which the Dockerfile
  checks and fails the build on if either is missing).
- **Byte-for-byte the upstream PR diff.** The patch is `git diff $(git merge-base HEAD
  upstream/develop) HEAD` of branch `fix/sw-versions-not-cached-on-error` on
  inblockio/element-web (PR head `49d24851ac`), byte-identical apart from the `index` line
  of `index.ts`, which carries the v1.12.33 blob ids (`1fc47aa1af..a4853758ba`) so that
  entry 10's `index` line chains from it. Its hunk headers carry `develop`'s line numbers;
  `git apply` places them at v1.12.33 with offsets only (no fuzz). It now also carries
  upstream's `index.test.ts` (one mock line, see below). Keep them identical: a change
  here is a change to the PR, and the reverse.
- **Re-vendored 2026-11-04 from PR head `49d24851ac`** (was `246724f407`). Since then the
  PR got a merge of `develop` by the reviewer (`c6b4a00af6`, 2026-11-02), then two commits
  answering the review: `9fc67a917c` makes the `/versions` mock in upstream's
  `index.test.ts` return a real `Response` (the old mock had no `ok`, so the two token
  tests failed in the PR's CI, as predicted below), and `49d24851ac` moves the inline
  comments of the check into TSDoc on `checkServerSupport`, `tryUpdateServerSupportMap`,
  `serverSupportChecks` and `discardBody` (comments only, no code change). Rule 4b: 0
  differing added/removed lines. At v1.12.33 with all twelve Element patches applied,
  `scripts/element-patch-tests.sh` passes 17/17 files (1918 tests), including
  `index.test.ts` 4/4, `serverSupport.test.ts` 7/7 and `mediaTokenRetry.test.ts` 6/6.
- **Re-vendored 2026-09-29 from PR head `246724f407`** (was `4ea5f83813`). The SonarCloud
  follow-up throws a `TypeError` for an `ok` response without a `versions` list (a
  non-`ok` response keeps its own `Error`, both messages end `not caching server
  support`) and uses `??=` for the shared in-flight check; no behaviour change. The
  vendored patch again equals the PR diff (0 differing added/removed lines, rule 4b).
  Dev still runs the `4ea5f83813` copy; the dev verification below is of that copy.
- **Why:** stock sw.js does `await (await fetch(versions, auth)).json()` with no status
  check and caches `supportsAuthedMedia = versions?.versions?.includes("v1.11")` for 2 h.
  A 401 error body therefore caches `false`, and every media request of that SW instance
  goes to the legacy `/_matrix/media/v3/*` endpoints, which our Synapse (authenticated
  media enforced) answers 404: all thumbnails, avatars and downloads break until the
  browser terminates the SW. The SW reads the access token from IndexedDB, and siwx-oidc
  access tokens live 300 s (same default as MAS), so an expired stored token is routine:
  any SW-intercepted media fetch between token expiry and the app's first 401-triggered
  refresh poisons the map. A 5xx (a Synapse restart, a proxy hiccup) poisons it the same
  way. `/versions` does not require auth, and media support is a server property, so the
  anonymous retry is exact.
- **Evidence (2026-09-28, dev, headless Chromium, harness
  `scripts/element-sw-media-repro.mjs`, pre-fix builds):** SW console
  `/versions response ...: {"errcode":"M_UNKNOWN_TOKEN","error":"Token is not active"}`
  then `serverSupportMap update ...: {"supportsAuthedMedia":false,...}` then
  `media/v3/download ... 404`, image still broken after a room re-open and a normal
  reload. Which leg each result tests:
  - **Live stale-token window, SW idle-terminated** (`live`, `LIVE_STOP_SW=1`): poisoned
    in **1/1 run per arm, 2 runs total** (shim and noshim, i.e. also stock Element). This
    is the leg entry 9 fixes.
  - **Delayed-refresh reopen** (`reopen`, `TOKEN_DELAY_MS=4000`: the refresh lands after
    load+3 s, the prod ordering): poisoned 2/2 with the shim, 0/2 with only guard (E)
    disabled, 0/2 with the shim blocked. These runs exercised the **guard (E) gate**
    (runtime delta `sw-boot.js`), not the SW patch: the trigger was our own canary.
    Prod log forensics: all three observed bursts started with the canary's `/versions`
    401.
  - **Fast reopen** (refresh ~1.5 s, beats every SW fetch): 8 runs, all clean, but
    those logs (`ff-*`) were taken on the 740f227 build, i.e. after the fix. No pre-fix
    fast-reopen log survives, so the earlier "not reproduced, 0/10" claim is withdrawn
    as unsupported; the ordering argument (the refresh lands before any SW fetch) is
    the reason to expect no poisoning there.
  - With (a)-(c) alone, the one media request issued inside the stale-token window still
    got a 401 on the authenticated endpoint and that image stayed blank until
    re-rendered (4/4 live runs, also stock behaviour): that is entry 10.
- **Possibly related upstream reports:**
  [element-web#34842](https://github.com/element-hq/element-web/issues/34842) (open, "All
  media 404 in Firefox") and
  [element-web#34897](https://github.com/element-hq/element-web/issues/34897) (closed,
  "After upgrade to 1.12.27, media not loading"). Neither names this mechanism. The
  missing `response.ok` check was already on our own list on 2026-07-31 (a
  service-worker hardening handover, not published) and was not acted on then.
- **Upstream status:** Filing ordered by a maintainer decision, 2026-09-28, explicit exception: the
  2026-09-01 filing policy gates only entries 2/3/4 on #34718. Issue:
  [element-web#35241](https://github.com/element-hq/element-web/issues/35241) (filed
  2026-09-28). PR:
  [element-web#35242](https://github.com/element-hq/element-web/pull/35242) (opened
  2026-09-28, head inblockio/element-web `fix/sw-versions-not-cached-on-error` at
  `49d24851ac` since 2026-11-04, earlier `246724f407` and `4ea5f83813`; no force-push).
  Checked 2026-11-04: #35241 and #35242 both open, not merged. The second review
  (florianduros, 2026-11-02) found the change sane and requested two things: the failing
  tests (the `index.test.ts` mock) and TSDoc explaining the check's paths; both answered
  by the 2026-11-04 push, re-review pending. Re-checked 2026-12-18 (rule 4b): #35242 still
  open (last activity 2026-11-05), 0 differing added/removed lines against entry 9.
  Drafts as filed in `docs/upstream/2026-09-28-element-sw-versions/`. Our tests live in
  `serverSupport.test.ts` so that they do not conflict with the maintainer PR #34955
  (hughns), which adds `serviceworker/index.test.ts`.
- **#34955 merged 2026-10-05** (`cd558745`, the tip of `develop` that day). It is in no
  release yet: v1.12.29 (ours) and v1.12.30 (latest) both predate it. It refactors
  `getAuthData` in `index.ts` and adds `index.test.ts`, whose `/versions` fetch mock
  returns `{ json }` without `ok`. Checked on `develop` at `cd558745` (2026-10-05):
  entries 9 and 10 apply with line offsets only; `serverSupport.test.ts` 7/7 and
  `mediaTokenRetry.test.ts` 6/6 pass; `index.test.ts` fails 2/4 with entry 9 applied,
  because entry 9 treats a response without `ok` as failed and the two token tests then
  get the legacy `/_matrix/media/v3` URL. Changing that one mock line to
  `return new Response(JSON.stringify({ versions: ["v1.11"] }));` makes all 17 pass.
  Element's `tests.yml` runs on the PR merged with `develop` and in the merge queue, so
  #35242 needs that change as soon as its CI runs. Bringing it in takes a merge of
  `develop` into the PR branch (a rebase would be a force-push).
- **Approved deviation (test-only, a maintainer decision 2026-10-05; CLOSED 2026-11-04
  without taking effect).** Our tag reached v1.12.31+ (which contains #34955 and
  `index.test.ts`) before the PR picked up #34955, so condition (c) was met first and the
  re-vendor from `49d24851ac` carries the full PR diff, `index.test.ts` hunk included.
  The original terms, for the record: it was to take effect when #35242 picks up #34955 together with the mock change
  above. From then on the PR diff also changes `apps/web/src/serviceworker/index.test.ts`,
  which does not exist at v1.12.29 or v1.12.30, so the vendored entry 9 cannot carry that
  hunk and leaves it out. Every other added/removed line stays identical to the PR, and
  rule 3 still applies to them. (a) Recorded here. (b) Provenance: the PR head commit
  that carries the mock change; record its sha here in the same change that re-vendors
  entry 9. (c) Closes at the first tag bump to a release that contains #34955 (entry 9
  then equals the full PR diff again), or when the patch retires. While it is in effect,
  the rule 4b drift check prints exactly that hunk's removed and added mock line, and
  nothing else.
- **At the v1.12.32 bump (2026-10-18).** Applies unchanged; retirement not met (stock
  `index.ts` still caches whatever `/versions` returns, with no `response.ok` check). No
  drift: the rule 4b check prints nothing. #35242's head is still `246724f407`; it has not
  picked up #34955, so the approved deviation above never took effect, and v1.12.31, the
  first release with #34955, meets its closing condition (c). One consequence to know:
  upstream's `apps/web/src/serviceworker/index.test.ts` now exists at our tag and fails 2/4
  with entry 9 applied (verified 2026-10-18 on v1.12.32 with all eleven patches: the two
  token tests, for the reason given above; `serverSupport.test.ts` 7/7 and
  `mediaTokenRetry.test.ts` 6/6 pass). No patch carries that file, so the `patch-tests` job
  does not run it and it is not a known-red line. It turns green once #35242 merges
  `develop` with the one-line mock change; entry 9 is then re-vendored from the PR with its
  `index.test.ts` hunk, which needs no deviation now that the file exists at our tag.
- **Retirement:** a tag bump where upstream checks `response.ok` (or otherwise stops
  caching a failed `/versions`), i.e. our PR or an equivalent merged. The patch then
  fails to apply: check, and drop it (and rebase entry 10 onto the upstream code).
- **Coverage (rule 2):** siwx-oidc `e2e/element/ew-sw-media-auth.spec.mjs` (on that
  repository's `main`): SW-1 (authed `/versions` 401, anonymous retry, image renders, zero
  legacy requests, the SW logs the retry marker) and SW-2 (one `/versions` check 503s; a room
  opened afterwards and the room opened during the outage both render). The spec runs serially,
  so a SW-1 failure skips SW-2 and SW-3. `EW_SW_OVERRIDE` serves a stock `sw.js` through its
  pass-through proxy, which is the leg's negative control. Plus the vitest file in the patch,
  and the harness below.
- **Verified on dev (rev 3a3dae8, `element-web@sha256:9db9df51…`, 2026-09-28):** served
  `sw.js` carries all three entry 9/10 markers. Playwright leg (siwx-oidc 207f4b8,
  re-run 2026-09-28 evening) **3/3 runs green** (SW-1, SW-2, SW-3 each pass in every
  run; maintainer run logs, not published). The same leg against the
  **stock v1.12.29 sw.js** (from `docker.io/vectorim/element-web:v1.12.29`, served
  through the spec's pass-through proxy via `EW_SW_OVERRIDE`) **fails every leg (1 stock
  run per leg)**: SW-1 in a full run (serial mode then skips SW-2/SW-3;
  `run2-stock.log`), SW-2 and SW-3 each alone with `-g` (`run-stock-SW-2.log`,
  `run-stock-SW-3.log`). SW-1 and SW-2 fail with the exact poisoning
  (`serverSupportMap update ...: {"supportsAuthedMedia":false}`), SW-3 with a blank
  image. Override verified in each stock run: the stock file carries none of the three
  markers, the proxy served it 4x, and the SW console lacks `not caching server support`.
  The 6 accounts these runs created and the 8 from earlier runs (14 in total, each
  verified as the creator of its own `sw-media-auth text` room) were deactivated with
  `erase: false` (maintainer run logs).
  Harness: live window (`live`, `LIVE_STOP_SW=1 LIVE_TRIGGER_S=300.8`) **3/3 shim
  and 3/3 noshim** clean, every one logging `retrying without one` and `retrying media
  request with a refreshed access token`, image rendered first time; fast reopen **3/3**
  clean. `element-deploy-audit.sh`: 21 PASS, 1 WARN, 0 FAIL. The harness's network
  counters recorded `swVersions401 = 0` in all six live runs although the SW console
  shows the 401 and the retry: that is the cold-SW blind spot documented in the harness
  header, and why its pass criteria are the SW console plus render state.
- **Earlier verification** (rev 740f227, `element-web@sha256:17b878c1…`, the unsplit
  patch; counts re-derived from the surviving logs): live window with the SW stopped
  6/6 clean, 3 per arm (4 plain, 2 with the `/token` response delayed 4 s), each logging
  both retry markers; delayed-refresh reopen 6/6 clean, which tests the guard (E) gate,
  not the SW patch; fast reopen 8/8 clean (the registry said 10/10). Not exercised in either round: the logged-out page under the new gate (the
  canary returns before probing without `mx_hs_url`/`mx_user_id`, by code reading only).

### 10. `sw-media-401-token-retry.patch` — UPSTREAM DEFECT (not filed; carry until fixed)

- **What:** in the same file, a media request sent with the stored access token that
  comes back **401** waits for the app to store a refreshed token and retries once. The
  wait has a **wall-clock deadline of 5000 ms**; every read of the stored credentials
  (`getAuthData`, which includes a postMessage round trip to the tab) is capped by the
  time left, so a tab that stops answering cannot stretch it. **One shared waiter per
  rejected token** (the same pattern as entry 9's shared check), so a room of thumbnails
  that all 401 polls once, not once per image. Before retrying it re-checks that the
  refreshed credentials still point at the request's homeserver, and it cancels the body
  of the 401 it discards. It also fixes an upstream leak it would otherwise multiply:
  `askClientForUserIdParams` never removed its `message` listener on timeout. Ships
  `mediaTokenRetry.test.ts` (6 vitest tests: retry, 5 s bound with no refresh, silent-tab
  bound with zero leaked listeners, 20 concurrent requests share one wait, homeserver
  change keeps the 401, discarded body cancelled). Marker in the built `/app/sw.js`:
  `retrying media request with a refreshed access token` (a row of `markers.tsv`, checked at build time).
- **Order:** applied after entry 9, whose context it needs.
- **Header refresh (2026-09-29):** regenerated on top of entry 9 re-vendored from
  `246724f407`. It still applied (hunks 4 and 5 at offset -4), but its `index` line and
  those two hunk headers were refreshed so the chain from entry 9 holds. Added/removed
  lines unchanged (0 differences), no behaviour change.
- **Header refresh (2026-11-04):** regenerated at v1.12.33 on top of entry 9 re-vendored
  from `49d24851ac`, whose TSDoc moves hunks 4 and 5 by 26 and 46 lines. Only the `index`
  line (`a4853758ba..73ca654e18`) and the five hunk headers changed; added/removed lines
  unchanged (0 differences), no behaviour change.
- **Why:** with entry 9 alone, the media request issued inside the stale-token window
  (between access-token expiry and the app's 401-triggered refresh) still goes to the
  authenticated endpoint with the expired token and gets a 401; the image stays blank
  until it is rendered again (4/4 live runs on dev, stock behaviour too). The SW has no
  way to refresh a token itself, so it can only wait for the app.
- **Coupling (F3):** guard (E)'s canary in `config/element-sw-boot.js` calls the SW
  wedged when its probe does not settle within **8000 ms**. A probe sent with a rejected
  token settles only after this patch's wait, so the 5000 ms bound must stay well under
  the 8000 ms timer. Change them together; both files say so.
- **Evidence:** the 4/4 live runs above; after the patch, all six live runs of
  2026-09-28 logged the retry and rendered the image first time; Playwright leg SW-3
  (the image's own media request is answered 401 while one page `whoami` 401 makes the
  app refresh) passes on the patched build and fails on stock sw.js. The auditor's
  scratch suite (not published) against this revision:
  8/8, revoked token returns the 401 after about 5.0 s, silent tab after about 4.7 s with
  0 leaked listeners, 20 concurrent 401s cost 30 postMessages in total (was one poll loop
  per request).
- **Upstream status:** UPSTREAM DEFECT, **not filed**, and not covered by the 2026-09-28
  filing exception. Recommended as a separate issue later. Polling from the SW is our
  interim carrier; the better upstream design is the SW asking the controlling tab to
  refresh (a `postMessage` the app answers with a fresh token, or with "gone"), which
  removes the polling and the fixed bound.
- **Retirement:** upstream fixes the service worker's stale-token handling (any form:
  the tab-refresh message above, or the SW retrying a 401 itself). The patch then fails
  to apply or becomes redundant: check, and drop it.
- **Coverage (rule 2):** siwx-oidc `e2e/element/ew-sw-media-auth.spec.mjs` SW-3 (a media
  request answered 401 is retried once the app has refreshed its token; on `main`; serial
  mode skips it when SW-1 fails), plus the vitest file in the patch (`mediaTokenRetry.test.ts`)
  and the harness `live` mode.
- **Ported to v1.12.35 (2026-11-20).** `apps/web/src/serviceworker/index.ts`: upstream changed `global.` to `self.` and
  replaced the `@ts-expect-error` on `clients.get` with a typed lookup followed by `if (!client) throw`, so the hunk that
  turned `const client` into an outer `let client` now reads `let client: Client | undefined` (was `unknown`; `getAuthData` takes a
  `Client` since this release) and the helpers `waitForRefreshedAuth` and `pollForRefreshedAuth` take a `Client` too. The retry
  condition gained `&& client`: `auth` is only set after the client was found, so it changes nothing and only narrows the type.
  **One hunk dropped, because upstream now does what it did:** the patch made `askClientForUserIdParams` remove its message
  listener when the 1 s wait times out; upstream replaced the per-request listener by one `message` listener plus a
  `pendingUserInfoRequests` map and deletes the entry on timeout itself (checked in `index.ts` at v1.12.35), so there is no
  listener left to remove. The `index` line of the `index.ts` section is the v1.12.35 blob of entry 9's result; entry 9's own
  `index` line (v1.12.33 blobs) is unchanged, so the two no longer chain by blob id, which `git apply` does not read.
  `mediaTokenRetry.test.ts` is unchanged and 6/6 green.


### 11. `copy-markdown.patch` - FEATURE, upstreamable (not filed; carry until upstream ships an equivalent)

- **What:** the message context menu gets a **Copy Markdown** item, in the quick-actions
  group directly above Pin (after Edit), on **right-click only**: the "..." options menu is
  unchanged. It is offered for `m.text`, `m.notice` and `m.emote` room messages that are not
  state events, redacted or undecryptable, and only when the message displays something to
  copy (visible text, an image Element shows, or maths). `canCopyMarkdown` is that cheap
  visibility check: it does not convert, because it runs on every menu render, and the
  conversion runs only when the item is clicked; neither function ever throws. The click
  copies through the existing `copyPlaintext` and closes the menu. The converter is the new
  `apps/web/src/utils/eventToMarkdown.ts` (`canCopyMarkdown`, `eventToMarkdown`):
  - A `formatted_body` (`org.matrix.custom.html`) is parsed with `DOMParser` into an inert
    document and **converted, not stripped** to CommonMark + GFM: everything Markdown can
    express is kept, everything it cannot is reduced to its text. `mx-reply`, `script`,
    `style`, `noscript`, `textarea` and `option` are dropped. It copies what Element
    displays, not what the sender wrote: a link is kept only when its scheme is one Element
    permits (`PERMITTED_URL_SCHEMES`), otherwise only its text is copied, and only `mxc:`
    images are kept (an image Element does not show is dropped). The output is kept valid
    CommonMark: emphasis is always validly paired or degrades to plain text; a fence info
    string is kept only when it is plain; a bare `http(s)` URL in text (its scheme matched as
    ASCII) becomes an `<url>` autolink only when it is a grammar-valid URI; control
    characters, `\`, `|` and an entity-like or numeric-reference `&` in link destinations
    are percent-encoded; image alt text has its whitespace collapsed; maths tex is normalised the way TeX reads it (inline line breaks become
    spaces, `%` comments are cut, blank lines in display maths are dropped, every display
    maths line is indented by four spaces); adjacent code spans are merged and empty ones
    dropped. No accidental GFM table can form: every `|` in text is escaped and every `|` in
    a destination is percent-encoded, display maths lines are indented so that no block
    syntax (a table delimiter row among them) starts inside maths, and each table cell is
    judged on its own the way GFM parses it (GFM splits a row into cells before it reads any
    inline syntax).
  - **No HTML in the copy is a checked guarantee, not a property of an enumeration of
    cases.** Every result is parsed back with commonmark (`isSafeMarkdown`); a result that
    holds raw HTML, a link with a scheme Element does not permit or a non-`mxc:` image makes
    the copy fall back to the escaped plain text of what Element displayed
    (`withSafetyNet`). Ordinary messages never reach the fallback. A seeded property test
    (1,000 messages and 200 plain bodies) pins the guarantee.
  - **The sender's source, judged on the raw event (algorithm v2, 2026-10-04).** Before
    converting, the copy checks whether the `body` provably is the Markdown source of what is
    displayed, for any sender (Element, the Matrix Rust SDK used by agents and bots, other
    CommonMark clients), using only the event's own content: no client setting, no renderer
    of the copying client. Then the copy is the `body` (reply fallback stripped, trailing
    ASCII whitespace trimmed). An HTML message qualifies when the `body` parsed as CommonMark
    and the `formatted_body` parsed as HTML map to the same canonical tree (`markdownCanon.ts`:
    blocks, emphasis, code, links and images by normalised target; tables, `~~`, task boxes,
    line breaks and whitespace compared renderer-independently), directly or with mention
    pills spliced in as `[Name](https://matrix.to/#/...)`. The `formatted_body` is only
    considered when it is plain Markdown-renderer HTML (a lexical gate and a strict tag
    allow-list; anything else is opaque and takes the converter), because Element displays
    sanitiser output whose tokenizer differs from an HTML5 parse exactly on what is excluded.
    A plain message (no `formatted_body`) is its own source and is copied as written; it is
    escaped only when unsafe. Every accepted source must pass `isSafeMarkdown` (which now also
    rejects link reference definitions) and `gfmCellsSafe` (each GFM cell judged alone). The
    algorithm is specified language-neutrally in
    [docs/copy-markdown/README.md](../../docs/copy-markdown/README.md) with conformance vectors
    ([docs/copy-markdown/vectors.json](../../docs/copy-markdown/vectors.json), byte-identical
    to the copy the patch adds, checked in CI), so an SDK port produces the same output.
    History: the first version (2026-10-03) compared against Element's own send path, which
    read client settings and only covered Element senders; it is replaced.
  - When the source is not provable, a message without `formatted_body` is escaped so that it
    renders as the literal text Element displayed, with its indentation kept as no-break
    spaces, and a message with HTML is converted as described above.
  - Heading text gets no line-start escapes (`### 1. x` stays as is); only a trailing run of
    `#` keeps its escape.
  - One new string, `action.copy_markdown` ("Copy Markdown"), in `en_EN.json`.
  - `apps/web/src/editor/` is **untouched** (the converter only imports
    `longestBacktickSequence` from `editor/deserialize`, read-only).
  Ships `utils/eventToMarkdown.ts`, `utils/markdownCanon.ts` (the canonical model),
  `utils/eventToMarkdown.vectors.json` (246 conformance vectors) and
  `vitest.browser.copy-md.config.ts` (runs the vectors in Chromium), plus two vitest files:
  `utils/eventToMarkdown.test.ts` (new, 1344 tests, including the vectors and the seeded
  property test) and five new tests in `MessageContextMenu.test.tsx` (45 in the file;
  the two "not offered" tests first assert that an item which must be present is, so they
  cannot pass on a menu that failed to render).
  Marker: the i18n key `copy_markdown` in the served English strings (a row of `markers.tsv`,
  checked at build time).
- **Order:** applied last. Its single `en_EN.json` hunk was generated against the tree with
  entries 1-10 applied.
- **Why:** [siwx-oidc-matrix-server#24](https://github.com/inblockio/siwx-oidc-matrix-server/issues/24).
  Today the only way to get at a message's source is View source, which shows the event
  JSON. Selecting and copying the rendered text loses the structure (code fences, lists,
  links, headings, tables). Copying `body` verbatim is not good enough either: depending on
  the sender it is Markdown source, a lossy plain-text fallback, or plain text with an old
  reply quote prepended. Only `formatted_body` reliably carries the formatting the reader
  saw, so it is converted, once, for every sender, except where the raw event proves that
  `body` is the sender's Markdown (see "The sender's source" above): there the copy is the
  source, so a table typed in Element or sent by an agent through the Rust SDK comes back as
  the table that was written, even though Element itself displays it as pipe text. These are
  deliberate contract changes (2026-10-03 for Element senders, 2026-10-04 for every sender
  and for plain bodies, #24).
- **Evidence:**
  - Unit suites, run against the v1.12.29 tree with entries 1-10 applied: `eventToMarkdown`
    518 tests (including the seeded property test), `MessageContextMenu` 45 tests, 563
    passed, all green; the untouched Edit composer's `serialize` suite (24 tests) passes
    alongside (587 in the three files). The 2026-10-03 sender's-source change added 60
    tests, among them a synthetic message with a GFM table, task boxes, soft breaks and a
    `### 1.` heading whose `formatted_body` is produced in the test by Element's own
    `htmlSerializeFromMdIfNeeded`; the new tests were red against the previous converter.
  - Playwright spec `e2e/element/ew-copy-markdown.spec.mjs` in the siwx-oidc repo (branch
    `feature/ew-copy-markdown`, commit `cdc248e`, unchanged between the two runs below), four
    legs: CM1 position above Pin, CM2 content after an edit, CM3 absent on an image, CM4 plain
    body escaped.
  - **Sender's source (2026-10-03).** The spec gained a fifth leg, CM5 (siwx-oidc branch
    `e2e/ew-copy-markdown-cm5`, commit `40181ab`): a synthetic message with a GFM table, task
    boxes, soft line breaks and a `### 1.` heading is pasted into Element's composer and sent
    through Element's own send path (asserted: encrypted on the wire, `body` equals the typed
    text, `formatted_body` present), then Copy Markdown must return exactly the typed text.
    **Red** against the previous entry 11 image (`2db28d070673`, the one deployed until then):
    CM1-CM4 passed, CM5 failed with the reported symptoms (`\|` rows with a trailing `\`, a
    `\` at each soft break, `\[ \]`, `### 1\.`). **Green** against the image built from this
    commit's patch (`localhost/ew-copy-md:patched6`, id `d16918fd6100`; rule-4 loop 11 `OK`
    against v1.12.29): 5 passed, 0 failed, 0 skipped; `ew-sw-media-auth.spec.mjs` 3 passed.
  - **Algorithm v2, the sender's source on the raw event (2026-10-04).** Unit: `eventToMarkdown`
    1344 tests (246 conformance vectors: 86 source, 7 source with mentions, 137 converter, 16
    escaped), the vectors also in Chromium (249 tests), `MessageContextMenu` 45, `serialize` 24;
    every converter and escaped golden of the first release is byte-identical. Three audits
    (an independent one, a re-audit, and a reduced final one) found and closed: hidden code text
    and CDATA-hidden links (the HTML side now uses its own strict grammar, so no parser
    difference applies), nested reply fallbacks, link reference definitions under GFM, a
    backslash in a link target, HTML5 formatting-element reconstruction, and a quadratic parse
    (`[a](b` repeated took about a minute at 64 KiB; guarded, every 64 KiB shape now under
    250 ms). A differential fuzz in Chromium (about 12,000 accepted inputs) found no text or
    link that the copy carries and Element does not display. Rule-4 loop: 11 `OK`.
    e2e (siwx-oidc branch `e2e/ew-copy-markdown-cm6-cm7`, commit `bcda271`), legs CM6 (Markdown
    sent through the Matrix Rust SDK's `text_markdown`, its real HTML) and CM7 (a plain-body
    Markdown bot): **red** against the previously deployed image (`d16918fd6100`): CM1-CM5
    passed, CM6 and CM7 failed on the clipboard comparison; **green** against the image built
    from this commit's patch (`localhost/ew-copy-md:patched9`, id `fe043135e457`): 7 passed,
    0 failed, 0 skipped; `ew-sw-media-auth.spec.mjs` 3 passed.
  - **Green** (2026-10-03, before the sender's-source change): the image built from the
    first `copy-markdown.patch`
    (`localhost/ew-copy-md:patched4`, id `2db28d070673`, all five files applied cleanly, the
    served i18n JSON carries `copy_markdown`) served by the local stack: 4 passed, 0 failed,
    0 skipped. The regression spec `ew-sw-media-auth.spec.mjs` on the same image: 3 passed.
  - **Red** (2026-10-02), the negative control: the same spec against the baseline image
    (`localhost/ew-copy-md:baseline`, id `34121b8b6331`, v1.12.29 plus entries 1-10, no
    feature): CM1, CM2 and CM4 failed with "the Copy Markdown menu entry is missing", CM3
    (the entry must be absent on an image) passed.
  - **Differential check** (2026-10-03): the converter's output was parsed with commonmark.js,
    markdown-it and markdown-it with `html: true` (281 probe outputs by the orchestrator, 21,521
    by the implementer's wider run): 0 outputs with raw HTML, a link with a scheme Element does
    not permit or a non-`mxc:` image. Two residuals are documented, not fixed: markdown-it
    with `linkify: true` turns visible `//host` text into a link (the text shown is the
    destination), and marked, which is not CommonMark compliant, mis-parses some adversarial
    link labels, code spans and alt text.
- **Upstream status:** **not filed.** No element-hq issue or PR for a copy-as-Markdown action
  exists (searched 2026-10-02). Filing is on hold by maintainer decision (2026-10-03), tracked
  in #27, which also decides whether the 2026-09-01 filing policy above (it gated entries 2, 3 and 4 on #34718, resolved FAILURE on
  2026-11-05) extends to this entry. Rule 3 applies in the meantime: this is an interim carrier, and it becomes UPSTREAM-TRACKED, with
  the vendored patch kept identical to the PR diff, the day it is filed.
- **Ported to v1.12.33 (2026-10-30).** Upstream removed `copyPlaintext` from `utils/strings`
  in favour of `copyPlainTextToClipboard` from `@element-hq/element-web-shared-utils`, which
  `MessageContextMenu.tsx` already imports there. The menu hunk now calls
  `copyPlainTextToClipboard`, the import context line reads `import { getSelectedText }`, and
  the test asserts on `copyPlainTextToClipboard` (the stock test file already mocks that
  package). Same behaviour: both write the plain string to the clipboard.
- **Retirement:** upstream ships a copy-as-Markdown (or equivalent) message action. The patch
  then fails to apply on the `MessageContextMenu.tsx` hunks or becomes redundant: check, and
  drop it, together with `utils/eventToMarkdown.ts` and the `action.copy_markdown` string.
- **Coverage (rule 2):** siwx-oidc `e2e/element/ew-copy-markdown.spec.mjs` (on that repository's
  `main`): CM1 (the entry sits directly above Pin), CM2 (content after an edit), CM3 (absent on
  an image; passes on stock by design), CM4 (a plain body is escaped), CM5 (Markdown typed in
  the composer is copied back exactly), CM6 (content sent through the Matrix Rust SDK) and CM7
  (a plain-body Markdown bot). Plus the two vitest suites in the patch and its conformance
  vectors.
- **Potential follow-ups (not scheduled, 2026-10-05):** converter fidelity for crafted HTML,
  an independent audit of the strict grammar, and a Rust SDK port of the rule. Each is
  described in [docs/copy-markdown/README.md](../../docs/copy-markdown/README.md#potential-follow-ups)
  and needs its own go.
- **Related upstream defect:** [element-hq/element-web#35314](https://github.com/element-hq/element-web/issues/35314)
  (filed 2026-10-05, not caused by this patch). The first message context menu after a page
  load is clamped into the window before Pin and Remove are added, so it can open partly
  below the window, and a click on an entry while it is there is lost. The e2e spec works
  around it by settling the menu before it clicks (`settleMenu`); drop that once upstream
  fixes the clamp.

### 12. `sw-idb-reconnect.patch` - UPSTREAM DEFECT (not filed; carry until fixed)

- **What:** `apps/web/src/utils/StorageAccess.ts` caches one IndexedDB connection to `matrix-react-sdk` for the
  life of its context; the service worker reads the access token through it on every media request. The patch sets
  `onclose` and `onversionchange` on that connection (the latter closes it, so another context's `deleteDatabase` or
  upgrade is no longer blocked by the worker) and drops it from the cache; a transaction that throws
  `InvalidStateError` (a closed or closing connection) closes the old one, opens a new one and retries once. Other
  errors are not retried. Ships 3 vitest tests in `StorageAccess.test.ts` (another context deletes the database and
  the next call reopens it; a closing connection is reopened once; a different error is not retried). Marker in the
  built `/app/sw.js`: `IndexedDB connection lost; reopening` (the warning on the reopen path).
- **Why (2026-10-25, after the prod Matrix move):** Element Web in Chrome showed every image broken while Element X
  was fine. Synapse's log: 210 tokenless `/_matrix/media/v3/` requests in 90 minutes, all 404, all from Chrome.
  The worker's token lookup failed on its cached connection on every request, its rewrite caught the error
  ("SW: Error in request rewrite.") and fell back to the tokenless URL. The state is sticky: an open tab keeps the
  worker alive and a normal reload reuses it; only DevTools "Unregister" (a new worker, a new connection) healed it.
  None of the guards caught it: (A) and (B) do not apply to a controlled page, (E) heals only a worker whose fetch
  hangs, and the per-build `sw.js` stamp acts only on a deploy. Record: aqua-ops
  `migrations/hosts/2026-10-25-matrix-to-prod-01-after-action.md`, F6.
- **Order:** after entry 11; touches no file of any other entry. Entry 13 comes after it.
- **Upstream status:** UPSTREAM DEFECT, not filed. The connection cache in `StorageAccess.ts` has no close or
  version-change handling at v1.12.32.
- **Retirement:** upstream handles a closed connection in `StorageAccess.ts` (any form). The patch then fails to
  apply or becomes redundant: check, and drop it.
- **Coverage:** the vitest file in the patch, run by the `patch-tests` stage on every pull request.
- **Ported to v1.12.38 (2026-12-18).** Ported `apps/web/src/utils/StorageAccess.ts` while preserving
  upstream's `{ durability: "strict" }` transaction option (`#27969`). Close and `versionchange`
  handling remain absent upstream at v1.12.38.

### 13. `room-retention.patch` - FEATURE, local (no upstream PR opened by us; carry until upstream ships an equivalent)

- **What:** disappearing messages in Element Web, all of it behind **one** `config.json` key,
  `io.inblock.room_retention`, an object `{"choices":[{"ms":86400000,"label":"1 day"}, ...]}` (a choice needs a positive
  integer `ms` and a non-empty `label`; other entries are dropped). **Key absent, null, a string or an array means stock
  Element in every respect**: no picker, no notice, nothing hidden, no timer, the SDK option untouched (tests prove each
  point, including that `m.room.retention` events get the same tile factory result as on the base commit in both modes of
  "show hidden events"). With the key set:
  - **Picker** (Room Settings -> Security & Privacy, section "Disappearing messages", `RoomRetentionSection.tsx`): Off, then
    the configured choices in config order. A choice writes `{"max_lifetime": <ms>}` to `m.room.retention` (state key `""`).
    **Off is written as `{"min_lifetime": 0}`, never `{}`**, because a running Synapse ignores a retention event that has
    no integer key. Read side: `{}`, `null`, a min-only value, a string, a float, 0 and a negative number all show as Off.
    A value outside the configured choices (written by another client, or a choice since removed from the config) is
    shown, selected, as a custom value ("Custom (2m)" when exact in its largest unit, else "<N> ms"); a value equal to a
    choice's `ms` shows that choice's label. Without the power level to send the state event the control is disabled, shows
    the value and says only room admins can change it; no send is attempted. A failed send rolls the selection back and shows
    an error dialog (not the raw server text). The section follows room state from other clients (`refreshWhenTypes`).
  - **Timeline notice:** "%(senderName)s set messages in this room to disappear after %(duration)s." and "... turned off
    disappearing messages."; none for an event that changes nothing.
  - **Hiding:** an event older than the room's `max_lifetime` is not shown (non-state events only, as Synapse applies
    retention). `shouldHideEvent.ts` covers the timeline, threads and thread panel, the read-marker scan, unread logic, the
    room list preview, edit-last and the new timeline view model; `MessagePanel.shouldShowEvent` checks it before the "show
    hidden events" early return and the highlighted-event override, so an expired event is never drawn. `MessagePanel` keeps
    one timer for the next expiry so an event that is fresh at mount disappears while the room stays open, no interval and
    no timer when the feature is off or the room has no policy. Own guards: search results (`RoomSearchView`,
    `SearchResultTile`), pinned messages (`usePinnedEvents`), the reply quote (`ReplyChain`), the thread summary's last
    reply (`ThreadSummaryViewModel`), and the room list preview re-generates when its event expires
    (`MessagePreviewStore`, one timer per room with a policy).
  - **Unread badge, receipts, scroll (2026-11-18, found by the first browser trial on dev):** all three only in a room with
    a policy. (a) The room's unread count and activity dot are not shown when every unread event loaded after the read
    position has expired (`RoomNotifs.ts`, `RoomNotificationState.ts`, one timer per room state so the badge clears when
    the last such event expires). The server keeps counting expired events and refuses a read receipt for them; the count
    is kept whenever this cannot be told (over-count in doubt). Thread counts, other devices' counts, push and e-mail counts
    are unchanged. (b) No read receipt and no fully-read marker is sent for an expired event (`TimelinePanel.tsx`).
    (c) When the tile the timeline was pinned to expires, the timeline goes to the newest messages (`MessagePanel.tsx`).
  - **The SDK's own retention is forced off while the key is set.** `utils/createMatrixClient.ts` passes
    `unstableMSC1763Retention: false` instead of the `feature_retention` labs value: that SDK path treats Off written as
    `{"min_lifetime": 0}` wrongly and turns expired events into "Message deleted" tiles. Key absent: the line behaves as
    on the base commit.
  - **Server limits:** the picker's choices must lie inside the server's `allowed_lifetime_max`. Synapse serves by the
    room's raw `max_lifetime` and applies the `allowed_lifetime_*` clamp only in its purge job (measured on dev,
    2026-11-18): with a choice above the limit the purge job deletes messages at the clamp, earlier than the room's setting
    says. Keep the config's choices within the server's limits (the `retention` section, on our servers the file
    `/data/conf.d/retention.yaml` loaded by `entrypoints/matrix_server.sh`).
  Ships 163 vitest tests in 16 test files (list under Coverage); 2 new source files (`utils/RoomRetention.ts`,
  `RoomRetentionSection.tsx`), 16 stock files changed, 34 files in all. Marker in the built i18n file `en_EN.json`:
  `turned off disappearing messages.` (the Off notice).
- **Limits (stated, not hidden):** *Not updated while open:* search results, pinned messages, a reply quote and the thread
  summary are evaluated when they render or load; a message that expires while one of them is open stays until it is
  rendered again (the room timeline and the room list preview do update). Search result counts still count expired hits,
  and a search tile may treat a hidden expired event as its predecessor when it decides on a continuation. *Not covered:* the
  composer's reply preview, exports, OS notifications, the browser search index's stored copies (entry 6), other devices'
  caches and clients, and client clock skew (a clock that runs behind shows a message slightly longer until the server stops
  serving it; the check uses the event's server timestamp against the local clock). Hiding is a display rule: the server
  purges on its own schedule, and a client without this patch still shows an expired event until then.
- **Why (2026-11-18, track room_retention M2):** rooms need a disappearing-messages setting that users can see and set, and
  that also holds in the interface between the server's purge runs. Stock Element has no stable picker (its retention support
  is a labs flag that only drops events inside the SDK) and no notice for `m.room.retention`. The behaviour sits behind a
  config key so a deployment turns it on per environment and the same build serves everyone else unchanged.
- **Order:** after entry 12 (entry 14 follows it). Stock files it changes that another entry also changes:
  only `apps/web/src/i18n/strings/en_EN.json` (entries 1, 3, 4, 5, 6, 7, 8 and 11 also touch it; checked with `grep '^+++ b/'`
  over the other patches), in a different place (a new top-level `room_retention` object between `room_list` and
  `room_settings`); its hunk was generated on the tree with entries 1-12 applied. No other stock file is shared, so a
  reorder against 1-11 is possible only as far as that `en_EN.json` context allows; keep it last. It adds no dependency and
  changes no lockfile. Checked 2026-11-18: `git apply --check` of entries 1-12 then 13 on a fresh export of v1.12.33
  succeeds, and the result is the same tree (git tree hash) as the development branch.
- **Upstream status:** FEATURE, local. **No upstream PR is opened by us:** whether to propose it upstream is the owner's own
  decision. Nothing equivalent is shipped upstream at v1.12.33 (the `feature_retention` labs flag is SDK-level, has no
  picker and no notice).
- **Retirement:** upstream ships a disappearing-messages picker with client-side hiding (the patch then fails to apply on
  `SecurityRoomSettingsTab.tsx`, `MessagePanel.tsx` or `shouldHideEvent.ts`, or becomes redundant: check), or the deployment
  drops the feature. Remove the patch, the `room_retention` strings, the `io.inblock.room_retention` key from the
  deployments' configs, the `markers.tsv` row and this entry.
- **Coverage:** the 16 vitest files in the patch, 163 tests, run by the `patch-tests` stage on every pull request:
  `utils/RoomRetention.test.ts`, `shouldHideEvent.roomRetention.test.ts`,
  `components/structures/MessagePanel.roomRetention.test.tsx`, `utils/createMatrixClient.roomRetention.test.ts`,
  `components/views/settings/tabs/room/SecurityRoomSettingsTab.roomRetention.test.tsx`,
  `TextForEvent.roomRetention.test.ts`, `events/EventTileFactory.roomRetention.test.ts`,
  `stores/message-preview/MessagePreviewStore.roomRetention.test.ts`, `hooks/usePinnedEvents.roomRetention.test.tsx`,
  `components/views/elements/ReplyChain.roomRetention.test.tsx`,
  `components/views/rooms/SearchResultTile.roomRetention.test.tsx`,
  `components/structures/RoomSearchView.roomRetention.test.tsx`,
  `viewmodels/room/timeline/event-tile/ThreadSummaryViewModel.roomRetention.test.ts`,
  `RoomNotifs.roomRetention.test.ts`, `components/structures/TimelinePanel.roomRetention.test.tsx` and
  `stores/notifications/RoomNotificationState.roomRetention.test.ts` (all under `apps/web/src/`; none edits a
  stock test file). The key-absent cases (stock behaviour) are in every one of them. **Coverage (rule 2):** Playwright leg:
  siwx-oidc `e2e/element/ew-room-retention.spec.mjs`, lands with the dev deploy (track room_retention M6); until then there is
  no browser leg, and the look of the picker (spacing of its hint) has not been seen in a browser.
- **Ported to v1.12.35 (2026-11-20).** `MessagePanel.tsx`: upstream replaced two imports near the one this patch adds, so the
  `isEventExpired, nextExpiryDelay` import hunk now follows `DateSeparatorWrapper`. Context only, every added/removed line is
  identical.
- **Ported to v1.12.38 (2026-12-18).** Ported onto upstream `#35820`: `usePinnedEvents.ts` chains
  `.filter(!isEventExpired)` after upstream's `redactedEvents` map; `MessagePreviewStore.ts` preserves
  `RTCNotificationEventPreview`, `CallStore`, and `onRedaction`; `createMatrixClient.ts` preserves
  `enableEncryptedStateEvents: false`; and three `.roomRetention.test.*` files gained `setupLeakDetection.ts` teardowns.


### 14. `client-views-host.patch` - FEATURE, local (carried from our fork branch; carry until upstream ships an equivalent)

- **Provenance:** repository `inblockio/element-web`, branch `element-views/m1-host`, commit
  `b06070189ba46e85e495b74b82db2998517f99d3` (head of that branch when carried, 2026-11-08), cut as a diff against `v1.12.33`
  (`45671bc88f`, the tag's own commit, an ancestor of the pinned commit): 41 source files, all unchanged, and 34 `apps/web` test
  files, plus our own parity test `apps/web/src/client-views/ClientViews.stockParity.test.tsx`. 76 files in the patch (24 new
  source files in `apps/web/src/client-views/`, 17 modified source files, 35 test files). No `package.json` or lockfile change.
- **What:** the host layer that lets Element Web show another user interface (a "kit", first one: Rocket.Chat) for the same
  Matrix account. A kit is a separate static web app served from `/kits/<id>/`; the host mounts it in a full-size same-origin
  iframe and feeds it Element's own view models (rooms, timeline, composer, threads, search, pins, files, call hand-off). The
  user switches from the user menu ("Switch to Rocket.Chat", back through "Back to Element" or the URL parameter
  `?client_view=stock`); the choice is stored per device (setting `clientView`, default `stock`).
- **Differences from the pinned commit:** one line of test code, nothing in the 41 source files. In
  `apps/web/src/client-views/ViewModelBridge.test.ts`, the test "the hand-over after a power-levels event reads the new power
  level" now moves `Date.now` forward 5 ms (`vi.spyOn(Date, "now")`, restored right after) before the power-levels change.
  Why: matrix-js-sdk emits `RoomState.members` for a power-levels change only when `member.getLastModifiedTime()` (whole
  milliseconds) changed; the test created the member and changed its level inside one millisecond, so on a fast machine no
  event fired and the test failed (5 of 10 runs locally, all 3 attempts in the PR's CI). The host branch is read-only for us, so
  the fix lives only in this patch.
- **Left out, and why:** 3 files of the 78 in the pinned commit's diff. The 2 Playwright files
  (`apps/web/playwright/e2e/client-views/switch.spec.ts` and its `fixture-kit/index.html`): the `fixture-list` test kit never ships
  in an image, and Playwright specs are outside the patch-test selection. And
  `packages/shared-components/src/menus/UserMenu/UserMenuViews.test.tsx`: no runner owns it (`scripts/element-patch-tests.sh` runs
  only `apps/web` files and fails the job on a test file outside them); the label it would test is covered by the parity test.
- **Gates: two, both needed.** (1) `config.json` key `client_views`, a list of `{"id", "name", "url"}` (a descriptor counts only
  when all three are strings and `id` is non-empty and not `stock`), and (2) `"features": {"feature_client_views": true}` (a
  device-only setting, `default: false`, config-prioritised). Both absent is stock Element: no iframe, no request under `/kits/`,
  no switch in the user menu, no facelift class on `body`, no bridge constructed. Flag without a kit, kit without the flag, an
  empty list and malformed values (no url, no name, non-string url, non-array) are stock too. Proved by
  `ClientViews.stockParity.test.tsx` (18 tests: the real registry, gate, user-menu view model and a real `UserMenu` render; it
  includes a control case that mounts the iframe after the switch, so the stock assertions can fail). `config/element-config.json`
  and every other sample or default config in this repository carry neither key; a deployment's own config does.
  Inert load-time cost without the gates: the facelift stylesheet is bundled into the main CSS but matches only
  `body.mx_ClientViewFacelift_rocketchat`, a class set only while a kit is mounted.
- **Ride-along behaviour changes that act without the gates** (five small hunks of the pinned commit, carried as they are so the
  patch stays the exact diff on every host bump; each has a test in the patch; a named target of the tier H audit):
  1. `PinningUtils.ts`: pin and unpin work on a copy of the pinned list and wait only for the state event; a failed `read pins`
     account-data write is logged and no longer fails the pin. A stock user notices: a refused pin no longer corrupts the live
     pinned list, and a pin no longer fails because the read marker could not be written.
  2. `RoomListViewModel.ts`: the open room is marked in the room list right at start (a preview item is built first), and a
     re-sort is exempt from the sticky room. A stock user notices: changing the sort order no longer keeps the old room pinned in
     place.
  3. `LatestRtcNotificationEventStore.ts`: call notification events are decrypted (`decryptEventIfNeeded`, in try/catch, later
     decryption watched) and `getNotificationEventId` no longer pre-checks the timeline. A stock user notices: call notifications
     in encrypted rooms are matched after decryption, so ringing states are missed less often.
  4. `LocalEchoWrapper.ts`: the echo expires before the rollback notification. A stock user notices: a settings write the server
     refuses rolls back to the old value for watchers instead of briefly showing the new one.
  5. `PipContainer.tsx`: `updateShowWidgetInPip()` runs once on mount. A stock user notices: a widget that was already persistent
     when the container mounted is shown in picture-in-picture right away.
  The other hunks outside `client-views/` do nothing without a kit: `MatrixChat.tsx` and `RoomViewStore.tsx` are guarded by
  `isHostPanelSlotMounted()`, `RoomSummaryCardView.tsx` has a new optional `hostPanel` prop (default off), the composers an optional
  `options.useMarkdown` (default unchanged), `RoomSummaryCardViewModel.ts` takes its store from `SDKContext` with the old singleton as
  fallback, and `UserMenu.tsx` (shared-components) renders nothing for an empty or absent `views` prop. The labs flag and the
  `clientView` setting are new entries in `Settings.tsx`; the 4 new `labs|client_views*` and the `user_menu|switch_view` strings are
  new entries in two `en_EN.json`.
- **Known property:** the registry accepts any string as a kit `url` (no restriction to `/kits/`, no same-origin check); the frame
  gets `sandbox="allow-forms allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox allow-downloads"`. So
  `client_views` is operator-trusted configuration, like the homeserver URL: whoever can write `config.json` can frame any page
  with the user's origin privileges. Three characterisation tests in the parity file record this; no restriction is invented here.
  Hardening it (reject non-`/kits/` urls in `registry.ts`) would fork this patch from the pinned commit and is a separate decision.
- **Known limit:** the same same-millisecond race can leave the face's pin offer (`canPin`) stale in production until the next
  room-state emission (a create, a join and a power-levels change within one millisecond in one sync batch). Rare; not fixed here.
- **Not in this entry:** the kit itself. It is built in the image's `rc-kit` stage and copied to `/app/kits/rocketchat/`, in a
  separate change; the shipped `config.json` writes exactly one descriptor (rocketchat). This entry is inert until a deployment's
  config sets both gates.
- **Order:** after entry 13 (entry 15 follows it). Proved 2026-11-18 (re-proved on the rebuilt entry 13 of PR 92, development head 7eaa916, branch `rret/face-carry-2` cut from entry 13's head 8d6a10d): entries 1-14 apply in the Dockerfile's order with
  `git apply --verbose` (no `--3way`) on a fresh export of `v1.12.33`, and the resulting tree hash equals the development branch's
  (`1ff2d0aa93207d99d4d92b59d9b5511739eaadd1`). The face and entries 1-13 share 4 files (`MatrixChat.tsx`, `MatrixChat.test.tsx`,
  `apps/web/src/i18n/strings/en_EN.json`, `settings/Settings.tsx`), merged by hunk separation; the reverse order (face first)
  applies clean too and gives the same tree. A later rebase of entry 13 or 14 must re-run the check.
- **Upstream status:** FEATURE, local. Not proposed upstream; Element has no client-view mechanism.
- **Retirement:** the deployment drops the Rocket.Chat face, or upstream ships a client-view or alternate-UI host. Remove the patch,
  its `COPY` and `git apply` lines, the `rc-kit` stage and its `COPY`, the `client_views` and `feature_client_views` config keys, the
  `markers.tsv` rows and this entry.
- **Refreshing the entry when the host branch moves:** take the new head of `element-views/m1-host` (check it still descends from
  the Element Web tag in `ELEMENT_WEB_TAG`, else rebase it first), build the tree as entries 1-13 on that tag plus the branch
  diff, and re-cut the diff from the new pinned commit with the same exclude list (the 2 Playwright files and
  `UserMenuViews.test.tsx`, plus any new file outside `apps/web` or under `playwright/`), keeping our parity test. Then update the
  commit, file counts and test counts in this entry, drop the test-line difference above once the host branch carries the fix, re-run the tree-hash proof, `scripts/check-patch-registry.sh`,
  `scripts/check-patch-hunks.py` and the patch tests.
- **Coverage:** 35 vitest files in the patch, 1047 tests (26 new files in `apps/web/src/client-views/` with 754 tests, our parity
  file with 18, and 8 files outside that folder with 275: `MatrixChat.test.tsx`, `PipContainer.test.tsx`, `SettingsStore.test.ts`,
  `RoomViewStore.test.tsx`, `LatestRtcNotificationEventStore.test.ts`, `RoomListViewModel.test.ts`, and the new
  `LocalEchoWrapper.test.ts` and `PinningUtils.copy.test.ts`), run by the `patch-tests` stage on every pull request. Run on the
  development tree: 0 failed, and `pnpm run lint:types` clean. `apps/web` consumes `packages/shared-components/dist`, which this
  entry changes (`UserMenu.tsx`), so the stage builds that package after the patches apply. **Coverage (rule 2):** no Playwright leg
  (the one carried upstream-side is the fixture-kit spec, left out); a browser leg that switches to the kit lands with the dev deploy
  (track room_retention). Until then no browser has seen the face in this image.
- **Ported to v1.12.35 (2026-11-20).** Four context ports, no behaviour change. `PipContainer.tsx`: upstream added the
  `documentPipStore` listener at the end of `componentDidMount` (Document Picture-in-Picture), so the patch's
  `this.updateShowWidgetInPip()` call is the last statement after it, as before, and now also sees the document-PiP state.
  `RoomListViewModel.ts`: upstream added `this.activeFilter = activeFilter;` above `this.roomsResult = roomsResult;`, so the
  `lastSortAlgorithm` initialisation follows `this.sections = sections;`. `LatestRtcNotificationEventStore.test.ts` and
  `RoomListViewModel.test.ts`: import context only (the former gained `onTestFinished`).
  **Test harness fix:** `ClientViewGate.test.tsx` (3 of its 22 tests failed on the new tag). Upstream moved to happy-dom 21,
  which gives an iframe a `contentWindow` only when it loads its page (`enableIframePageLoading`), and nothing is served under
  test; happy-dom 20 gave it a blank window. The test now stands in an `EventTarget` as `contentWindow` before the first
  `load` (`kitFrame()`), as a browser keeps the same window across a reload. Component code unchanged; the three tests
  (G4 reload check, dropped deadline, way back after a failed reload) pass again, 22/22. Not listed in
  `patch-tests-known-red.txt`.
- **Ported to v1.12.38 (2026-12-18).** Ported onto `SDKContextClass.instance.roomListStore` (upstream removed
  `RoomListStoreV3.instance`), graduated MSC4095 `getBundledUrlPreviews` (removed `feature_msc4095_url_preview_bundle`
  and `documentPreviewsEnabled`), optional `UrlPreviewImage.imageThumb`, lazy `ExportDialog`,
  `MatrixChat.test.tsx` / `SettingsStore.test.ts` updates, replaced `viewModel as any` with `unknown`, and added
  `setupLeakDetection.ts` teardowns.


### 15. `client-views-room-retention.patch` - FEATURE, local (our own feature, not an upstream defect; carry until upstream ships an equivalent)

- **What:** disappearing messages in the Rocket.Chat face (track room_retention, milestone M4, decisions D14 and D15). It depends on
  entry 13 (`room-retention.patch`: the `io.inblock.room_retention` key, `nextExpiryDelay`, `textForEvent`) and on entry 14
  (`client-views-host.patch`: the host layer and the bridge). Under the face it does three things; 8 files, all under `apps/web/src`:
  1. **Room Information card.** The card gains ONE entry, "Disappearing messages", only with the host panel AND the config key
     `io.inblock.room_retention` set. It opens Element's Room Settings on Security & Privacy for that room. The stock Settings entry
     stays hidden under the face, as in entry 14 (`RoomSummaryCardView.tsx`, `RoomSummaryCardViewModel.ts`).
  2. **Expired messages.** `ViewModelBridge.timeline()` hands the kit an `expired` stub for a message past the room's `max_lifetime`
     (the kit never drops a message that is merely absent), also for a message handed over earlier that Element's view model has
     already dropped. ONE timer in the bridge, computed with entry 13's `nextExpiryDelay` over the window's events and the messages already handed to the kit (so a message that left the window before it expired still gets its stub), is re-armed on timeline changes and on
     `m.room.retention` state events and cleared on dispose. An expired parent is no longer quoted in a reply (`ViewModelBridge.ts`,
     `types.ts`).
  3. **Notice line.** An `m.room.retention` state event becomes a `retention` line whenever entry 13's `textForEvent` has a notice for
     it. Two new strings, `room_retention|face_notice_set` and `face_notice_off`, carry no sender name, because Rocket.Chat's system
     line prints the name itself (`en_EN.json`).
- **Gating:** with `io.inblock.room_retention` absent no timer is created, no stub and no line is produced, and the card is as in
  entry 14. Without the face gates of entry 14 (`client_views`, `features.feature_client_views`) none of this code runs.
- **Cost of a host bump:** the patch forks three files of entry 14 from the pinned host commit `b06070189b` (`ViewModelBridge.ts`,
  `types.ts`, `RoomSummaryCardView.tsx`) and also changes `RoomSummaryCardViewModel.ts`. A bump of the host branch that touches
  them needs this patch rebased onto the new host diff (it is the exact `git diff` of branch `rret/face-carry-2` to
  `rret/face-retention` of the Element development tree, `rret/face-carry-2` being the tag plus entries 1-14).
- **The kit half (D14: each changed kit file is listed here).** The kit is built in the image's `rc-kit` stage from `kits/rocketchat/`;
  on top of the provenance commit these files changed (section "Changes on top of the provenance commit (room_retention M4, decision
  D14)" of `kits/rocketchat/PROVENANCE`): `src/bridge-types.ts` (the optional `expired` and `retention` fields of `ViewMessage`),
  `src/adapter/map.ts` (`retentionLine`, the type in `NO_MESSAGE_EVENT_TYPES`, no Report for it), `src/adapter/source.ts` (a message
  with `expired` is removed like a redacted one; a stub for an unknown id is skipped), `src/adapter/fixture-bridge.ts` (test helpers),
  `src/entry.ts` (registers the retention system-message type), new `src/retention-type.ts` (the system-message type
  `room_retention_changed`), `test/capabilities.test.ts`, `test/adapter.test.ts`, new `test/retention-type.test.ts`,
  `CAPABILITIES.md`, `PROVENANCE` and `MANIFEST.sha256`.
- **Why (2026-11-18):** entry 13 acts on Element's own views and entry 14 hands the kit Element's view models through the bridge, so
  the face needs its own entry point to the setting, its own expiry (the kit never drops a message that is merely absent) and its own
  notice line; neither entry alone reaches them.
- **Marker:** the i18n key `face_notice_set` in the built `i18n/en_EN.json` (a row of `markers.tsv`). It is unique to this patch: no
  other entry adds that key, and entry 13's notice text ("set messages in this room to disappear after %(duration)s.") is why the
  text is not used. **Stock and entries 1-14:** 0 occurrences of `face_notice` in `rret/face-carry-2` (`git grep`); **candidate:** the
  key and its use in `ViewModelBridge.ts` appear only after this patch. Unproven on a built webapp until the Dockerfile's marker loop
  runs in CI.
- **Order:** after entry 14 (entry 16 follows it; was last of the Element Web patches when added). Proved 2026-11-18: `git apply --check --verbose` and `git apply` on the
  tree `rret/face-carry-2` (v1.12.33 plus entries 1-14, development head 7eaa916) succeed, and the resulting `apps/web` equals the
  development branch `rret/face-retention` (head 83f555c). Of its 8 files it shares only `en_EN.json` with entries 1-14 (in a different place); the other source files are entry 14's.
- **Upstream status:** FEATURE, local. Not proposed upstream; it extends our own face (entry 14) and has no upstream counterpart.
- **Retirement:** the deployment drops the Rocket.Chat face (entry 14) or the disappearing-messages feature (entry 13). Remove the
  patch, its `COPY` and `git apply` lines, the `markers.tsv` row and this entry; the kit files above revert with the kit change.
- **Known limits:** the kit keeps a message it removed out of view until a reload, even if the room's lifetime is raised again later.
  The id map of handed-over messages is not pruned during a session.
- **Coverage:** vitest, run by the `patch-tests` stage on every pull request (the file list comes from the patch's `+++ b/` paths):
  the new `ViewModelBridge.roomRetention.test.ts` (14 tests) and added cases in `RoomSummaryCardView.test.tsx` (3) and
  `RoomSummaryCardViewModel.test.ts` (1). The kit tests, `kits/rocketchat/test/adapter.test.ts` and
  `test/retention-type.test.ts`, are run by no CI job; run them by hand with `node --test kits/rocketchat/test/*.test.ts`.
  **Coverage (rule 2):** no Playwright leg for this entry; a browser leg belongs to the dev deploy of the face (track room_retention).
- **Ported to v1.12.38 (2026-12-18).** Ported `RoomSummaryCardViewModel.ts` (lazy `ExportDialog`),
  `ViewModelBridge.roomRetention.test.ts` (`roomListStore` mock), and `en_EN.json` context.

### 16. `room-retention-indicator.patch` - FEATURE, local (our own feature, not an upstream defect; carry until upstream ships an equivalent)

- **What:** a room whose messages are cleaned up automatically says so, in Element and in the Rocket.Chat face (owner's ruling
  2026-11-24). "Cleaned up automatically" means: the config key `io.inblock.room_retention` of entry 13 is set and the room's
  `m.room.retention` (state key `""`) has a positive integer `max_lifetime` (meeting rooms that aqua-meet creates get 14 days).
  The period is named with entry 13's `labelForLifetime`: a configured choice's label ("2 weeks"), any other value as the picker
  shows it ("Custom (2m)"). 14 files, all under `apps/web` and `packages/shared-components`:
  1. **Room list (Element).** A clock (Compound `TimeIcon`, 16 px, `--cpd-color-icon-secondary`) right before the room name,
     `role="img"` with the accessible label and tooltip "Messages are deleted after 2 weeks" (`room_retention|indicator_list`).
     The row is a button with its own `aria-label`, which hides its content from assistive technology, so the row names the
     clock in `aria-describedby`. The name keeps its own truncating element and full-name `title`. The view model
     (`RoomListItemViewModel.ts`) sets the new optional snapshot field `retentionLabel` and listens to the room's
     `RoomStateEvent.Events` (only `m.room.retention`, state key `""`) and `RoomEvent.CurrentStateUpdated`, so the clock appears,
     changes and goes live. The view (`RoomListItemView.tsx`, `RoomListItemContent.tsx`, `RoomListItemView.module.css` in
     shared-components) draws nothing without the field. The preview item of a room the user has not joined
     (`PreviewRoomListItemViewModel.ts`) has no room state and stays without a clock (the field is optional).
  2. **Room header (Element).** Under the room name a line in `--cpd-color-text-secondary`, visible without hovering: the clock
     (decorative, `aria-hidden`) and "Messages here are deleted after 2 weeks" (`room_retention|indicator_header`), truncating
     on one line (`mx_RoomHeader_retention` in `_RoomHeader.pcss`). The header's name button names the line in
     `aria-describedby`. A new hook `hooks/room/useRoomRetentionIndicator.ts` reads it through `useRoomState`, so it follows
     the room state live.
  3. **Rocket.Chat face, host side.** `ViewRoom` gains the optional `retention` (`ViewRoomRetention`: `maxLifetimeMs`,
     `period`, `listLabel`, `headerText`, Element's own translated texts) in `client-views/types.ts`; `ViewModelBridge.syncRooms`
     sets it from the room state and a per-room watcher next to `watchNotificationLevel` (`watchRetentionPolicy`) re-reads the
     list on a retention change, so the kit gets a `rooms` change. New helper module `utils/RoomRetentionIndicator.ts` holds the
     shared rules (entry 13's `RoomRetention.ts` is not changed).
- **Gating:** with `io.inblock.room_retention` absent there is no clock, no header line, no `ViewRoom.retention`, and no listener
  for retention events is added; with the key set, a room without a positive integer `max_lifetime` (no event, Off written as
  `{"min_lifetime": 0}`, another state key) renders the same DOM as stock. The face part runs only under the two gates of entry 14.
- **The kit half (D14 rule: each changed kit file is listed in `kits/rocketchat/PROVENANCE`, section "room retention
  indicator").** `src/bridge-types.ts` mirrors `ViewRoom.retention`; `src/retention-indicator.ts` (new, pure) carries it as
  `retentionIndicator` on the room and subscription documents (`src/adapter/map.ts`; not Rocket.Chat's own `retention`, which
  is its pruning policy); `src/adapter/source.ts` makes a change of it a later subscription update (Rocket.Chat's sidebar row
  re-renders only for a newer `_updatedAt`); two swaps in `webpack.config.js` wrap Rocket.Chat's files without editing them:
  `src/sidebar-item-retention.tsx` (wraps `SidebarItemTemplateWithData`: a clock `[data-kit-retention-clock]` after the room
  type icon, right before the name, `role="img"`, `aria-label` and `title` = the list text, which Rocket.Chat's tooltip
  provider shows; the row link's `aria-describedby` names it) and `src/room-title-retention.tsx` (wraps the header's
  `RoomTitle`: a clock and the header text `[data-kit-retention-text]` right after the title, colour `hint`, at most half the
  header row, a long title truncates first). `CAPABILITIES.md` rows `retention-indicator-list` and `retention-indicator-header`,
  `test/retention-indicator.test.ts` (new), `test/capabilities.test.ts`, `PROVENANCE`, `MANIFEST.sha256`.
- **Why (2026-11-24, owner's ruling):** a member must see, without opening Room Settings, that a room's messages are deleted
  after a period; entries 13 and 15 show the setting only in the settings tab, the Room Information card and the notice line.
- **Provenance:** authored on a tree of `v1.12.35` with entries 1-15 applied in the Dockerfile's order (`git apply`, no
  `--3way`) and committed; the patch is the `git diff` of that commit to the change (no fork branch). Not an upstream PR.
- **Marker:** `Messages here are deleted after` in the built `i18n/en_EN.json` (the header string). **Stock and entries 1-15:**
  0 occurrences (`git grep -F` over the tag commit `7001d81efc` and over the tree with entries 1-15 applied); **candidate:**
  the patch adds it as `room_retention|indicator_header`. Unproven on a built webapp until the Dockerfile's marker loop runs in CI.
- **Order:** after entry 15 (entry 17 follows it; was last of the Element Web patches when added). Proved 2026-11-24: on a fresh clone of `v1.12.35` the 16 Element Web
  patches apply in the Dockerfile's order with `git apply`, and the resulting tree (git tree `c01cab3f52`) is the authoring tree. Of its 14 files it shares `ViewModelBridge.ts` and `types.ts` with
  entries 14 and 15 and `en_EN.json` with entries 1, 3-8, 11, 13-15 (its hunk sits between entry 15's `face_notice_set` and entry
  13's `legend`, so a rebase of entry 13 or 15 that touches the `room_retention` keys needs this hunk's context ported); the
  shared-components files and `RoomListItemViewModel.ts`, `RoomHeader.tsx` and `_RoomHeader.pcss` are changed by no other entry.
- **Upstream status:** FEATURE, local. Not proposed upstream; it builds on entries 13-15, which have no upstream counterpart.
- **Retirement:** the deployment drops disappearing messages (entry 13) or upstream ships an equivalent indicator. Remove the
  patch, its `COPY` and `git apply` lines, the `markers.tsv` row, this entry and the kit files listed above.
- **Known limits:** the period label of a value outside the configured choices reads "Custom (2m)", as in the picker and in the
  timeline notice of entry 13. The clock's computed description is checked in a real browser only (EW-RR3): happy-dom's
  accessibility computation does not derive a description from an `svg`'s `aria-label`, so the unit test checks the
  `aria-describedby` link and the label instead. Not seen in a browser before the dev deploy: the Element face (the
  Rocket.Chat face was seen once on a local kit build with the fixture bridge).
- **Coverage:** vitest, run by the `patch-tests` stage on every pull request (the file list comes from the patch's `+++ b/`
  paths): `viewmodels/room-list/RoomListItemViewModel.retentionIndicator.test.tsx` (10: the view-model field set, changed and
  cleared live, nothing without the key, listeners removed on dispose, and the shared room list item view rendered with the
  real view model), `components/views/rooms/RoomHeader/RoomHeader.retentionIndicator.test.tsx` (5: absent without the key or
  a policy, shown with its description, live on, changed and off) and `client-views/ViewModelBridge.retentionIndicator.test.ts`
  (5: `ViewRoom.retention` set, refreshed with a `rooms` change, removed, ignored for other events, unwatched on dispose), all
  under `apps/web/src/`, none edits a stock test file. Kit: `kits/rocketchat/test/retention-indicator.test.ts`, run by hand with
  `node --test kits/rocketchat/test/*.test.ts` (no CI job runs the kit tests). **Coverage (rule 2):** Playwright leg in siwx-oidc,
  `e2e/element/ew-retention-indicator.spec.mjs` (EW-RR3: both faces, on, off, and a room without the setting), skipped without
  `EW_RET_USER_DIR`; not run before the dev deploy.
- **Ported to v1.12.38 (2026-12-18).** Merged `RoomListItemContent.tsx` and `RoomListItemView.tsx` with upstream's
  on-demand hover menu and `#36078` primary room-name color; migrated tests to `roomListStore` and added
  `setupLeakDetection.ts` teardown.

### 17. `calls-open-in-aqua-meet.patch` - FEATURE, local (owner's ruling 2026-12-08, not an upstream defect; carry while aqua-meet is where calls from Element open)

- **What:** a per-user setting "Calls open in" and, with it on "aqua-meet", one intercept that sends a call click to the
  aqua-meet portal instead of starting Element's call. 12 files, 1319 lines added and 2 changed, all under `apps/web/src`:
  1. **The intercept** (`stores/RoomViewStore.tsx`, 10 lines with its import, at the top of `viewRoom`). Every place that starts or joins an
     Element call ends in `ViewRoom` with `view_call: true`: the room header's call button (`placeCall`), the header Join
     (same click handlers), the incoming call toast's Join and Expand (`IncomingCallToast`), and the timeline call tile's
     Join (`CallEvent`). `viewRoom` asks `openCallInAquaMeet(room)` first; when it answers true the payload goes on with
     `view_call: false`, so Element neither creates nor starts a call, stays on the room's timeline, and the toast still
     dismisses (it listens to the original action).
  2. **`utils/AquaMeetCall.ts` (new).** `wouldOpenCallInAquaMeet(room)` is the one pure question "does this click go to aqua-meet?":
     false, touching nothing, when the config key is absent (`utils/AquaMeetConfig.ts`), when the setting is not "aqua-meet", for a
     room Element does not know, in a video room (`isVideoRoom`: the room's main view is the call, so it keeps Element's call), or
     when this device already runs the room's Element call (a call object that is `presented` or connected: its maximise and
     minimise clicks stay Element's). `openCallInAquaMeet(room)` asks it and then opens the window. Neither looks at encryption or at
     the room's server: in an unencrypted room or a room of another server the click opens aqua-meet, which refuses there (wanted,
     PLAN-MVP section 4). The window: ONE window named `aqua-meet-call`, address `<aqua-meet origin>/r/<room id>#from=element&t=<time>`
     (the portal's entry: microphone on, camera off, chat closed; the flag is in the FRAGMENT). The handle is kept, and the window
     KEEPS its link back to the Element tab (`opener` is not cut; see the trade-off below). Element knows the room it last sent the window to,
     not where the window is now, and cannot read its address, so EVERY click assigns the room's address again with a changed `t`:
     a window that is on that page takes a fragment-only change without a reload (the call goes on, no second presence; the
     portal's router ignores such a change, `isFromElementNudge`), and a window that has gone to another page (the portal's "My
     meetings") loads the room's call. A `window.open` with the same name and address would reload the portal. A click on another
     room points the same window at that room; a closed window is opened again. After a reload of Element the handle is gone:
     `window.open("", "aqua-meet-call")` returns the window of that name without navigating it (only because its link back is kept),
     a blank (readable) one is new, one that holds the portal throws on `location.href`, and the room it shows is read from `sessionStorage`
     (`io.inblock.aqua_meet_call_room`); with no note the window is pointed at the room (one reload). A blocked window (no user
     activation, a pop-up blocker refusing the blank window and then the address) shows an error dialog (`voip|aqua_meet_blocked_*`)
     and does not start Element's call. Element Desktop denies every `window.open` and opens an address in the system browser, so
     both calls return null there: the click opens a browser tab (no handle, a tab per click) but is reported as blocked and the dialog
     shows (out of scope: Element Desktop polish, N4).
  3. **`utils/AquaMeetConfig.ts` (new, pure).** `io.inblock.aqua_meet.url` to its origin (http or https only, else the hook is
     off); the setting name `InBlock.callsOpenIn`, its values `aqua-meet` and `element-call`.
  4. **The setting** (`settings/Settings.tsx`): `InBlock.callsOpenIn`, levels device, account and config (`LEVELS_ACCOUNT_SETTINGS`;
     the dialog writes the account level, so it is per user and follows the account to every device), default `element-call`.
     **The row** (`components/views/settings/CallsOpenInSection.tsx`, new, one element added to `VoiceUserSettingsTab.tsx`,
     the tab of the other call settings): a section "Calls" with a select labelled "Calls open in" (options "aqua-meet",
     "Element call") and one line of help. It renders nothing without the config key. The intercept reads the setting at each
     click, so a change is effective at the next click with no reload of Element.
  5. **The Rocket.Chat face** (`client-views/ClientViewGate.tsx`, 9 lines; the file is entry 14's): the dispatcher broadcasts the
     original payload, so `needsStockUi` saw `view_call: true` and handed the room to stock Element although the click went to
     aqua-meet. It now asks `wouldOpenCallInAquaMeet` for the room (`MatrixClientPeg.get()?.getRoom`), the same question
     `viewRoom` asks, and the face stays. Every other hand-over (video rooms, an answered legacy call, a clicked notification) is
     unchanged.
  6. **Strings** (`en_EN.json`): `settings|voip|calls_*` (5) and `voip|aqua_meet_blocked_*` (2), sorted as `pnpm i18n:sort` writes them.
- **Gating:** see the paragraph "Entry 17 is gated by" above. Without the key, no code path of this entry changes anything:
  `openCallInAquaMeet` returns before it reads the setting, and the tab renders no row. Stock `RoomViewStore.test.ts` (44) and
  `VoiceUserSettingsTab.test.tsx` (6) pass unchanged.
- **Why (2026-12-04 and 2026-12-08, owner's rulings):** a call started in Element opens in aqua-meet, where a shared screen or a
  person can be put in its own window; "a setting where I can set aqua-meet or matrix call when clicking the join button. So we
  have easy fall back in case aqua-meet is not working as expected" (2026-12-04), "Include, setting starts on Element call"
  (2026-12-08, decision D3 of lane MW). The call inside Element is the fallback and is not developed further. Evidence for one
  intercept: aqua-meet `docs/superpowers/plans/multi-window/research-element-call-window.md` section F1, re-read in this tree
  (the entry points above all dispatch `ViewRoom` with `view_call: true`; `RoomViewStore.viewRoom` is the one place that turns it
  into `ElementCall.create` and `call.start`).
- **Provenance:** authored on a tree of `v1.12.35` with entries 1-16 applied in the Dockerfile's order (`git apply`, no
  `--3way`); the patch is the `git diff` of the tree to the change (no fork branch). Not an upstream PR. The portal half (the address
  `/r/<room>?from=element` and a ring in direct messages) is in the aqua-meet repository, `portal/src/from-element.ts` and
  `portal/src/widget.ts`.
- **Marker:** `Calls open in` in the built `i18n/en_EN.json` (`settings|voip|calls_open_in`). **Stock and entries 1-16:**
  0 occurrences (`git grep -F` over the tag commit `7001d81efc` and over the tree with entries 1-16 applied); **candidate:**
  the patch adds it. Unproven on a built webapp until the Dockerfile's marker loop runs in CI.
- **Order:** after entry 16, last of the Element Web patches. Proved 2026-12-08: on a fresh clone of `v1.12.35` the 17 Element Web
  patches apply in the Dockerfile's order with `git apply`, and the resulting tree (git tree `fd2e6fa21b`) is the authoring tree.
  Re-proved for the 2026-12-09 regeneration (opener kept, issue 107; doc comment reworded after review, no code line changed): the
  patch applies with `git apply --check` on the tree of `v1.12.35` + entries 1-16 and gives the authoring tree (git tree `d8341634c5`).
  It shares `RoomViewStore.tsx` and `settings/Settings.tsx` with entry 14 (other places) and `en_EN.json` with entries 1, 3-8, 11, 13-16
  (its two groups, `settings|voip` and `voip`, are changed by no other entry, so a rebase of one of them needs only a context port).
  `VoiceUserSettingsTab.tsx` and the new files are changed by no other entry.
- **Upstream status:** FEATURE, local. Not proposed upstream: the module API has no hook that intercepts call placement
  (research note F1), and a call surface that is another web app is deployment policy.
- **Retirement:** aqua-meet stops being where calls from Element open, or the module API gains a call-placement hook
  and the intercept can move out of the source. Remove the patch, its `COPY` and `git apply` lines, the `markers.tsv` row,
  this entry, the README lines and `io.inblock.aqua_meet` from the deployments' `config.json`; an account's stored
  `InBlock.callsOpenIn` is then ignored by stock Element.
- **Trade-off, the link back to the Element tab (2026-12-09, issue 107; reverses the "opener" review fix of PR 106).** PR 106 cut
  `window.opener` on the aqua-meet window so that no page in it could reach the Element tab. In a real Chromium that cut made the
  second click do nothing: once the portal is open in the window it is cross-origin, and a cross-origin window whose opener was
  cut refuses Element's `win.location.href = ...` with a SecurityError (so no fragment change, no `hashchange`, no window
  brought forward), and `window.open(url, "aqua-meet-call")` no longer finds the window by name, so a second window opens. With
  the link kept, the assignment is allowed, `hashchange` fires on the same page and the window comes forward. The price: any
  page loaded in the aqua-meet window (the portal, the issuer's sign-in page on its own origin, and whatever a script injection on
  either would run) can send the Element tab to another address (`opener.location = ...`); post messages to the Element tab and,
  through `opener.frames`, to the frames inside it (widgets, the built-in call); and read how many frames the Element tab has and
  whether it is closed. It cannot read the Element tab's page or storage and cannot close it. Accepted by the lane head
  (2026-12-09) because the window's address comes only from the server's Element config (`io.inblock.aqua_meet.url`), the room id
  is percent-encoded into one path segment, and the pages in that window are ours and sign in to the same account; and without
  the link the browser does not let Element reach the window a second time. Re-read this if: the portal ever opens a third-party
  page in that window without leaving it (it does not); Element's host, the portal or the issuer's sign-in page ever sends
  `Cross-Origin-Opener-Policy: same-origin` (the browser cuts the link again and the second click opens a second window); or the
  portal's room path stops being `/r/` + `encodeURIComponent(roomId)` byte for byte (the fragment-only second click holds only
  while it is). Proved in a real Chromium (lane MW probes `mw-2nd-click`); the
  unit tests use a fake window that refuses what Chromium refuses.
- **Known limits (the first four are the owner's: PLAN-MVP section 4, backlog):** Element keeps offering "Join" for a call the
  person is in through aqua-meet; "in call" is not shown for it; Element Desktop opens a browser tab per click and keeps no handle,
  so every click there is a new tab; Firefox and Safari may ignore `focus()`. The portal's own one-window lock (aqua-meet issue 26)
  is out. A window that stays on the room's page after the person left the call there (the portal's "left" screen with Rejoin) is only
  brought forward: the fragment change does not rejoin. The window is brought forward, not asserted in a headless browser. A voice-only call starts in aqua-meet with the camera off like every other: the portal has no
  voice mode.
- **Coverage:** vitest, run by the `patch-tests` stage on every pull request (the file list comes from the patch's `+++ b/` paths),
  59 tests, none edits a stock test file: `utils/AquaMeetCall.test.ts` (35: the config parser, the address with its fragment flag,
  the window handle across first click, second click, another room, a closed window, a reload of Element, a blocked window, the
  link back to the Element tab kept on a window opened or found, a second click that re-assigns the same page with a changed
  fragment only (also within one millisecond), all of it in a fake window that refuses what Chromium refuses (an address change
  once the opener was cut and the portal is open; no lookup by name of a window whose opener was cut), and the decision: starting value, config absent, video room, running call, unencrypted or foreign room,
  flipping the setting at each click, `wouldOpenCallInAquaMeet` opening nothing), `stores/RoomViewStore.aquaMeet.test.ts` (14: the
  real store with the dispatcher: no `ElementCall.create` and the room stays on the timeline, two more clicks only focus and
  change the fragment, a second click from each entry point's payload (placeCall, ring toast with video or voice, the call event
  tile) in the same window with no error and no second window, no aqua-meet window on a second click with Element call or in a
  video room, Element call, no config key, a video room, a running call, a plain room view, the setting flipped between
  clicks), `client-views/ClientViewGate.aquaMeet.test.ts` (5: a call click that opens aqua-meet leaves the face where it is; Element
  call, no config key, a video room, a running call, an unknown room and the other hand-overs are unchanged),
  `components/views/settings/tabs/user/VoiceUserSettingsTab.aquaMeet.test.tsx` (5: row absent without the key and with an unusable
  address, shown and starting on "Element call", the choice written at the account level, the stored value shown). Written red
  first for the PR 106 review fixes (opener, fragment, face), and again for the second-click fix (issue 107: the second click
  and the lookup by name were red in the Chromium-like fake window while the opener was cut). **Coverage (rule 2):** Playwright leg in siwx-oidc,
  `e2e/element/ew-calls-open-in-aqua-meet.spec.mjs` (EW-AM1, `@ew-p17`: the setting and its starting value, one window with the right
  address (`#from=element&t=<time>`), name (the link back to Element is kept), a second click without a new window, a second
  request or a reload and with only the fragment changed, a window that left the room's page loading the call again, Element call
  again, a video room; the aqua-meet origin is answered with a stub), skipped without `EW_AM_USER_DIR`; not run before the dev
  deploy. Not covered by either: the window coming to the front, and the ring toast and timeline tile as clicks (they end in the
  same handler; the store tests drive it).
- **Ported to v1.12.38 (2026-12-18).** Clean apply; refreshed hunk offsets in `RoomViewStore.tsx`, `Settings.tsx`, and
  `en_EN.json` (no semantic changes).

### 18. `0180-bt-audio-output.patch` - UPSTREAM DEFECT, our own fix (deliberately not filed; carry until upstream fixes it)

The first of two entries that are not patches to Element Web: the file is
[`patches/element-call/0180-bt-audio-output.patch`](../element-call/0180-bt-audio-output.patch)
and it applies to **Element Call v0.30.2**
(`5e2d40a049bddac1533fe11dfc927c3b1443e65c`, `element-hq/element-call`). Up to v0.26.1 it was copied byte for
byte from the Element Call patch registry of the aqua-meet repository, where it is row `0180`.
At v0.28.2 (2026-11-20) it differs from that row in two places, both ours: the factory hook moved into the SDK
(below), and `src/state/audioOutputGuard.ts` takes `Pick<SelectedAudioOutputDevice, "id">` instead of the whole
device type (the guard only ever read the id). Its other files are aqua-meet's byte for byte (`MediaDevices.ts`
with line offsets only). aqua-meet's own copy stays at v0.26.1 until it moves its tag.

- **What:** Calls stay audible with Bluetooth headsets. Opening a headset's microphone
  switches it from stereo to hands-free mode, which can retire the output the call plays on.
  The patch touches media output routing only (no MatrixRTC, membership, E2EE or key code).
  1. `state/MediaDevices.ts`: on Windows (Chrome, Edge) with no output chosen, a headset
     whose microphone is in use plays on its **Hands-Free** output (`headsetOutputId`: the
     output with the microphone's name, via the `communications` pseudo device when it points
     there). No change when the default already plays there (Windows 11), for a built-in or
     USB microphone, or off Windows; an explicit choice wins. Upstream's `selectDevice$` is
     untouched.
  2. New `state/audioOutputGuard.ts`, attached in `sdk/src/media-backend/livekit/ConnectionFactory.ts`
     (`LivekitConnectionFactory`, where Element Call builds its LiveKit rooms since 0.28) to every room it
     builds, **unconditionally** (see "Attachment since v0.28.2" below): it holds the remote audio on Element Call's
     chosen output; tries a failed switch once more after 1.5 s while the output is listed,
     then falls back to the browser default, as it does when the output is no longer listed;
     follows the choice only while the room is connected; 1.5 s after a device change, a
     microphone change or the microphone opening (`SETTLE_MS`), puts every remote audio
     element back on that output, assigns its stream again and plays it (on Safari only while
     the microphone is open, otherwise it only resumes a paused element); and reports autoplay
     blocks as `soundBlocked$` with `turnSoundOn()` (`room.startAudio()`). The "sound blocked"
     notice that shows `soundBlocked$` is a separate aqua-meet patch (`0181`) and is **not**
     carried here, so in this image the state is reported and nothing displays it.
  3. Tests the patch adds or changes: `audioOutputGuard.test.ts` (11 tests, including a real
     LiveKit `Room` under a Firefox user agent: pinned without the guard, held with it),
     `headsetOutput.test.ts` (7), and, at v0.28.2, one case in the SDK's `ConnectionFactory.test.ts` (a real room and
     the real guard: the guard follows `audioOutputDeviceId$` once the room has connected and stops following it after
     a disconnect). Up to v0.26.1 the third item was a `localParticipant` on the mock room of
     `ECConnectionFactory.test.ts`; the SDK's factory test builds real rooms and needs no stub.
  The patch adds three files with the header "Copyright 2026 Aqua Meet contributors" and
  "SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Element-Commercial".
- **Attachment since v0.28.2 (orchestrator ruling, 2026-11-20, recorded in STATE; the owner can overturn it).** Up to
  v0.26.1 the guard was attached "not when the host controls the devices", read from `controlledAudioDevices`. Element
  Call 0.28 moved the connection factory into the SDK (`sdk/`), which has no such flag: `CallViewModel` feeds the chosen
  output to the client with `setAudioOutputDeviceId` only `if (!options.controlledAudioDevices)`, and the factory receives
  it as `audioOutputDeviceId$`. The patch therefore attaches the guard to every room the factory builds, handing it that
  behavior (mapped to `{ id }`, deduplicated), and keeps the gate by what the behavior carries. **Why that is equivalent for
  the hosts that run this code:** in our image the Element Call widget is hosted by Element Web only, and Element Web never
  sets `controlledAudioDevices` (no occurrence in its source at v1.12.38); native hosts (Element X) do not load this image's
  `widgets/element-call/`. **One caveat, measured in the code, not an equivalence:** Element Call's own default is
  `controlledAudioDevices = true` for a widget on a non-desktop user agent (`UrlConfiguration.ts`,
  `configurationForIntent`), unless the URL says otherwise, so a phone browser that opens Element Web's call takes the
  controlled path too. There the id is never fed, `held` stays undefined, and the guard never switches an output (`hold()`
  returns at once); what still runs is its replay of the remote audio elements 1.5 s after a device change, a microphone
  change or the microphone opening, and its autoplay-block reporting. Before the SDK these hosts had no guard at all.
  **Layering exception:** the factory imports the guard from `src/state/audioOutputGuard.ts`
  (`../../../../src/state/audioOutputGuard.ts`), the second place the SDK reaches into `src/` (upstream's direction is
  `src` to `sdk`, `sdk/SdkArchitecture.md`; entry 19 has the first). Moving the guard into `sdk/` would drop the exception
  but also move a file aqua-meet's row `0181` imports from `src/state/`; revisit when aqua-meet moves its tag.
- **How it reaches the image:** Element Web v1.12.38 does not build Element Call.
  `apps/web/webpack.config.ts` (line 720) copies `dist/**` of the installed npm package
  `@element-hq/element-call-embedded` (0.30.2 since v1.12.38, `apps/web/package.json` line 122) into
  `apps/web/webapp/widgets/element-call/`, so a patch to Element Web's source cannot reach
  it. `dockerfiles/Dockerfile.element` therefore has a stage `element-call` (on the base image
  of `deps`, by digest) that shallow-clones Element Call at `ELEMENT_CALL_TAG`
  (fails unless HEAD is `ELEMENT_CALL_COMMIT`), applies the patch with `git apply --verbose`
  and builds the way upstream's CI builds the embedded package (`corepack enable`, the
  `packageManager` its `package.json` pins (pnpm 11.21.0), `pnpm install --frozen-lockfile
  --ignore-pnpmfile`, `VITE_APP_VERSION=embedded-v0.30.2-aqua.0180.0190 pnpm run
  build:embedded:production`). Stage `deps` copies that `dist/` in and replaces the package's
  `dist/` with it, in the real directory of the package as resolved from `apps/web`, which is
  how `getPackageRoot` in the webpack config finds it (pnpm's store layout, resolved, not
  hard-coded); the directory is removed and recreated, never
  overwritten in place, because pnpm hard-links package files from its store. The webpack
  step is not edited: it copies what it finds, as before. The replacement fails the build
  when the installed package's version is not `ELEMENT_CALL_STOCK_VERSION` (0.30.2).
  **We serve v0.30.2 plus the patches where Element Web ships stock 0.30.2** (since v1.12.38;
  v1.12.34-v1.12.35 shipped 0.28.2, v1.12.33 shipped 0.26.1, v1.12.32 and earlier 0.26.0): the patches are generated against the v0.30.2 tag.
  The embedded `dist/` of 0.28+ has no `config.json` (the embedded vite config turns `publicDir` off, and the npm package's
  `dist/` has none either), so the stage's `test` lines no longer ask for one. Since v0.30.0
  (`element-hq/element-call#4510`), `vite-embedded.config.ts` uses `withoutMatrixCrypto({ withoutStoreWorker: true })`,
  stripping Rust crypto WASM and `IndexedDBWorker` from the embedded bundle (`dist/assets/_without-matrix-crypto-*.js`
  present; 0 `matrix-sdk-crypto-wasm` `.wasm` files in `dist/`).
- **Ported to v0.30.2 (2026-12-18).** Ported onto Element Call `v0.30.2` (`5e2d40a049bd`):
  `sdk/src/media-backend/livekit/ConnectionFactory.ts` (`onCsApiMissing`, `flow: AuthFlow`) and
  `sdk/src/media-backend/livekit/ConnectionFactory.test.ts`; replaced `window as any` in
  `src/state/audioOutputGuard.ts` with a typed intersection. Re-verified `livekit-client@2.23.0`
  `Room.ts:2379-2442` still pins output on device change, so the retirement condition is not met.
- **Base delta (v0.26.1 to v0.28.2, upstream's own changes, not ours):** two minor releases. The large one is the SDK
  extraction: Element Call's `src/state/CallViewModel/remoteMembers/` (connection, factory, manager), the publisher, the
  local member and the key provider moved into `sdk/` (`@element-hq/matrixrtc-sdk`, aliased to `./sdk/index.ts` by the
  build; `sdk/SdkMigration.md` in the tag lists what went where), and the app became a consumer of it. It also moves
  matrix-js-sdk to 44.0.0 (`3f05dc4d104a`), whose `MatrixRTCSession` renamed `joinRTCSession` to `join` and
  `leaveRoomSession` to `leave` (relevant to entry 19's tests). v0.28.2's own release note is one fix (an uncaught
  exception in `downloadConfig`, element-call#4419). Serving this image therefore also serves those changes. Rule 4
  treats a bump of the embedded Element Call as a normal part of an Element Web bump; a deploy of this entry needs the
  real-browser user check of a call like any other build.
- **Registry placement (rule 5 asks where a delta that is not a source patch goes):** this
  is a `.patch` file with a build stage that applies it, so it is a numbered entry here
  (rule 1) and `scripts/check-patch-registry.sh` requires the file, this entry, the
  Dockerfile apply step and the root README line to agree (it checks `patches/element-call/`
  as part of this registry's list). It is not a row of "Runtime-stage deltas": the runtime
  stage of the image is unchanged.
- **Why:** with the stock embedded build, a call heard on a Bluetooth headset can go silent
  when the headset's microphone opens (Windows 10: the browser default is the headset's
  Stereo output, and Windows discards what goes there while the hands-free microphone is open)
  or when a device change makes LiveKit re-pin the output to another device (Firefox, where
  the default output is the empty string). Each is a defect of the combination of Windows,
  the browser and the LiveKit client library; upstream Element Call does not handle them.
- **Evidence:**
  - Microsoft, "Bluetooth Classic Audio"
    (<https://learn.microsoft.com/en-us/windows-hardware/drivers/bluetooth/bluetooth-classic-audio>):
    on Windows 10, once an application opens the hands-free microphone, the device switches
    into HFP mode and "any audio streaming to the stereo output is discarded"; applications
    that need the microphone, VoIP among them, "should be configured to use the hands-free
    endpoints". On Windows 11 the endpoints are unified. This is the rule in (1).
  - LiveKit client-sdk-js 2.22.3 and 2.23.0, `Room.selectDefaultDevices`: on every device
    change, when the active output is `""` (the browser default) it re-pins the output to the
    first listed device. That undoes [element-call#4244](https://github.com/element-hq/element-call/pull/4244)
    ("Prefer the browser default audio output when no output has been chosen", merged
    2026-09-16) on Firefox. This is the behaviour the guard in (2) counters, and the unit test
    with a real `Room` under a Firefox user agent reproduces it without the guard.
  - The aqua-meet Element Call patch registry, `patches/element-call/README.md`, row `0180`,
    has the full description and its tests: 18 unit tests (the 11 and 7 above) and the
    aqua-meet call end-to-end specs, 74 passed; one grok second review, 2 findings, both
    confirmed and fixed. A real Bluetooth headset cannot be driven from CI; the unit tests
    model the device lists of a Windows 10 headset.
  - Marker proof: "Marker discrimination record" below (2026-10-20).
- **Upstream status:** UPSTREAM DEFECT, **deliberately not filed**: a product owner decision of
  2026-10-20 ("our own patch, not upstream"). Rule 3 asks an UPSTREAM DEFECT to be filed and
  linked; that step is waived here by that decision, nothing else about the class changes.
  Nothing blocks filing later.
- **Retirement:** upstream Element Call (and the LiveKit client it embeds) no longer pins the
  output on a device change and routes a Windows headset's call audio to its hands-free
  output, or Element Web moves to an embedded Element Call whose own release makes the patch
  obsolete. Check both at every `ELEMENT_WEB_TAG` bump (rule 4): if the new tag installs an
  Element Call newer than v0.30.2, the build fails until the stage is rebased, and the rebase
  is the moment to test whether the patch still applies and is still needed. When the
  patch is dropped and entry 19 is gone too, delete the `element-call` stage, the `deps`
  replacement, `patches/element-call/`, the rows of `markers.tsv`, the grammar line for
  `widgets/element-call/assets/index-*.js` in the two marker scripts, and the entries'
  README and NOTICE lines, and let Element Web's own `dist/` through again. While entry 19
  stays, only this patch's `COPY` and `git apply` lines, its file, its marker row and its
  README and NOTICE lines go.
- **Coverage (rule 2):** none in this repository's CI beyond the marker, and plainly so. The
  unit tests belong to the patched Element Call tree, and the `Element patch unit tests`
  job runs Element Web's tree, not Element Call's; they run in the aqua-meet repository
  against the v0.26.1 form of this patch file. On the v0.28.2 form they were run once locally on 2026-11-20
  (a clone of the tag with both patches applied, `pnpm exec vitest run --project unit`): `audioOutputGuard.test.ts` 11,
  `headsetOutput.test.ts` 7 and the SDK `ConnectionFactory.test.ts` 7 (6 upstream, 1 ours), all green, together with
  entry 19's files (136 tests in the eight files, 0 failed), and `tsc --noEmit` of that tree. Re-run locally on the
  v0.30.2 form on 2026-12-18 (a clone of `v0.30.2` with 18 and 19 applied): all eight patch test files pass (149 tests
  across entries 18 and 19, 0 failed) and `tsc --noEmit` exits with 0 errors. There is no leg in the siwx-oidc Element suite
  (`e2e/element/`) either. What this repository proves is that the patch applied and its
  code reached the served bundle: the build fails on a missing marker
  (`[aqua-meet audio output]`, the guard's logger name, a row of `markers.tsv` in
  `widgets/element-call/assets/index-*.js`), and
  `scripts/element-patch-markers.sh <element_url>` runs it against a deployment.
  A follow-up that would close the gap is a second test stage that runs the three test
  files on the Element Call tree of the `element-call` stage; it is not part of this entry.
- **Source offer:** Element Call is AGPL-3.0-only OR LicenseRef-Element-Commercial and the
  image conveys our modified build of it to every browser that loads it. This repository,
  with `patches/element-call/0180-bt-audio-output.patch` and the pinned tag and commit in
  `dockerfiles/Dockerfile.element`, is the corresponding source of the modification; it is
  public.

### 19. `0190-media-key-recovery.patch` - UPSTREAM DEFECT (element-hq/element-call#4127 open; fix upstream, carry until it ships)

The second entry that is not a patch to Element Web: the file is
[`patches/element-call/0190-media-key-recovery.patch`](../element-call/0190-media-key-recovery.patch)
(a `git format-patch` of one commit) and it applies to **Element Call v0.30.2**
(`5e2d40a049bddac1533fe11dfc927c3b1443e65c`) **with entry 18 applied first**: it is generated on
top of the tree that 0180 produces. It changes no file that 0180 changes. Up to v0.26.1 the same file was carried
by the Element Call build of the aqua-meet repository (row `0190` of its Element Call patch
registry); the v0.28.2 and v0.30.2 forms differ from that row in the places named under "Ported to v0.28.2" and
"Ported to v0.30.2" below, and aqua-meet's own copy stays at v0.26.1 until it moves its tag.

- **What:** A call recovers when a media E2EE key is lost. Inside Element Call only; nothing in
  matrix-js-sdk or LiveKit changes. Nothing in `src/e2ee/matrixKeyProvider.ts` changes either.
  1. New `src/e2ee/keyRecovery.ts`, `wrapKeySend`: wraps the widget client's
     `encryptAndSendToDevice` once per client. Only the call-key event type is touched. The first
     attempt is the stock call and its outcome reaches the caller at once (js-sdk holds its key
     distribution and rotation on that promise). In the background a rejected send is retried
     after 2 s and again after 10 s, and a successful one is sent again after 5 s and after 15 s
     (for up to 8 target devices; a larger call keeps the plain single send). Only the latest key
     of the current join is retried or repeated: a newer key drops the pending copies of an older
     one. Every other to-device event type passes through unchanged.
  2. The same module, `SessionGate`: follows whether our own MatrixRTC session is joined (its
     `JoinStateChanged` event; never `client.clientRunning`, which the embedded client leaves
     false). Every join and leave starts a new generation and drops all pending sends, timers and
     episodes of the one before, so nothing of an earlier join runs after a hang up or overwrites
     the key of an in-page rejoin. A join reported while already joined is a new join too (after a
     fatal `MembershipManager` error the session reports no leave, and the Reconnect reports a
     second join), and pending work runs only while the session itself says it is joined.
  3. The same module, `KeyRecoveryWatchdog`: starts on the first decryption error of a remote
     participant. If no new key for that participant arrives within 8 s, `refreshOwnMembership`
     re-sends our own call membership state event with a fresh `created_ts`, which every peer
     treats as a new joiner and answers by sending its key again. At most 2 actions per episode,
     15 s apart, and 6 per call. A new key is one whose (index, key bytes) pair was not installed
     for that participant before (indexes wrap at 256; only a fingerprint of the bytes is kept, at
     most 256 pairs per participant). An episode ends on such a key, when the participant leaves or the LiveKit
     connection it was seen on closes, and 60 s after its last action. The refresh runs only while
     the session is joined (checked again right before the event is sent), in a call of at most 8
     members (each refresh makes every peer rotate its key), and when our own membership state
     event (looked up by its state key, as `MembershipManager` writes it) has content. A round in
     which it cannot run, such as sticky event mode, is logged and not counted.
  4. Wiring: `installKeyRecovery(client, roomId)` in `widget.ts` (once per client),
     `bindKeyRecoverySession` in `room/useLoadGroupCall.ts` (the call's session: join state and
     received keys), and the encryption error, participant-gone and connection-closed events in
     the LiveKit connection: `remoteMembers/Connection.ts` up to v0.26.1, `sdk/src/media-backend/livekit/Connection.ts`
     since 0.28 (see "Ported to v0.28.2" below).
  5. Tests the patch adds or changes: `keyRecovery.test.ts` (81 tests) and `keyRecoveryWiring.test.ts`
     (8; the real `RoomWidgetClient` with a mocked widget API and the real `MatrixRTCSession`),
     `room/useLoadGroupCall.test.tsx` (2) and added cases in the connection's `Connection.test.ts` and
     `widget.test.ts`; the five files together were 110 tests, all passing on the patched tree
     (v0.26.1, 18 and 19). On v0.28.2 the same five files (SDK `Connection.test.ts` is 16 tests with the five added
     cases, `widget.test.ts` 4) were green with 18 and 19 applied. On v0.30.2 four new tests were added for dual
     key-event handling (`keyRecovery.test.ts` 84, `keyRecoveryWiring.test.ts` 9); all eight patch test files across
     entries 18 and 19 pass (149 tests).
  The patch adds four files with the header "Copyright 2026 Aqua Meet contributors" and
  "SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Element-Commercial".
- **Ported to v0.28.2 (2026-11-20, orchestrator ruling recorded in STATE; the owner can overturn it).** Seven of the nine
  files apply unchanged (`keyRecovery.ts`, its two test files, `useLoadGroupCall.ts` and its test, `widget.ts`,
  `widget.test.ts`). **The connection hook moved into the SDK:** `src/state/CallViewModel/remoteMembers/Connection.ts` is
  `sdk/src/media-backend/livekit/Connection.ts` since 0.28, and the five added test cases are in its `Connection.test.ts`
  (they build the connection through the SDK's `connectionOpts()`). The hook is the same four edits at the same places:
  `onParticipantDisconnected`, `onEncryptionError` (remote participants only), a `RoomEvent.Disconnected` listener and the
  same call from `scope.onEnd`. **Layering exception:** the connection imports `getKeyRecoveryWatchdog` from
  `src/e2ee/keyRecovery.ts` (`../../../../src/e2ee/keyRecovery.ts`), the one place in the SDK that reaches into `src/`
  together with entry 18's guard import (upstream's direction is `src` to `sdk`). Why: the watchdog is wired to the widget
  client and the session in `src/`, and the room events it needs are only seen inside the connection; the other ways
  (an SDK extension point, or observing `RTCMember.encryptionError$` from `src/`) would change which identity and which
  room the watchdog's episodes are keyed on, a behaviour change this entry does not make. **The session binding is
  still the call's session:** `useLoadGroupCall` binds `client.matrixRTC.getRoomSession(room)`, and the SDK's
  `createRTCSlot` takes the same session for the default slot (`m.call`, `ROOM`), which is the one `InCallView` uses.
  **Test harness ports in `keyRecoveryWiring.test.ts`** (it runs the real `MatrixRTCSession` from matrix-js-sdk 44.0.0): the
  session's `joinRTCSession` and `leaveRoomSession` are now `join` and `leave`, `join` takes the published transports as its
  second argument (the old `focus_active` third argument is gone), `_onRTCSessionMemberUpdate()` is the public
  `ensureRecalculateSessionMembers()`, and the join config's `makeKeyDelay` (deprecated, unused by the new encryption
  manager) is `useKeyDelay`. All 8 tests pass; the `keyRecovery.ts` code itself needed no change.
- **Ported to v0.30.2 (2026-12-18).** Ported `src/room/useLoadGroupCall.ts` (`{ room, rtcSession }`) and
  `src/widget.test.ts` onto Element Call `v0.30.2` (`5e2d40a049bd`). Extended `wrapKeySend` and `keyIdOf` in
  `src/e2ee/keyRecovery.ts` to handle **both** `EventType.CallEncryptionKeysPrefix` (`io.element.call.encryption_keys`)
  and `EventType.RTCEncryptionKey` (`m.rtc.encryption_key`, `media_key`-only payloads that `matrix-js-sdk@45.4.0`
  `ToDeviceKeyTransport.sendKey()` sends per sticky-membership peer even in Compatibility mode), plus 4 new tests
  (84 in `keyRecovery.test.ts`, 9 in `keyRecoveryWiring.test.ts`).
- **How it reaches the image:** exactly like entry 18 (read "How it reaches the image" there). The
  `element-call` stage copies the patch and applies it with `git apply --verbose` right after 0180,
  with no `--3way`, so a patch that stops applying fails the image build; `VITE_APP_VERSION` names
  both patches (`embedded-v0.30.2-aqua.0180.0190`); stage `deps` replaces the installed package's
  `dist/` with the stage's build. No other build step changes.
- **Why:** MatrixRTC sends a member's media key once, to each device that joins. If that single
  to-device message does not get through, nothing sends it again in a 1:1 call, and the media stays
  undecryptable until someone hangs up and redials. Two causes in stock code: it re-sends a key
  only on a membership change, and it swallows a failed send and counts it as delivered
  (`.catch` of `encryptAndSendToDevice` rethrows only the "widget driver does not support
  to-device" case, then `roomEventEncryptionKeysSent` is incremented).
- **Evidence:**
  - Production, 2026-10-23 and 2026-10-24: 8 connected 1:1 calls were silent until a redial.
  - The stock code, matrix-js-sdk `24929be0e741be6a5d0a7226f1c682e245263b8a` (the revision
    Element Call v0.26.1's `pnpm-lock.yaml` pinned): `src/matrixrtc/RTCEncryptionManager.ts` lines
    389 to 459 (a key is re-sent only on a membership change) and
    `src/matrixrtc/ToDeviceKeyTransport.ts` lines 102 to 116 (the swallowed send). Re-read on 2026-11-20 at matrix-js-sdk
    `3f05dc4d104a3dfc753c5e3549a18c74fab4b076` (what Element Call v0.28.2's lockfile pins): the same two behaviours hold,
    now at `RTCEncryptionManager.ts` `ensureKeyDistribution` (line 289) and `onMembershipsUpdate` (line 355), and
    `ToDeviceKeyTransport.ts` lines 91 to 137 (the `.catch` that rethrows only the unsupported-action case, then
    `roomEventEncryptionKeysSent += 1`). Re-verified on 2026-12-18 at `matrix-js-sdk@45.4.0`: the same two behaviours
    hold at `RTCEncryptionManager.ts:291,357,367-495` and `ToDeviceKeyTransport.ts:104-178`.
  - Upstream: [element-hq/element-call#4127](https://github.com/element-hq/element-call/issues/4127)
    ("Media undecryptable (one-way video) in self-hosted MatrixRTC+LiveKit, 'No targets found for
    sending key'"), open since 2026-07-28.
  - Marker proof: "Marker discrimination record" below (2026-10-24).
- **Upstream status:** UPSTREAM DEFECT, filed as #4127 (open, no fix; re-checked 2026-12-18: still open, last activity
  2026-09-11, and v0.30.2 has no fix for it). Product owner ruling
  (Tim, CTO, 2026-10-24): "a, fix upstream and carry the patch". We carry this patch until
  upstream ships a fix; proposing the fix upstream is a separate step that this entry does not
  claim to have happened.
- **Retirement:** upstream Element Call ships a fix for #4127 (a key re-send or a key request
  when a participant's media cannot be decrypted) in the Element Call version this build pins
  (`ELEMENT_CALL_TAG`) and in the one Meet pins. Check at every `ELEMENT_WEB_TAG` bump (rule 4)
  and whenever #4127 closes. When dropping: delete the patch file, its `COPY` and `git apply`
  lines in the `element-call` stage, the row of `markers.tsv`, and this entry's README and NOTICE
  lines; keep the stage while entry 18 is carried (entry 18 says what goes when both are gone).
- **Coverage (rule 2):** none in this repository's CI beyond the marker, and plainly so, as for
  entry 18. The tests belong to the patched Element Call tree, and the `Element patch unit tests`
  job runs Element Web's tree; they run in the aqua-meet repository against this same patch file
  and were run for this entry on the tree of v0.26.1 with 18 and 19 applied, locally on v0.28.2 with both
  applied (2026-11-20), and locally on v0.30.2 with both applied (2026-12-18; 8 files, 149 tests, `tsc --noEmit` 0
  errors; see entry 18's Coverage). There is no leg in
  the siwx-oidc Element suite (`e2e/element/`): the failure needs a lost to-device message, which
  the suite does not produce. What this repository proves is that the patch applied and its code
  reached the served bundle: the build fails on a missing marker (`[KeyRecovery]`, the log prefix of
  `keyRecovery.ts`, a row of `markers.tsv` in `widgets/element-call/assets/index-*.js`), and
  `scripts/element-patch-markers.sh <element_url>` runs it against a deployment. A deploy of this
  entry needs the real-browser user check of a call like any other build.
- **Source offer:** Element Call is AGPL-3.0-only OR LicenseRef-Element-Commercial and the image
  conveys our modified build of it to every browser that loads it. This repository, with
  `patches/element-call/0190-media-key-recovery.patch` and the pinned tag and commit in
  `dockerfiles/Dockerfile.element`, is the corresponding source of the modification; it is public.

## Runtime-stage deltas (not `.patch` files, still upstream deviations)

| Delta | Where | Why |
|---|---|---|
| `index.html` served no-cache | `config/element-nginx.conf` | stale-bundle TDZ crash prevention ("Your Element is misconfigured"); the same rule covers the other unhashed entry documents, among them the whole `usercontent/` prefix since 2026-10-18 (v1.12.31 added the PDF viewer's `usercontent/pdf/index.html`; upstream's template sets no-cache on that prefix too, #35237) |
| Security headers include | `config/element-nginx-security-headers.inc` | S1 hardening checklist |
| `sw-boot.js` head shim | `config/element-sw-boot.js` + build-time `sed` (fail-loud grep) | service-worker media-auth boot ordering (2026-07-31 download RCA); guard (E)'s canary waits for the app to be `SYNCING` since 2026-09-28, because its probe hit the SW with an expired stored token and triggered the entry-9 poisoning; after 120 s without `SYNCING` it warns and runs anyway (safe with entries 9 and 10). The gate needs `window.mxMatrixClientPeg` in the bundle, which the Dockerfile greps for. Its 8 s timer is coupled to entry 10's 5 s wait |
| Per-build `sw.js` stamp | Dockerfile `RUN` (bundle hash + build UTC) | byte-identical sw.js across deploys let a wedged SW survive every deploy (2026-07-31 incident); stamp forces eviction |
| inblock.io overlay | `config/element-config.json`, theme CSS, logos/favicons, welcome background | branding + deployment config (`force_verification`, `sso_redirect_options.immediate`) |
| Theme overrides stylesheet | `config/element-theme-overrides.css`, linked first in `<head>` by the entrypoint (so theme sheets of equal specificity win) | layout that theme JSON cannot express: settings-tab label colour, room-header online dot, UserMenu wrap, and the right-panel MXID row. That row (siwx-oidc-matrix-server#25) is centred inline text with the copy button right after its last character; a flex row (the earlier `width:100%`) pinned the button to the far edge for any MXID. Long DID MXIDs wrap with `word-break:break-all` and a 32px reserve for the button, so it never lands alone on a line. Not a patch, so no marker. Proof, 2026-10-08: a replica of the v1.12.29 panel markup (with entry 7's DID row) under the compiled theme CSS, Playwright (Chromium, Firefox, WebKit), every panel width 248-420 px, three MXID shapes (DID-derived, legacy `0x`, opaque): gap from the end of the text to the button 4 px (the button's own margin) in all 519 cases per browser, was 4-303 px; text plus button centred to 0.01 px, was a full-width spread with the text 16-111 px left of centre (280-400 px grid); no overflow; button alone on a line in 0 cases |
| Entrypoint templating and `index.html` edits | `entrypoints/element_entrypoint.sh` (runs at every container start) | `%%MATRIX_BASE_URL%%`/`%%MATRIX_HOST%%`/`%%CLIENT_HOST%%` substitution in `config.json` (the `permalink_prefix` key is deleted when `CLIENT_HOST` is empty); copies the inblock.io favicons over Element's `vector-icons/*.png`; injects `<link rel="stylesheet" href="element-theme-overrides.css">` into `index.html` `<head>` (idempotent) |
| Config and entrypoint bind-mounted at runtime | `docker-compose.yml` (`element-web` service, `volumes`) | the running container uses the HOST's `config/element-config.json` (as `/app/config.json.src`) and `entrypoints/element_entrypoint.sh`, not the copies baked into the image, so a config change needs no rebuild. It also means the image digest alone does not describe what a box serves |
| CI content marker labels | Dockerfile `LABEL io.inblock.dev-branch-ci-test*` | proves branch CI builds distinct images (S5 check) |

**History note:** the patch stack and the two "honesty" patches were validated against a
pristine `v1.12.24` tree on 2026-08-03 (full stack applies in Dockerfile order; both new
i18n keys' dependencies — `verify_session`, `unverified_session` — exist upstream at that
tag, refuting the earlier "undefined i18n key" concern recorded in the 2026-08-01
handover).

**v1.12.24 -> v1.12.26 bump (2026-08-30), per-patch outcome** (rule 4 procedure run
against a pristine tree, in Dockerfile order):

| # | Patch | Outcome at v1.12.26 |
|---|---|---|
| 1 | `force-first-device-recovery` | applies clean, carried |
| 2 | `setup-encryption-busy-wedge` | applies clean → upstream still unfixed, **carried** (not retired) |
| 3 | `honest-qr-disabled-reason` | applies clean, carried |
| 4 | `offer-verify-current-session` | applies clean, carried |
| 5 | `auto-approve-check-code` | applies clean, carried |
| 6 | `browser-eventindex` | **forward-ported** (context-only; see entry 6) |

Verified afterwards in BOTH apply orders against a pristine v1.12.26 tree: the
all-six order and the then-`main` subset (1, 5, 6). Only the all-six order still
exists; the subset is kept here as the record of what was checked.

**v1.12.29 -> v1.12.32 bump (2026-10-18), per-patch outcome** (rule 4 against a pristine
`v1.12.32`, `ed0a1239e8`, in Dockerfile order; every failing entry's retirement condition
was checked before it was ported, and none is met):

| # | Patch | Outcome at v1.12.32 |
|---|---|---|
| 1 | `force-first-device-recovery` | applies unchanged |
| 2 | `setup-encryption-busy-wedge` | applies unchanged; `SetupEncryptionStore.ts` unchanged upstream, Busy handling unfixed, **carried** |
| 3 | `honest-qr-disabled-reason` | **ported**, `en_EN.json` context only (see entry 3) |
| 4 | `offer-verify-current-session` | **ported**, `en_EN.json` context and the test hunk's stock strings (see entry 4) |
| 5 | `auto-approve-check-code` | **ported**, `LoginWithQR.tsx` and `en_EN.json` context (see entry 5) |
| 6 | `browser-eventindex` | **regenerated** from the fork at the new tag, with the tokenizer-mode port (see entry 6) |
| 7 | `show-attested-did` | **ported**, `UserProfileSettings.tsx` context (see entry 7) |
| 8 | `resolve-did-search` | **ported**, `DMRoomTile.tsx` context and the Spotlight test moved to vitest (see entry 8) |
| 9 | `sw-versions-no-cache-on-error` | applies unchanged; no drift from #35242 (see entry 9) |
| 10 | `sw-media-401-token-retry` | applies unchanged |
| 11 | `copy-markdown` | applies unchanged |

Gates on the patched v1.12.32 tree: the `patch-tests` stage (`podman build --target
patch-tests`): 16 runs, **2156 tests passed**, 0 failed, 0 flaky, no known-red row, vitest
only (upstream removed jest in v1.12.31; the script now handles a tree without it and the
`[project]` prefix of `vitest list`), entry 11's Chromium suite included; the stage moved
to a pinned bookworm base because Playwright 1.63 refuses Debian 11. `tsc --noEmit` in
`apps/web` 0 errors and `oxlint` clean on every file the patches touch. A local test build
of the whole image (`podman build`, not a deployed artefact) passes the builder's version
stamp and marker loop.

**v1.12.32 -> v1.12.33 bump (2026-10-30), per-patch outcome** (rule 4 against a pristine
`v1.12.33`, `45671bc88f`, in Dockerfile order; no retirement condition is met, none of the
patched behaviours is in the 1.12.33 release notes). Element Web 1.12.33 installs
`@element-hq/element-call-embedded` 0.26.1, the release the `element-call` stage already
builds, so `ELEMENT_CALL_STOCK_VERSION` moves to 0.26.1 and entries 18 and 19 (13 and 14 on that date) are unchanged.

| # | Patch | Outcome at v1.12.33 |
|---|---|---|
| 1 to 7 | | apply unchanged |
| 8 | `resolve-did-search` | **ported**, `InviteDialog.tsx` import context (see entry 8) |
| 9, 10 | | apply unchanged |
| 11 | `copy-markdown` | **ported**, `copyPlaintext` -> `copyPlainTextToClipboard` in the menu and its test (see entry 11) |
| 12 | `sw-idb-reconnect` | applies unchanged |

Gate on the patched v1.12.33 tree: the `Element patch unit tests` job (`patch-tests` stage)
of the bump pull request.

**v1.12.33 -> v1.12.35 bump (2026-11-20), per-patch outcome** (rule 4 against a pristine `v1.12.35`,
`7001d81efc9f` (the commit; the annotated tag object is `0abdaa91`), in Dockerfile order). Reason: 1.12.34 carries two
security fixes (GHSA-jx97-gwvc-pfxx, GHSA-pqp6-f7wc-6498; the advisory texts were not public when checked, the GitHub
advisory API answered 404 for both); 1.12.35 adds only a synchronous safeStorage fallback (#35807). No retirement
condition is met and none of the patched behaviours is in the 1.12.34 or 1.12.35 release notes. Rule 4b run the same
day: no linked upstream item changed state, entry 9 has 0 differing added/removed lines against PR #35242
(still open), element-call#4127 (entry 19) is still open.
Element Web 1.12.34 moved `@element-hq/element-call-embedded` from 0.26.1 to 0.28.2 (and
`@element-hq/element-call-component` from a git commit to npm `0.28.1`), so the `element-call` stage was rebased as
rule 4 requires: new `ELEMENT_CALL_TAG` and `ELEMENT_CALL_COMMIT`, `ELEMENT_CALL_STOCK_VERSION` 0.28.2.

| # | Patch | Outcome at v1.12.35 |
|---|---|---|
| 1 to 5 | | apply unchanged (line offsets only) |
| 6 | `browser-eventindex` | **ported**, `WebPlatform.ts` field hunk and `WebPlatform.test.ts` (see entry 6) |
| 7 to 9 | | apply unchanged |
| 10 | `sw-media-401-token-retry` | **ported**, service worker refactor, one hunk dropped because upstream does it (see entry 10) |
| 11, 12 | | apply unchanged |
| 13 | `room-retention` | **ported**, one import line in `MessagePanel.tsx` (see entry 13) |
| 14 | `client-views-host` | **ported**, `PipContainer`, `RoomListViewModel` and two test import blocks; `ClientViewGate.test.tsx` fixed for happy-dom 21 (see entry 14) |
| 15 | `client-views-room-retention` | applies unchanged once 14 is ported |
| 18 | `0180-bt-audio-output` | **ported to Element Call v0.28.2**, factory hook into the SDK, unconditional attachment (see entry 18) |
| 19 | `0190-media-key-recovery` | **ported to Element Call v0.28.2**, connection hook into the SDK, tests ported to js-sdk 44.0.0 (see entry 19) |

Checks run locally on 2026-11-20 (not a deployed artefact): all fifteen Element Web patches applied in Dockerfile order
to a fresh clone of the tag give the same tree as the ported working tree; `scripts/element-patch-tests.sh` on that tree
(vitest 5.0.5, happy-dom 21.0.3, 72 files): 71 pass and one file has two red tests, both of them the wall-clock
budgets of `eventToMarkdown.test.ts` (entry 11, "a 64 KiB body compares in under 500 ms", 556 ms and 839 ms) on a host
at a load average of about 30; the same file passed those cases at 235 to 358 ms in the same run and its code is
untouched by this bump, so they are a measurement of the host, not of the patch. They are NOT listed in
`patch-tests-known-red.txt`; the gate is the `Element patch unit tests` job of the bump pull request. `tsc --noEmit`
in `apps/web` of the patched tree: 3 errors, all in entry 14's `client-views/ViewModelBridge.ts` and its test (typed `_t`
keys that live in `shared-components`' catalog, `_t("timeline|message_shared_by", ...)` and
`timeline|decryption_failure|historical_*`); none is in a file this bump changed, `languageHandler.ts` re-exports the same
`_t` at v1.12.33, and the webpack build does not type-check, so they do not stop the image. Not run at v1.12.33, so
whether they predate the bump is inferred, not measured; an owner of entry 14 should take them. The Element Call tree of the stage (the tag plus 18 and 19,
`git apply --verbose` in the stage's order) type-checks with 0 errors, its eight patch test files (136 tests) pass, and
`pnpm run build:embedded:production` of it succeeds locally with both markers in the one `assets/index-*.js` chunk.

**v1.12.35 -> v1.12.38 bump (2026-12-18), per-patch outcome** (rule 4 against a pristine `v1.12.38`,
`61a61fea4fe4` (the peeled commit; the annotated tag object is `edc4cacb0a9b`), in Dockerfile order). Reason:
six Element Web security advisories (`GHSA-4crj-gcvp-hvww` Critical, `GHSA-8fmh-74r3-896m` High,
`GHSA-89q7-hxw8-r9wg`, `GHSA-p3h8-qrg2-7vv2`, `GHSA-rfx9-27rr-8754`, and `GHSA-j29r-r7hh-58p6` Moderate) plus
`@matrix-org/matrix-sdk-crypto-wasm@19.3.1` (`MATRIXSEC-2026-1882` / `GHSA-f7mj-mq4w-h54w`, `MATRIXSEC-2026-1897` /
`GHSA-45gv-27rj-p9hg`, `MATRIXSEC-2026-1903` / `GHSA-847h-2gmw-xp5h`, `MATRIXSEC-2026-1894` / `GHSA-88h7-52fr-r3r8`
Critical, and `RUSTSEC-2026-0650`); `matrix-js-sdk` moves to `45.4.0` and pnpm to `12.25.1`. Rule 4b run the same
day: `element-hq/element-call#4326` closed (`merged=2026-11-26T15:26:09Z`), so **former entry 20
(`0200-functional-members-ringing.patch`) is retired**; `element-hq/element-call#4127` (entry 19) is still open
(`last=2026-09-11`), re-checked at `matrix-js-sdk@45.4.0` (`RTCEncryptionManager.ts:291,357,367-495`,
`ToDeviceKeyTransport.ts:104-178`); `element-hq/element-web#35242` (entry 9) is still open (`last=2026-11-05`),
0 differing added/removed lines against entry 9; all other linked issues are unchanged (`element-web#34718` closed
`2026-11-05`).
Element Web `v1.12.38` moves `@element-hq/element-call-embedded` and `@element-hq/element-call-component` to `0.30.2`,
so the `element-call` stage was rebased as rule 4 requires: `ELEMENT_CALL_TAG=v0.30.2`,
`ELEMENT_CALL_COMMIT=5e2d40a049bd`, `ELEMENT_CALL_STOCK_VERSION=0.30.2`,
`ELEMENT_CALL_VERSION=embedded-v0.30.2-aqua.0180.0190` (dropping `.0200`). Element Call `v0.30.0` also merged
`element-hq/element-call#4510` (`withoutMatrixCrypto({ withoutStoreWorker: true })` in `vite-embedded.config.ts`),
stripping Rust crypto WASM and `IndexedDBWorker` from the embedded bundle (`dist/assets/_without-matrix-crypto-*.js`
present; 0 `matrix-sdk-crypto-wasm` `.wasm` files in `dist/`).

| # | Patch | Outcome at v1.12.38 |
|---|---|---|
| 1 to 4 | | apply unchanged |
| 5 | `auto-approve-check-code` | **ported**; MSC4388 step 7 re-review passed (preserves deferred `deviceAuthorizationGrant()` and `Phase.OpenVerificationUri`, widens `verificationUri` to `Phase.OpenVerificationUri \|\| Phase.WaitingForDevice`; see entry 5) |
| 6 | `browser-eventindex` | **ported**, pure context rebase (`Settings.tsx`, `docs/labs.md`), 0 added/removed line delta; `EventIndex.ts` unchanged upstream (see entry 6) |
| 7 | `show-attested-did` | applies unchanged |
| 8 | `resolve-did-search` | **ported**, `Member` interface (`member.isEmail`) in `DMRoomTile.tsx`, `SpotlightDialog.tsx`, typed `importOriginal` and `setupLeakDetection.ts` teardown in `SpotlightDialog.test.tsx` (see entry 8) |
| 9 to 11 | | apply unchanged (entry 9: 0 drift from `#35242`) |
| 12 | `sw-idb-reconnect` | **ported**, `StorageAccess.ts` context preserving upstream's `{ durability: "strict" }` (`#27969`; see entry 12) |
| 13 | `room-retention` | **ported** onto upstream `#35820` (`usePinnedEvents.ts`, `MessagePreviewStore.ts`, `createMatrixClient.ts`) + `setupLeakDetection.ts` teardowns in 3 `.roomRetention.test.*` files (see entry 13) |
| 14 | `client-views-host` | **ported** onto `SDKContextClass.instance.roomListStore`, graduated MSC4095 `getBundledUrlPreviews`, optional `imageThumb`, lazy `ExportDialog`, test updates, `unknown` replacing `as any`, `setupLeakDetection.ts` teardowns (see entry 14) |
| 15 | `client-views-room-retention` | **ported**, `RoomSummaryCardViewModel.ts` (lazy `ExportDialog`), `ViewModelBridge.roomRetention.test.ts` (`roomListStore` mock), `en_EN.json` context (see entry 15) |
| 16 | `room-retention-indicator` | **ported**, merged `RoomListItemContent.tsx` / `RoomListItemView.tsx` with upstream on-demand hover menu and `#36078`, migrated tests to `roomListStore` + `setupLeakDetection.ts` teardown (see entry 16) |
| 17 | `calls-open-in-aqua-meet` | clean apply, refreshed hunk offsets in `RoomViewStore.tsx`, `Settings.tsx`, and `en_EN.json` (see entry 17) |
| 18 | `0180-bt-audio-output` | **ported to Element Call v0.30.2** (`ConnectionFactory.ts` `onCsApiMissing` / `AuthFlow`, `ConnectionFactory.test.ts`, typed `window` intersection in `audioOutputGuard.ts`; see entry 18) |
| 19 | `0190-media-key-recovery` | **ported to Element Call v0.30.2** (`useLoadGroupCall.ts`, `widget.test.ts`, extended `wrapKeySend` / `keyIdOf` for `m.rtc.encryption_key` alongside `io.element.call.encryption_keys` under `matrix-js-sdk@45.4.0`, +4 tests; see entry 19) |
| — | *(retired)* `0200-functional-members-ringing` | **retired** (former entry 20): `element-hq/element-call#4326` merged `2026-11-26` and shipped natively in Element Call `v0.30.0+`; patch file, Dockerfile apply step, marker row 20, registry entry, README item, and NOTICE stanza deleted |

Checks run locally on 2026-12-18 (not a deployed artefact):
- Element Call `v0.30.2` tree of the stage (the tag plus entries 18 and 19, `git apply --verbose` in stage order):
  `tsc --noEmit` exits with 0 errors, all 8 patch test files pass (149 tests, 0 failed), and
  `pnpm run build:embedded:production` writes `assets/index-CAOlBNEj.js` carrying `[aqua-meet audio output]` (1) and
  `[KeyRecovery]` (11) vs stock `0.30.2` `assets/index-Ns455TPR.js` (0 and 0), with `#4510` `withoutMatrixCrypto`
  confirmed (0 `matrix-sdk-crypto-wasm` `.wasm` files in `dist/`).
- Element Web `patch-tests` stage (`docker build --target patch-tests -f dockerfiles/Dockerfile.element .` on `v1.12.38`
  + all 17 Element Web patches + Element Call `v0.30.2` with 0180 and 0190): **82/82 files pass, 3,562 tests passed,
  0 failed, 0 known-red, 1,095 skipped, 0 flaky**, including Entry 11's Chromium conformance suite
  (`vitest.browser.copy-md.config.ts`: 249 passed).
- Full local image build (`docker build -f dockerfiles/Dockerfile.element .`, not a deployed artefact): passed 100%
  end-to-end across `element-call`, `deps`, `builder`, `rc-kit`, `alpine_licenses`, `check-alpine-licenses.sh`,
  `sw-boot.js`, and the `sw.js` stamp. During the build, webpack `5.113.0` at `v1.12.38` moved Entry 2
  (`SetupEncryptionStore` -> `bundles/<hash>/5438.js`) and Entry 8 (`didLocalpart.ts` / `SpotlightDialog` /
  `InviteDialog` -> `bundles/<hash>/4806.js`) into numbered lazy chunks (0 hits in `bundles/*/element-web-app.js`);
  per the "Only named files" rule, `markers.tsv` dropped Entry 2's JS row (keeping `i18n/en_EN.json`
  `busy_timeout_title`) and promoted Entry 8's planned `i18n/en_EN.json` `did_search_verified` row (both 0x in stock
  `v1.12.38`, 1x in built `en_EN.ac25e44.json`). The completed `builder` stage reported `webapp/version: 1.12.38`,
  `markers.tsv: 29 rows present in the built webapp`, and `mxMatrixClientPeg` present. Inspecting `/app` confirmed
  `/app/version` = `1.12.38`, `/app/widgets/element-call/index.html` referencing `./assets/index-CAOlBNEj.js`
  (3,308,203 bytes) with `embedded-v0.30.2-aqua.0180.0190`, `[aqua-meet audio output]` (x1), and `[KeyRecovery]` (x11),
  and only MediaPipe `vision_wasm_internal-CA13OlP-.wasm` under `widgets/element-call/` (0 `matrix-sdk-crypto-wasm`
  `.wasm` files, confirming `#4510` `withoutMatrixCrypto`). Running `scripts/element-patch-markers.sh` against `/app`
  served over loopback (`127.0.0.1`) passed **19/19 entries (29/29 marker rows)**, including `ew-marker.2`
  (`en_EN.ac25e44.json 'busy_timeout_title' x1`) and `ew-marker.8` (`en_EN.ac25e44.json 'did_search_verified' x1`).

## Marker discrimination record

Numbers in this record are those of their date: until 2026-10-25 the Element Call
patches were entries 12 and 13; from 2026-10-25 until 2026-11-18 they were 13 and 14 (entry 12 is
`sw-idb-reconnect`); from then until the face host layer was added (2026-11-18, entry 14 `client-views-host`) they were 14 and 15; until the face retention layer was added (2026-11-18, entry 15 `client-views-room-retention`) they were 15 and 16; until the retention indicator was added (2026-11-24, entry 16 `room-retention-indicator`) they were 16 and 17; until the aqua-meet hook was added (2026-12-08, entry 17 `calls-open-in-aqua-meet`) they were 17 and 18; from 2026-12-08 until 2026-12-18 they were 18, 19 and 20 (`0200-functional-members-ringing` was the third); on 2026-12-18 entry 20 was retired on Element Call v0.30.2 (which merged `#4326` natively), leaving entries 18 and 19, while entries 13 to 17 remain `room-retention`, `client-views-host`, `client-views-room-retention`, `room-retention-indicator` and `calls-open-in-aqua-meet`.

"Applies clean" proves a patch can be applied; it does not prove that its code reached the
served app. [`markers.tsv`](markers.tsv) lists, per entry, the fixed strings that do (rule 2).
It replaces the grep table that stood here (written 2026-08-31 after the dev converge): its
entry 3 row was a string stock Element also has, its entry 6 row was retired by the
2026-09-12 regeneration, and entries 7-11 had no row.

Three consumers read the file: `dockerfiles/Dockerfile.element` checks every row against the
builder's webapp and fails the build on a missing one; `scripts/element-patch-markers.sh
[--absent N[,N..]] <element_url>` checks a served deployment and prints one
`CHECK id=ew-marker.<entry> result=pass|fail :: <detail>` line per entry (`--absent` for the
entries a deployment is expected to lack, such as 9-11 on a build that predates them);
`scripts/check-patch-registry.sh` fails when an entry has no row or a row names no entry.

**Proof (2026-10-08).** Three images were pulled, `/app` copied out of each (none was run), and
every row counted in the file it names, in the file the served path resolves to. The same rows
were then run through `scripts/element-patch-markers.sh` against each webroot served from
loopback (candidate: all 11 entries pass; baseline: 1-8 pass, 9-11 fail, and all pass with
`--absent 9,10,11`; stock: all 11 fail, and all pass with `--absent` of every entry), and
through the Dockerfile's loop in a real build (candidate passes; baseline fails on exactly the
four rows of entries 9-11; stock fails on all). `/version` of all three is `1.12.29`.

- **candidate:** CI image of `main` at `75c6d69`, entries 1-11.
- **baseline:** CI image of `main` at `0a58e7e`, entries 1-8.
- **stock:** `docker.io/vectorim/element-web:v1.12.29` (`sha256:665ed1b1c723e531e4e56bed18500d13e154b3a71609bb5ed3ad584778b3a7aa`,
  revision label `2d90d6b7b601`, which is `ELEMENT_WEB_COMMIT`).

Occurrences of the marker in the named file:

| # | file | marker | candidate | baseline | stock |
|---|---|---|---|---|---|
| 1 | `bundles/*/element-web-app.js` | `force_recovery_setup_title` | 1 | 1 | 0 |
| 1 | `i18n/en_EN.json` | `Set up recovery to continue` | 1 | 1 | 0 |
| 2 | `bundles/*/element-web-app.js` | `cross-signing not ready 10s after verification` | 1 | 1 | 0 |
| 3 | `bundles/*/element-web-app.js` | `sign_in_with_qr_unverified_session` | 1 | 1 | 0 |
| 3 | `i18n/en_EN.json` | `sign_in_with_qr_unverified_session` | 1 | 1 | 0 |
| 4 | `bundles/*/element-web-app.js` | `verify_blocked_current_session_unverified` | 1 | 1 | 0 |
| 4 | `i18n/en_EN.json` | `verify_blocked_current_session_unverified` | 1 | 1 | 0 |
| 5 | `i18n/en_EN.json` | `open_approval_page` | 1 | 1 | 0 |
| 6 | `bundles/*/init.js` | `element-eventindex` | 3 | 3 | 0 |
| 6 | `bundles/*/init.js` | `feature_web_event_index` | 3 | 3 | 0 |
| 7 | `bundles/*/element-web-app.js` | `did_label_unsigned` | 1 | 1 | 0 |
| 7 | `i18n/en_EN.json` | `DID (unsigned)` | 1 | 1 | 0 |
| 8 | `bundles/*/element-web-app.js` | `./src/utils/didLocalpart.ts` | 1 | 1 | 0 |
| 9 | `sw.js` | `not caching server support` | 2 | 0 | 0 |
| 9 | `sw.js` | `retrying without one` | 1 | 0 | 0 |
| 10 | `sw.js` | `retrying media request with a refreshed access token` | 1 | 0 | 0 |
| 11 | `i18n/en_EN.json` | `copy_markdown` | 1 | 0 | 0 |

What the table does not say, and the choices behind it:

- **Only named files.** The code is in `bundles/<hash>/init.js` (EventIndex; not `bundle.js`,
  which returns zero hits for every entry-6 marker and looks exactly like a missing patch) and
  `bundles/<hash>/element-web-app.js`. Numbered chunks (`2506.js`, `4479.js`) are not used: their
  names come from chunk ids that a tag bump can change. Entries 5 and 11 therefore have only an
  i18n row; their code lives in numbered lazy chunks (since v1.12.38, entries 2 and 8 join them;
  see the 2026-12-18 note below). `i18n/en_EN.json` is served as
  `i18n/en_EN.<hash>.json`; both consumers resolve the name through `i18n/languages.json`.
- **What survives minification:** string literals, i18n keys, log messages, property and method
  names, and webpack's `n("./src/...")` module references. Class, function and module-level
  constant names do not (see entry 6), and a module that webpack concatenates into its importer
  leaves no path (the Copy Markdown converter has none).
- **Entry 6 uses the IndexedDB name and the labs flag**, not code that the cold-scan, eviction or
  redaction logic changes, so a carry that edits that logic keeps the markers valid.
- **Entry 8 lists only what the baseline also has.** The baseline's resolve-did-search predates
  proof verification (2026-09-29), so `did_search_verified` (`i18n/en_EN.json`, candidate 1,
  baseline 0, stock 0) is not a row; it becomes one once every build to be checked carries it.
- **Entry 3's old row was wrong.** `Not supported by your account provider` is Element's own
  string and is present in stock; the key `sign_in_with_qr_unverified_session` is ours.
- **Re-proof at v1.12.32 (2026-10-18).** Candidate: a local test build of this registry's
  state at the bump (`podman build -f dockerfiles/Dockerfile.element`, entries 1-11; the
  Dockerfile's loop reported 17 rows present). Stock: `docker.io/vectorim/element-web:v1.12.32`
  (index `sha256:f8700633d4336258af7a05b53865a4f479e0d628cf2d9ca83d28b5939314d4ce`, revision
  label `ed0a1239e853`, `/version` `1.12.32`). Every row counts exactly as in the candidate
  column of the table above in the candidate, and 0 in stock; the named files (`init.js`,
  `element-web-app.js`, `sw.js`, `i18n/en_EN.<hash>.json`) still exist at this tag. Served
  from loopback, `element-patch-markers.sh` passes all 11 entries on the candidate, fails
  all 11 on stock, and passes all 11 on stock with `--absent 1,...,11`.
- **Entry 12 (2026-10-20), not in the table above because it was proved on other artefacts.**
  Its marker is `[aqua-meet audio output]`, the logger name of `state/audioOutputGuard.ts`
  (a string literal, so it survives minification), in `widgets/element-call/assets/index-*.js`:
  the entry chunk that `widgets/element-call/index.html` names as its module script, which
  holds the guard because `ConnectionFactory.ts` imports it. The marker scripts resolve the
  hash from that `index.html` (`element-patch-markers.sh`) or glob it (the Dockerfile).
  **Candidate:** a local test build of the branch that added the entry
  (`podman build --target builder -f dockerfiles/Dockerfile.element`, entries 1-12, not a
  deployed artefact): the Dockerfile's loop reported 18 rows present, and the marker occurs
  once in `index-C_xQxweS.js` (and in its source map). **Stock:** the `dist/` of
  `@element-hq/element-call-embedded@0.26.0` from `npm pack`, which is the package Element Web
  v1.12.32 installs and copies into `widgets/element-call/`: 0 occurrences in all 157 files,
  including `assets/index-Bz16m3ir.js` (the two `audio output` strings in it are LiveKit
  client warnings, not the marker). Served from loopback, `element-patch-markers.sh` passes entry 12 on the
  candidate's webapp (all 12 entries pass), fails it on the same webapp with the stock
  `dist/` put back, and passes it there with `--absent 12`. No baseline column: no earlier
  build carries entries 1-11 plus a marker for 12 that was measured. The stock
  `vectorim/element-web` image of this tag was not pulled for this entry; its Element Call
  directory is that same npm package.
- **Entry 13 (2026-10-24), proved on other artefacts than the table above.** Its marker is
  `[KeyRecovery]`, the log prefix of `src/e2ee/keyRecovery.ts` (a string literal in eleven log
  messages, so it survives minification; the class and function names do not), in
  `widgets/element-call/assets/index-*.js`, the same entry chunk as entry 12's marker, because
  `widget.ts` imports the module. **Candidate:** a local `pnpm run build:embedded:production` of
  Element Call v0.26.1 with entries 12 and 13 applied (`git apply`, the order of the `element-call`
  stage; the reviewed 0190 of 2026-10-24, commit `5ffe31ad7d21`; the final commit `bcdadcda3d7d`
  changes no log message, the prefix still occurs in the same 11), not the Docker image and not a
  deployed artefact: the marker occurs 11 times in the entry chunk `index-UZyUr06z.js` that its
  `index.html` names (and in the chunk's source map). **Stock:** the `dist/` of
  `@element-hq/element-call-embedded@0.26.0` from `npm pack`: 0 occurrences in all 157 files; 0
  occurrences in the v0.26.1 source tree, nor in the installed `matrix-js-sdk` and `livekit-client`.
  `scripts/element-patch-markers.sh --markers <rows 12 and 13> <url>`, served from loopback (the
  two `dist/` directories under a stub `index.html`): passes 12 and 13 on the candidate, fails
  both on stock, passes both on stock with `--absent 12,13`, and fails 13 on the candidate with
  `--absent 13`. (The stock measurement was made on the first version of 0190 and not repeated:
  the stock `dist/` is the same package; the candidate side was repeated on the reviewed version.) The image build's own marker loop (`podman build --target builder`)
  was not run for this entry: the image is built by CI.
- **Entry 13 (2026-11-18), stock side measured, candidate side pending.** Its marker is the Off notice
  `turned off disappearing messages.` in `i18n/en_EN.json` (served as the hashed file `languages.json` names; the same
  kind of row as entries 1, 7 and 11, which hold on built images). **Stock:** the `apps/web/src/i18n/strings/en_EN.json`
  of the v1.12.33 tag (commit 45671bc, `git archive` export): 0 occurrences of `disappearing` (case-insensitive) in the
  file. **Candidate:** the patch adds the key `room_retention.notice_off` with that exact text to the same file
  (applied to the export, the string occurs once); **no webapp was built for this entry**, so the proof on a built
  image, which the Dockerfile's marker loop makes at the next image build, is still open.
- **Entry 14 (2026-11-18), nothing built, candidate side pending.** Three rows, all from the carried source and chosen as string
  literals that survive minification: `another user interface for your chats` in `i18n/en_EN.json` (the `labs|client_views_description`
  text), `feature_client_views` in `bundles/*/init.js` (the labs setting name, in the same chunk as entry 6's
  `feature_web_event_index`), and `mx_ClientViewFacelift_` in `bundles/*/element-web-app.js` (the facelift class prefix in
  `client-views/facelift.ts`). **Stock:** 0 files contain any of the three in the `v1.12.33` export (`git grep -F` over the tag).
  **Candidate:** all three occur in the patched source tree. **Unproven until the Dockerfile's marker loop runs in CI:** that the
  built `i18n/en_EN.<hash>.json` carries the first string (same kind of row as entries 1, 7, 11, 13), and which chunk holds the
  other two (`init.js` and `element-web-app.js` by analogy with entries 6 and 7; a build that puts them elsewhere fails the row,
  and the row moves, not the entry).
- **Entry 15 (2026-11-18), nothing built, candidate side pending.** One row, `face_notice_set` in `i18n/en_EN.json`, the key of the
  face's "set" notice (`room_retention|face_notice_set`). The text of that string is not usable, because entry 13's `notice_set` has
  the same words after `%(senderName)s `. **Stock:** 0 occurrences of `face_notice` in `rret/face-carry-2` (v1.12.33 plus entries
  1-14, `git grep`). **Candidate:** the patch adds the key (and `face_notice_off`) to `en_EN.json` and uses it in `ViewModelBridge.ts`.
  **Unproven until the Dockerfile's marker loop runs in CI:** that the built `i18n/en_EN.<hash>.json` carries the key (it does for
  entry 11's `copy_markdown`, which is also a key, and for entry 14's `labs|client_views_description` text).
- **Entry 16 (2026-11-24), nothing built, candidate side pending.** One row, `Messages here are deleted after` in
  `i18n/en_EN.json`, the text of the header string `room_retention|indicator_header`. **Stock:** 0 occurrences in the `v1.12.35` tag commit
  and in the tree with entries 1-15 applied (`git grep -F`). **Candidate:** the patch adds it to `en_EN.json` and uses the key in
  `utils/RoomRetentionIndicator.ts`. **Unproven until the Dockerfile's marker loop runs in CI:** that the built
  `i18n/en_EN.<hash>.json` carries it (it does for entry 14's `another user interface for your chats`, a text of the same kind).
- **Entry 17 (2026-12-08), nothing built, candidate side pending.** One row, `Calls open in` in `i18n/en_EN.json`, the text of the
  setting's label (`settings|voip|calls_open_in`). **Stock:** 0 occurrences in the `v1.12.35` tag commit and in the tree with entries
  1-16 applied (`git grep -F`). **Candidate:** the patch adds it to `en_EN.json` (twice: the label and the help line) and uses
  the key in `components/views/settings/CallsOpenInSection.tsx`. **Unproven until the Dockerfile's marker loop runs in CI:** that the
  built `i18n/en_EN.<hash>.json` carries it (it does for entry 16's `Messages here are deleted after`, a text of the same kind).
- **Entries 18 and 19 (2026-11-20), re-proved at Element Call v0.28.2.** Markers unchanged (`[aqua-meet audio output]`,
  `[KeyRecovery]`, both in `widgets/element-call/assets/index-*.js`). **Candidate:** a local
  `pnpm run build:embedded:production` of the v0.28.2 tag with entries 18 and 19 applied in the stage's order
  (`VITE_APP_VERSION=embedded-v0.28.2-aqua.0180.0190`, not the Docker image and not a deployed artefact) writes one
  entry chunk, `assets/index-BIUz3t7Z.js`, which carries each marker once and which `index.html` names. **Stock:** the
  `dist/` of `@element-hq/element-call-embedded@0.28.2` as pnpm installed it for Element Web v1.12.35 (13 `.js` files,
  `assets/index-CqnG6OLe.js` is the entry chunk): 0 occurrences of either marker in any file. The glob still names exactly
  one file on both sides. The stock package's `dist/` differs from a local build in chunks that upstream's CI adds (a
  Sentry release-injection file, a `rolldown-runtime` chunk, an `indexeddb-crypto-store` chunk); sizes are alike (45 MB each).
  The image build's own marker loop was not run for this entry: the image is built by CI.
- **Entry 20 (2026-11-26), `service_members` in `widgets/element-call/assets/index-*.js`.** **Candidate:** a local
  `pnpm run build:embedded:production` of the v0.28.2 tag with entries 18, 19 and 20 applied in the stage's order
  (`VITE_APP_VERSION=embedded-v0.28.2-aqua.0180.0190.0200`, not the Docker image) writes one entry chunk,
  `assets/index-DojcZw84.js`, with 1 occurrence (`getContent().service_members` of `FunctionalMembers.ts`). **Stock:**
  the `dist/` of `@element-hq/element-call-embedded@0.28.2` (`npm pack`, the entry chunk `assets/index-CqnG6OLe.js`): 0
  occurrences in it; the string is in `IndexedDBWorker-*.js` and `indexeddb-crypto-store-*.js` (matrix-js-sdk code), which the glob
  does not name. The glob names one file on both sides. The first candidate marker, `io.element.functional_members`, is in
  a js-sdk chunk of the candidate too and not in its entry chunk, so it was rejected (the image build failed on it).
- **Entries 1, 2 and 3 state-machine hardening markers (2026-12-09).** Added three
  `i18n/en_EN.json` rows (`reset_backup_loss_count`, `busy_timeout_title`,
  `sign_in_with_qr_half_reset`). **Stock:** 0 occurrences of any of the three in the pinned
  `v1.12.35` tag (`7001d81efc9ff634e29494d714a986cd514aff74`, `git grep -F`). **Candidate:**
  each key is added by its respective patch and verified in the local `Dockerfile.element`
  build's marker check.
- **Entries 18 and 19 (2026-12-18), re-proved at Element Call v0.30.2.** Markers unchanged (`[aqua-meet audio output]`,
  `[KeyRecovery]`, both in `widgets/element-call/assets/index-*.js`). **Candidate:** both a standalone local
  `pnpm run build:embedded:production` of the `v0.30.2` tag (`5e2d40a049bd`) with entries 18 and 19 applied in stage
  order and the full local `docker build -f dockerfiles/Dockerfile.element .` image (not a deployed artefact) ship
  one entry chunk, `assets/index-CAOlBNEj.js` (3,308,203 bytes), carrying `embedded-v0.30.2-aqua.0180.0190`,
  `[aqua-meet audio output]` 1 time, and `[KeyRecovery]` 11 times; `dist/assets/_without-matrix-crypto-*.js` is present
  and only MediaPipe `vision_wasm_internal-CA13OlP-.wasm` ships under `widgets/element-call/` (0
  `matrix-sdk-crypto-wasm` `.wasm` files, confirming Element Call `#4510`). **Stock:** the `dist/` of
  `@element-hq/element-call-embedded@0.30.2` (`assets/index-Ns455TPR.js`): 0 occurrences of either marker. The glob
  still names one file on both sides.
- **Former entry 20 retired (2026-12-18).** Row 20 (`service_members` in `widgets/element-call/assets/index-*.js`) was
  removed from `markers.tsv` when `0200-functional-members-ringing.patch` was retired on Element Call `v0.30.2`: stock
  `0.30.2` (`assets/index-Ns455TPR.js`) now ships `service_members` 3 times natively (`element-hq/element-call#4326`),
  so the marker no longer discriminates.
- **Entries 2 and 8 chunk-split update & full v1.12.38 marker verification (2026-12-18).** A local
  `docker build -f dockerfiles/Dockerfile.element .` showed that webpack `5.113.0` at `v1.12.38` moved Entry 2
  (`SetupEncryptionStore` -> `bundles/<hash>/5438.js`) and Entry 8 (`didLocalpart.ts` / `SpotlightDialog` /
  `InviteDialog` -> `bundles/<hash>/4806.js`) into numbered lazy chunks (0 occurrences in `bundles/*/element-web-app.js`).
  Per the "Only named files" rule above, Entry 2 dropped its `bundles/*/element-web-app.js` row and kept its existing
  `i18n/en_EN.json` row (`busy_timeout_title`), and Entry 8 replaced `./src/utils/didLocalpart.ts` with its planned
  `i18n/en_EN.json` row (`did_search_verified`), giving 29 rows covering all 19 entries. **Stock (`v1.12.38`):** 0
  occurrences of `busy_timeout_title` and 0 occurrences of `did_search_verified`. **Candidate (full local
  `Dockerfile.element` build, `/app/version` = `1.12.38`):** builder marker loop passed
  (`markers.tsv: 29 rows present in the built webapp`), and `scripts/element-patch-markers.sh` against `/app` served
  over loopback (`127.0.0.1`) passed **19/19 entries (29/29 rows)**, including `ew-marker.2`
  (`en_EN.ac25e44.json 'busy_timeout_title' x1`) and `ew-marker.8` (`en_EN.ac25e44.json 'did_search_verified' x1`).
- **To re-prove after a tag bump or a new entry:** extract `/app` of the new build and of the stock
  image for the new tag, serve each from a loopback static server, and run
  `scripts/element-patch-markers.sh --absent <every entry> http://127.0.0.1:<port>` against stock
  (every row must be absent) and without `--absent` against the new build.
