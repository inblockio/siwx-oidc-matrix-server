# Agent marker (`inblock_agent_marker`)

A Synapse module that lists self-flagged agent accounts in the room state
`io.element.functional_members` (MSC4171, key `service_members`), so that a client that
honours it (Element Call v0.30.0+, which merged element-call#4326 natively; previously carried as patch 0200 on v0.28.2) does not ring an agent in a direct chat.
Code: `synapse-modules/inblock_agent_marker`. Tests: `synapse-modules/inblock_agent_marker_tests`.

The module is **inert until a server lists it** in `modules:`. The image carries the code;
`entrypoints/matrix_server.sh` registers it only when `AGENT_MARKER_ENABLED=true`.

## What it does

- The flag is the profile field `io.inblock.agent` (MSC4133) set by the account itself to
  `true`. `1` counts as true too (SQLite stores a JSON true as 1, Postgres as true).
- **Two or more people (agent_call D8).** An agent is listed only in a chat that holds two or more
  people: members with membership join or invite whose profile does not carry the flag (a remote
  member counts as a person). Element drops functional members from a chat's name and count, so a
  chat of one person and an agent would be shown as "Empty room". Below two people nothing is
  written (a debug line, no skip line); when a person joins or is invited (the join notification
  and the spam checker's `user_may_invite`, which never refuses), the flagged members still missing
  from the list are written, with the same writer and merge rules as below. The start sweep applies
  the same rule and reports the chats it held back ("N room(s) skipped for fewer than 2 people").
  Those two hooks are the immediate case; the re-check (below) covers what no hook of ours sees:
  a chat that drops to one person gets its name back (the agents are taken out of the list again),
  and a chat that reached two people without a hook call (a remote person who arrived without a
  local invite, an invite of a server admin or of the server-notices sender) gets its mark.
- **Join.** When a local flagged account joins a room, it is added to `service_members`. The
  state event is sent **in the name of whoever invited it**: the module walks from the account's
  current join to the membership event it replaced (through joins that are profile changes), and
  the inviter is the sender of that event if it is an invite; an invite from an earlier stay does
  not count, and no stream ordering is compared (backfilled events have negative ones). Every other key and entry of an existing event is kept.
- **Own chats.** A chat the agent created itself has no inviter; it is marked in the agent's own
  name (`mark_own_rooms`, default `true`; the owner's answer OQ1). The write waits
  `own_room_delay_seconds` (2 s) so that room creation finishes first; the people are counted after
  that wait (the creator's invites are stored after its join).
- **On flag.** When an account's flag goes from unset or false to true, the module marks that
  account's existing chats. Other profile changes (a new display name) do nothing, so a mark a
  room admin removed does not come back that way.
- **Start sweep.** At start (after `startup_delay_seconds`), every flagged account is checked, in
  batches of `sweep_batch_size`. It writes only where a flagged, joined agent is missing from the
  list. The sweep itself runs once; the re-check below repeats its rule.
- **Re-check.** Every `recheck_interval_seconds` (default 300; `0` turns it off) the module visits
  the chats that hold a joined flagged member (a Synapse looping background call, on the instance
  that runs background tasks; paced in batches of `sweep_batch_size`) and applies the sweep's rule:
  with two or more people the flagged members missing from the list are written; with fewer, the
  entries of flagged accounts are taken out. It never removes an entry of an unflagged account (or
  of an account on another server) and keeps every other key of the event; the event stays with the
  remaining entries (an empty list when none are left). It writes only on a change, with the same
  writer rule as the mark (the inviter of an agent in the chat, or the agent in its own chat; one skip
  line per chat when none qualifies, for example because the inviter left). A mark a person
  removed by hand therefore comes back at the next start or re-check while the chat holds two
  people, and an entry of a flagged account a person added by hand goes in a chat of one person; the
  flag is the truth. Why a timer: the one hook that sees every membership change (`on_new_event`)
  makes Synapse load every event and the room's full state, messages included, on the federation
  path (see the log noise below); the re-check costs a few queries per chat and does not depend on
  the traffic. Log: `agent_marker: recheck done, N room(s) visited, M marked, K unmarked` (INFO
  when something changed, DEBUG otherwise); `unmarked ... : fewer than 2 people` per chat written.
- **Skips.** One log line (INFO, `agent_marker: skip ...`) and no Synapse warning, never another
  member as sender: the inviter may not write the state (power level), has left, is suspended,
  locked, shadow-banned or deactivated (the module's send bypasses those checks, so it makes
  them), is on another server, or there is no invite on record (joined by link). A chat whose
  `service_members` exists but is not a list is skipped too and never overwritten. Such a chat
  stays unmarked. In the start sweep and the re-check an unexpected error in one chat is logged (with
  its trace) and the pass goes on with the next.
- The module never sends with a remote sender and never reacts to its own event (it has no event
  trigger).

## Configuration (`modules:` entry `inblock_agent_marker.AgentMarker`)

| Key | Default | Meaning |
|---|---|---|
| `flag_field` | `io.inblock.agent` | the profile field |
| `mark_own_rooms` | `true` | mark chats the agent created, in its own name |
| `own_room_delay_seconds` | `2` | wait before marking a chat that is just being created |
| `join_wait_seconds` | `10` | how long to wait for a join to be stored |
| `startup_delay_seconds` | `5` | delay of the start sweep |
| `recheck_interval_seconds` | `300` | how often the re-check visits the chats with a joined flagged member; `0` = off (0 to 86400) |
| `sweep_batch_size` / `sweep_pause_seconds` | `25` / `0.2` | pacing of the sweep and the re-check |

Entrypoint variables: `AGENT_MARKER_ENABLED` (off unless true), `AGENT_MARKER_FLAG_FIELD`,
`AGENT_MARKER_MARK_OWN_ROOMS`. A malformed value or an import failure refuses to start; the entry
is removed again when the flag is off. The homeserver row belongs to aqua-ops (RULE-OPS-001).

## Synapse internals and the log noise

The module uses eight Synapse-internal dependencies, listed at the top of `module.py` and kept
there only. They are why the suite is a step of the Synapse bump procedure
(`patches/synapse/README.md`, rule 4; `synapse-modules/run-tests.sh`, also with `--postgres`).

It does not register `on_new_event`. With that callback registered, Synapse 1.165.0 logs two
logcontext WARNINGs per state event from its own dispatcher (the request that sent the event has
finished by the time the dispatcher awaits the store); a callback cannot avoid it. The module uses
Synapse's join notification instead, which arrives before the join event is stored, so it waits
for the `room_memberships` row. `LogNoiseTestCase` runs one scenario bare, with the module and with
a do-nothing `on_new_event` callback (control) on the same server and counts WARNING lines.

## What it cannot do

A chat is skipped when the inviter may not write the state; an account that flags itself wrongly is
listed in every chat it is in and stays listed (the re-check takes flagged entries out only in chats
below two people). A chat whose inviter has left, with the agent and one person remaining, keeps its
entry until someone with the power writes it, because the writer rule never picks another member. The
re-check lags a membership change by up to `recheck_interval_seconds` where no hook fires (the leave
case, remote arrivals, admin invites). The Aqua guest policy
module sees the module's event like any other (`check_event_allowed`); the suite loads both.
