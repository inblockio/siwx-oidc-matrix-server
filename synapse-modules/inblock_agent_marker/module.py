# SPDX-License-Identifier: Apache-2.0
#
# Copyright 2026 inblock.io assets GmbH
#
# Agent marker: lists every local account that flags itself as an agent (the custom
# profile field `io.inblock.agent` = true, MSC4133) in the room state
# `io.element.functional_members` (MSC4171, key `service_members`) of each chat it is
# in, so that Element Call does not ring the agent. The state event is sent in the
# name of whoever invited the agent (the invite the agent's current join replaced); a chat
# the agent created itself is marked in the agent's own name (`mark_own_rooms`, on by
# default, the owner's answer OQ1). Chats where the inviter may not write the mark, has
# left, is suspended, locked or shadow-banned, is on another server or does not exist, and
# chats whose `service_members` is not a list, are skipped with one log line (never by
# picking another member, never by overwriting the list).
#
# Only chats that hold TWO OR MORE PEOPLE are marked (agent_call D8). Element drops the
# functional members from a chat's name and member count, so an unnamed chat of one person
# and an agent would be shown as "Empty room". "People" are the members with membership join
# or invite whose profile does not carry the flag (a remote member counts as a person: its
# profile is not ours to read). A chat below two people stays unmarked, and the mark follows
# once a second person joins or is invited (the person triggers below). A chat that drops
# below two people gets its name back: the periodic re-check takes the flagged entries out of
# the list again (entries of unflagged accounts and every other key stay).
#
# Triggers (no `on_new_event`, see "Why not on_new_event" below):
#   - a local account joins a room (Synapse's join notification): a flagged one is marked;
#     for a person, the flagged members the chat is still missing on the list are marked;
#   - a person is invited into a room (the spam checker's `user_may_invite`, which only
#     starts the work and allows the invite): same as a person's join; these two are the
#     immediate case;
#   - an account's flag goes from unset or false to true (the module marks that account's
#     existing chats: the on-flag reaction; a profile change that leaves the flag as it
#     was, such as a new display name, does nothing);
#   - the module starts (a sweep over every flagged account);
#   - every `recheck_interval_seconds` (default 300, 0 = off; a module_api looping call): the
#     re-check visits the chats that hold a joined flagged member and applies the sweep's rule,
#     for what no hook above sees: it adds the held-back mark where the chat now holds two or
#     more people (a remote person who arrived without a local invite, an invite of a server
#     admin or of the server-notices sender, which skip the spam checker) and takes the
#     flagged entries out where it holds fewer (people left, were kicked or banned, an invite
#     was rejected). It writes only on a change.
# A sweep writes only where a flagged, joined agent is missing from the list. A mark a
# person removed by hand comes back at the next start or re-check (while the chat holds two
# people); the flag is the truth.
#
# Contract: docs/agent-marker.md. Tests: synapse-modules/inblock_agent_marker_tests, run
# by synapse-modules/run-tests.sh against Synapse at the tag the Dockerfile pins, on
# SQLite and on Postgres.
#
# SYNAPSE-INTERNAL DEPENDENCIES. Public ModuleApi calls used: register_third_party_rules_callbacks
# (on_profile_update only), is_mine, get_room_state, create_and_send_event_into_room,
# run_db_interaction, run_as_background_process, sleep, delayed_background_call,
# looping_background_call, should_run_background_tasks, get_userinfo_by_id; register_spam_checker_callbacks
# (user_may_invite, federated_user_may_invite). Everything below can change in any release; the tests are
# a step of the Synapse bump procedure (patches/synapse/README.md, rule 4) and a bump is
# not merged while they are red. All eight are used in this file only, in the places
# marked "INTERNAL n" (looping_background_call is public ModuleApi too, for the re-check):
#   1. `api._hs.get_datastores().main.get_profile_field(UserID, field)`: the profile
#      field read (no public call reads a custom field); same call inblock_directory uses.
#   2. `synapse.event_auth.get_send_level` and `get_user_power_level`: whether the
#      inviter may write the mark, so that a skip is one module line and no Synapse
#      "Denying new event" warning.
#   3. SQL on `profiles(full_user_id, fields)`: the flagged accounts, for the start sweep.
#   4. SQL on `room_memberships(user_id, event_id, sender, membership)`: which account an
#      event id joined, and who sent a membership event.
#   5. SQL on `local_current_membership(room_id, user_id, event_id, membership)`: the rooms
#      an account is in (and the rooms that hold a flagged member, for the re-check), and its
#      current membership event.
#   6. `api._hs.get_notifier().add_new_join_in_room_callback(cb)`: the join trigger,
#      called as cb(event_id, room_id) for every new local join. (Also imported:
#      synapse.logging.context.make_deferred_yieldable, synapse.api.errors.StoreError.)
#   7. `api._hs.get_datastores().main.get_event(event_id).unsigned["replaces_state"]`: the
#      id of the state event a state event replaced (set by Synapse's state resolution when
#      the event is created or received, stored with the event). It is how the inviter is
#      found: the walk goes from the current join to the event it replaced.
#   8. SQL on `current_state_events(room_id, type, state_key, event_id)` joined with
#      `room_memberships(event_id, membership)`: the room's current members, for the count
#      of people (and, with `local_current_membership`, its flagged local members).
#
# WHY NOT on_new_event (spike limit L2). Registering any `on_new_event` callback makes
# Synapse 1.165.0 log two logcontext WARNINGs about every state event, from its own
# dispatcher: the sender's request has finished by the time the dispatcher awaits the
# store (handlers/message.py runs the notification with run_in_background and does not
# wait for it), and a callback is the only thing that makes the dispatcher do that
# await. A callback cannot prevent it, so the module does not register one. The join
# notification (INTERNAL 6) arrives synchronously, before the join event is stored, so
# the module waits for the row in `room_memberships` (it also tells which account
# joined) and then works in its own background process. The test suite counts the log
# lines with the module loaded against not loaded (LogNoiseTestCase).
#
# WHY A TIMER FOR THE MEMBERSHIP CHANGES NO HOOK SEES. The one hook that sees every membership
# change is on_new_event, and it makes Synapse load every event and the room's full current
# state, messages included, awaited inline on the federation path: too much for a cosmetic
# rule. The re-check is one pass over the chats that hold a joined flagged member (a few
# queries each, paced like the sweep), so the price does not depend on the traffic.

import json
import logging
from dataclasses import dataclass
from collections.abc import Awaitable, Callable
from typing import Any

from twisted.internet import defer

from synapse.api.errors import StoreError
from synapse.event_auth import get_send_level, get_user_power_level
from synapse.logging.context import PreserveLoggingContext, make_deferred_yieldable
from synapse.module_api import NOT_SPAM, ModuleApi
from synapse.module_api.errors import ConfigError, SynapseError
from synapse.types import UserID

logger = logging.getLogger(__name__)

FM_TYPE = "io.element.functional_members"
DEFAULT_FLAG_FIELD = "io.inblock.agent"
# Most profile-change joins the inviter walk steps over before it gives up (and skips).
MAX_WALK = 1000


@dataclass
class AgentMarkerConfig:
    flag_field: str = DEFAULT_FLAG_FIELD
    # OQ1, answered a: a chat the agent created itself is marked in the agent's own name.
    mark_own_rooms: bool = True
    # How long a freshly created chat is left alone before the agent's own mark is
    # written: room creation sends its initial events one after the other.
    own_room_delay_seconds: float = 2.0
    # How long to wait for a join event to be stored after Synapse announced it.
    join_wait_seconds: float = 10.0
    startup_delay_seconds: float = 5.0
    # How often the re-check visits the chats that hold a joined flagged member; 0 turns it off.
    recheck_interval_seconds: float = 300.0
    sweep_batch_size: int = 25
    sweep_pause_seconds: float = 0.2


def _num(config: dict[str, Any], key: str, default: float, low: float, high: float) -> float:
    value = config.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ConfigError(f"{key}: expected a number from {low} to {high}")
    return float(value)


def _is_true(value: Any) -> bool:
    # JSON true: Postgres hands back True, SQLite's JSON_EXTRACT hands back 1 (DD9).
    return value is True or (type(value) is int and value == 1)


class AgentMarker:
    def __init__(self, config: AgentMarkerConfig, api: ModuleApi):
        self._cfg = config
        self._api = api
        self._locks: dict[str, defer.DeferredLock] = {}
        self._skipped: set[tuple[str, str]] = set()  # one log line per chat and agent and process
        self._few_people = 0  # marks held back for a chat of fewer than two people (the sweep reports it)
        # Accounts known to have the flag set: seeded by the start sweep, kept by profile updates, rebuilt by
        # each re-check. The visit list only: whether an account is flagged is read from its profile.
        self._flagged: set[str] = set()
        api.register_third_party_rules_callbacks(on_profile_update=self.on_profile_update)
        api.register_spam_checker_callbacks(
            user_may_invite=self._user_may_invite, federated_user_may_invite=self._federated_user_may_invite
        )
        # INTERNAL 6
        api._hs.get_notifier().add_new_join_in_room_callback(self._on_join_announced)
        if api.should_run_background_tasks():
            api.delayed_background_call(
                int(config.startup_delay_seconds * 1000), self.sweep, desc="agent_marker_start"
            )
            if config.recheck_interval_seconds > 0:
                # Public ModuleApi call: it wraps every run in a background process of its own
                # (a fresh logcontext) and does not start a run before the last one has finished.
                api.looping_background_call(
                    self.recheck, config.recheck_interval_seconds * 1000, desc="agent_marker_recheck"
                )

    @staticmethod
    def parse_config(config: dict[str, Any]) -> AgentMarkerConfig:
        if not isinstance(config, dict):
            raise ConfigError("config: expected a mapping")
        known = {
            "flag_field", "mark_own_rooms", "own_room_delay_seconds", "join_wait_seconds",
            "startup_delay_seconds", "recheck_interval_seconds", "sweep_batch_size", "sweep_pause_seconds",
        }
        unknown = sorted(set(config) - known)
        if unknown:
            raise ConfigError("unknown setting(s): " + ", ".join(unknown))
        flag = config.get("flag_field", DEFAULT_FLAG_FIELD)
        if not isinstance(flag, str) or not flag:
            raise ConfigError("flag_field: expected a non-empty string")
        own = config.get("mark_own_rooms", True)
        if not isinstance(own, bool):
            raise ConfigError("mark_own_rooms: expected true or false")
        return AgentMarkerConfig(
            flag_field=flag,
            mark_own_rooms=own,
            own_room_delay_seconds=_num(config, "own_room_delay_seconds", 2.0, 0, 60),
            join_wait_seconds=_num(config, "join_wait_seconds", 10.0, 1, 120),
            startup_delay_seconds=_num(config, "startup_delay_seconds", 5.0, 0, 600),
            recheck_interval_seconds=_num(config, "recheck_interval_seconds", 300.0, 0, 86400),
            sweep_batch_size=int(_num(config, "sweep_batch_size", 25, 1, 1000)),
            sweep_pause_seconds=_num(config, "sweep_pause_seconds", 0.2, 0, 10),
        )

    # ---- triggers --------------------------------------------------------------

    def _on_join_announced(self, event_id: str, room_id: str) -> None:
        # Synchronous and called before the join event is stored: only start the work.
        if self._api.should_run_background_tasks():
            self._api.run_as_background_process(
                "agent_marker_join", self._after_join, event_id, room_id
            )

    async def _user_may_invite(self, inviter: str, invitee: str, room_id: str) -> Any:
        # Never refuses: it only starts the work (a person invited may be the chat's second).
        self._on_invite_announced(room_id, invitee)
        return NOT_SPAM

    async def _federated_user_may_invite(self, event: Any) -> Any:
        self._on_invite_announced(event.room_id, event.state_key)
        return NOT_SPAM

    def _on_invite_announced(self, room_id: str, invitee: str) -> None:
        if self._api.should_run_background_tasks():
            self._api.run_as_background_process("agent_marker_invite", self._after_invite, room_id, invitee)

    async def on_profile_update(self, user_id: str, _p: Any, _a: bool, deactivation: bool) -> None:
        if deactivation or not self._api.should_run_background_tasks():
            return
        if self._api.is_mine(user_id):
            self._api.run_as_background_process("agent_marker_profile", self._profile_changed, user_id)

    async def _profile_changed(self, user_id: str) -> None:
        # The on-flag reaction runs when the flag goes from unset or false to true, not on
        # every profile change: a mark a room admin removed stays removed after a new
        # display name (DD4, H3). The check and the add have no await between them.
        if not await self.is_flagged(user_id):
            self._flagged.discard(user_id)
            return
        if user_id in self._flagged:
            return
        self._flagged.add(user_id)
        await self._sweep_user_safely(user_id, checked=True)

    async def _after_join(self, event_id: str, room_id: str) -> None:
        user_id = await self._wait_for_join(event_id)
        if user_id is None or not self._api.is_mine(user_id):
            return
        if await self.is_flagged(user_id):
            await self.mark(room_id, user_id, checked=True, fresh=True)
        else:
            await self._people_arrived(room_id)

    async def _after_invite(self, room_id: str, invitee: str) -> None:
        if not self._flagged or await self.is_flagged(invitee):
            return
        # Wait for the invite to be stored: the spam checker runs before the event exists.
        waited, step = 0.0, 0.05
        while await self._membership_of(room_id, invitee) != "invite":
            if waited >= self._cfg.join_wait_seconds:
                logger.debug("agent_marker: invite of %s to %s was not stored in time", invitee, room_id)
                return
            await self._api.sleep(step)
            waited += step
            step = min(step * 2, 2.0)
        await self._people_arrived(room_id)

    async def _people_arrived(self, room_id: str) -> None:
        """A person joined or was invited: write the entries the chat is missing, if it now holds two."""
        for agent in await self._flagged_joined(room_id):
            try:
                await self.mark(room_id, agent)
            except Exception:
                logger.exception("agent_marker: marking %s in %s failed", agent, room_id)

    async def _wait_for_join(self, event_id: str) -> str | None:
        waited, step = 0.0, 0.05
        while True:
            row = await self._member_event(event_id)
            if row is not None:
                user_id, _sender, membership = row
                return user_id if membership == "join" else None
            if waited >= self._cfg.join_wait_seconds:
                logger.debug("agent_marker: join event %s was not stored in time", event_id)
                return None
            await self._api.sleep(step)
            waited += step
            step = min(step * 2, 2.0)

    # ---- reads -----------------------------------------------------------------

    async def is_flagged(self, user_id: str) -> bool:
        # INTERNAL 1
        store = self._api._hs.get_datastores().main
        try:
            value = await store.get_profile_field(UserID.from_string(user_id), self._cfg.flag_field)
        except (StoreError, SynapseError):
            return False  # no profile, or an id that does not parse
        return _is_true(value)

    async def _member_event(self, event_id: str) -> tuple[str, str, str] | None:
        """(user_id, sender, membership) of a stored membership event, else None."""

        def txn(t: Any) -> tuple[str, str, str] | None:
            # INTERNAL 4
            t.execute("SELECT user_id, sender, membership FROM room_memberships WHERE event_id = ?", (event_id,))
            row = t.fetchone()
            return (row[0], row[1], row[2]) if row else None

        return await self._api.run_db_interaction("agent_marker_event", txn)

    async def _membership_of(self, room_id: str, user_id: str) -> str | None:
        def txn(t: Any) -> str | None:
            # INTERNAL 8
            t.execute(
                "SELECT m.membership FROM current_state_events c JOIN room_memberships m ON m.event_id = c.event_id"
                " WHERE c.room_id = ? AND c.type = 'm.room.member' AND c.state_key = ?",
                (room_id, user_id),
            )
            row = t.fetchone()
            return row[0] if row else None

        return await self._api.run_db_interaction("agent_marker_membership", txn)

    async def _flagged_joined(self, room_id: str) -> list[str]:
        """The joined local members of the room that are known to be flagged (the seeded set)."""
        flagged = sorted(self._flagged)
        if not flagged:
            return []

        def txn(t: Any) -> list[str]:
            # INTERNAL 5
            out: list[str] = []
            for i in range(0, len(flagged), 500):
                chunk = flagged[i : i + 500]
                t.execute(
                    "SELECT user_id FROM local_current_membership WHERE room_id = ? AND membership = 'join'"
                    " AND user_id IN (%s)" % ",".join("?" * len(chunk)),
                    (room_id, *chunk),
                )
                out.extend(r[0] for r in t.fetchall())
            return out

        return await self._api.run_db_interaction("agent_marker_flagged_in_room", txn)

    async def flagged_rooms(self) -> list[str]:
        """The rooms that hold a joined member of the known flagged accounts (the re-check's visit list)."""
        flagged = sorted(self._flagged)
        if not flagged:
            return []

        def txn(t: Any) -> list[str]:
            # INTERNAL 5
            out: set[str] = set()
            for i in range(0, len(flagged), 500):
                chunk = flagged[i : i + 500]
                t.execute(
                    "SELECT DISTINCT room_id FROM local_current_membership WHERE membership = 'join'"
                    " AND user_id IN (%s)" % ",".join("?" * len(chunk)),
                    tuple(chunk),
                )
                out.update(r[0] for r in t.fetchall())
            return sorted(out)

        return await self._api.run_db_interaction("agent_marker_flagged_rooms", txn)

    async def _is_flagged_account(self, uid: str) -> bool:
        """True for an account that carries the flag now: the profile decides, never the set of known accounts.

        A remote account never does (not ours to read); an entry that is not a string (a hand-written list)
        is not an account.
        """
        return isinstance(uid, str) and self._api.is_mine(uid) and await self.is_flagged(uid)

    async def holds_two_people(self, room_id: str) -> bool:
        """True when at least two members (join or invite) are not flagged accounts (D8)."""

        def txn(t: Any) -> list[str]:
            # INTERNAL 8
            t.execute(
                "SELECT c.state_key FROM current_state_events c JOIN room_memberships m ON m.event_id = c.event_id"
                " WHERE c.room_id = ? AND c.type = 'm.room.member' AND m.membership IN ('join', 'invite')",
                (room_id,),
            )
            return [r[0] for r in t.fetchall()]

        people = 0
        for uid in await self._api.run_db_interaction("agent_marker_people", txn):
            if await self._is_flagged_account(uid):
                continue
            people += 1
            if people >= 2:
                return True
        return False

    async def _current_membership_event(self, room_id: str, user_id: str) -> tuple[str, str] | None:
        def txn(t: Any) -> tuple[str, str] | None:
            # INTERNAL 5
            t.execute(
                "SELECT event_id, membership FROM local_current_membership WHERE room_id = ? AND user_id = ?",
                (room_id, user_id),
            )
            row = t.fetchone()
            return (row[0], row[1]) if row else None

        return await self._api.run_db_interaction("agent_marker_current", txn)

    async def _replaced_event(self, event_id: str) -> str | None:
        # INTERNAL 7
        event = await self._api._hs.get_datastores().main.get_event(event_id, allow_none=True)
        replaced = event.unsigned.get("replaces_state") if event is not None else None
        return replaced if isinstance(replaced, str) else None

    async def inviter_of(self, room_id: str, user_id: str) -> str | None:
        """The sender of the invite that the account's current stay started with, else None.

        The walk starts at the account's current join and follows the event each one
        replaced, through the joins that are profile changes, to the first membership event
        that is not a join. If that event is an invite its sender is the inviter; a leave,
        ban or knock means the account came in some other way, and an invite from an earlier
        stay is never reached. No stream ordering is compared (backfilled events have
        negative ones). A chain that breaks (an event not stored, no replaced event) gives
        None, which the caller skips with a log line.
        """
        current = await self._current_membership_event(room_id, user_id)
        if current is None or current[1] != "join":
            return None
        event_id = current[0]
        for _ in range(MAX_WALK):
            replaced = await self._replaced_event(event_id)
            if replaced is None:
                return None
            row = await self._member_event(replaced)
            if row is None or row[0] != user_id:
                return None
            if row[2] == "join":
                event_id = replaced
                continue
            return row[1] if row[2] == "invite" else None
        return None

    async def flagged_accounts(self) -> list[str]:
        needle = '%"' + self._cfg.flag_field + '"%'

        def txn(t: Any) -> list[tuple[str, Any]]:
            # INTERNAL 3. The text match is a pre-filter that works on both engines
            # (SQLite keeps the JSON as text, Postgres as JSONB); the value is read in Python.
            t.execute(
                "SELECT full_user_id, fields FROM profiles WHERE fields IS NOT NULL"
                " AND CAST(fields AS TEXT) LIKE ?",
                (needle,),
            )
            return list(t.fetchall())

        out = []
        for uid, fields in await self._api.run_db_interaction("agent_marker_flagged", txn):
            fields = json.loads(fields) if isinstance(fields, str) else fields
            if isinstance(fields, dict) and _is_true(fields.get(self._cfg.flag_field)):
                out.append(uid)
        return out

    async def joined_rooms(self, user_id: str) -> list[str]:
        def txn(t: Any) -> list[str]:
            # INTERNAL 5
            t.execute(
                "SELECT room_id FROM local_current_membership WHERE user_id = ? AND membership = 'join'",
                (user_id,),
            )
            return [r[0] for r in t.fetchall()]

        return await self._api.run_db_interaction("agent_marker_rooms", txn)

    # ---- writes ----------------------------------------------------------------

    async def sweep(self) -> None:
        wrote = 0
        few_before = self._few_people
        accounts = await self.flagged_accounts()
        self._flagged.update(accounts)
        for uid in accounts:
            wrote += await self._sweep_user_safely(uid, checked=True, log=False)
        logger.info(
            "agent_marker: sweep done, %d room(s) written, %d room(s) skipped for fewer than 2 people",
            wrote, self._few_people - few_before,
        )

    async def _sweep_user_safely(self, user_id: str, checked: bool = False, log: bool = True) -> int:
        try:
            return await self.sweep_user(user_id, checked=checked, log=log)
        except Exception:
            logger.exception("agent_marker: sweep of %s failed", user_id)
            return 0

    async def sweep_user(self, user_id: str, checked: bool = False, log: bool = True) -> int:
        if not checked and not await self.is_flagged(user_id):
            return 0
        rooms = await self.joined_rooms(user_id)
        wrote = 0
        size = self._cfg.sweep_batch_size
        for i in range(0, len(rooms), size):
            if i:
                await self._api.sleep(self._cfg.sweep_pause_seconds)
            for room_id in rooms[i : i + size]:
                try:
                    wrote += int(await self.mark(room_id, user_id, checked=True))
                except Exception:
                    # One chat's unexpected error must not stop the sweep of the others.
                    logger.exception("agent_marker: marking %s in %s failed", user_id, room_id)
        if log:
            logger.info("agent_marker: %s swept, %d room(s) written", user_id, wrote)
        return wrote

    async def recheck(self) -> None:
        """The periodic pass: the sweep's rule over every chat that holds a joined flagged member.

        Two or more people: the flagged members missing from the list are written (`mark`).
        Fewer: the flagged entries are taken out (`unmark`). Nothing is written without a change.
        """
        # Rebuilt, not merged: an account that lost its flag drops out (also one an unflag raced with the read).
        self._flagged = set(await self.flagged_accounts())  # also the accounts flagged on another worker
        rooms = await self.flagged_rooms()
        marked = unmarked = 0
        size = self._cfg.sweep_batch_size
        for i in range(0, len(rooms), size):
            if i:
                await self._api.sleep(self._cfg.sweep_pause_seconds)
            for room_id in rooms[i : i + size]:
                try:
                    m, u = await self._recheck_room(room_id)
                    marked += m
                    unmarked += u
                except Exception:
                    # One chat's unexpected error must not stop the pass over the others.
                    logger.exception("agent_marker: re-check of %s failed", room_id)
        (logger.info if marked or unmarked else logger.debug)(
            "agent_marker: recheck done, %d room(s) visited, %d marked, %d unmarked", len(rooms), marked, unmarked
        )

    async def _recheck_room(self, room_id: str) -> tuple[int, int]:
        """(marks written, chats unmarked) for one chat: the cheap reads first, the lock only to write."""
        agents = await self._flagged_joined(room_id)
        if not agents:
            return 0, 0
        two = await self.holds_two_people(room_id)
        content, members = self._members_of(await self._api.get_room_state(room_id, [(FM_TYPE, "")]))
        if two:
            wrote = 0
            for agent in agents if members is None else [a for a in agents if a not in members]:
                wrote += int(await self.mark(room_id, agent))
            return wrote, 0
        if members and [m for m in members if await self._is_flagged_account(m)]:
            return 0, int(await self.unmark(room_id))
        return 0, 0

    async def _locked(self, room_id: str, work: Callable[..., Awaitable[bool]], *args: Any) -> bool:
        """Run `work(room_id, *args)` under the chat's lock, one writer per chat at a time."""
        lock = self._locks.setdefault(room_id, defer.DeferredLock())
        await make_deferred_yieldable(lock.acquire())
        try:
            return await work(room_id, *args)
        finally:
            # Releasing runs the next waiter's code in this call: under the sentinel context, so
            # that its own logcontext is restored on its side and ours is left as it was.
            with PreserveLoggingContext():
                lock.release()
            if not lock.locked and not lock.waiting:
                self._locks.pop(room_id, None)

    async def mark(self, room_id: str, agent: str, checked: bool = False, fresh: bool = False) -> bool:
        if not checked and not await self.is_flagged(agent):
            return False
        return await self._locked(room_id, self._mark_locked, agent, fresh)

    async def unmark(self, room_id: str) -> bool:
        return await self._locked(room_id, self._unmark_locked)

    def _skip(self, room_id: str, subject: str, why: str) -> None:
        if (room_id, subject) not in self._skipped:
            self._skipped.add((room_id, subject))
            logger.info("agent_marker: skip %s in %s: %s", subject, room_id, why)

    async def _read(self, room_id: str, agent: str) -> Any:
        keys = [(FM_TYPE, ""), ("m.room.create", ""), ("m.room.power_levels", ""), ("m.room.member", agent)]
        return await self._api.get_room_state(room_id, keys)

    @staticmethod
    def _members_of(state: Any) -> tuple[dict[str, Any], list[Any] | None]:
        """(content, listed members) of the functional-members event; members None if not a list."""
        fm = state.get((FM_TYPE, ""))
        content = dict(fm.content) if fm is not None else {}
        if "service_members" not in content:
            return content, []
        members = content["service_members"]
        return content, list(members) if isinstance(members, list) else None

    def _gate(self, room_id: str, agent: str, state: Any) -> tuple[dict[str, Any], list[Any]] | None:
        """(content, listed members) when the agent is joined and not listed yet and the list is ours, else None."""
        content, members = self._members_of(state)
        if members is None:
            # Whatever a person put there is not ours to replace (DD5: merge and keep).
            self._skip(room_id, agent, "service_members is not a list")
            return None
        if agent in members:
            return None
        me = state.get(("m.room.member", agent))
        if me is None or me.membership != "join":
            return None
        return content, members

    async def _writer(self, room_id: str, agent: str, state: Any) -> tuple[str | None, str]:
        """(sender, "") of the state event written for this agent, else (None, why not).

        The inviter of the agent; a chat the agent created itself is written in its own name
        (`mark_own_rooms`). The writer must be local, joined, not suspended, locked,
        shadow-banned or deactivated, and have the power to send the event. `state` must hold
        the create event and the power levels; the writer's membership is read into it.
        """
        sender = await self.inviter_of(room_id, agent)
        create = state.get(("m.room.create", ""))
        if sender is None and self._cfg.mark_own_rooms and create is not None and create.sender == agent:
            sender = agent
        if sender is None:
            return None, "no invite on record"
        if not self._api.is_mine(sender):
            return None, "inviter is remote"
        state.update(await self._api.get_room_state(room_id, [("m.room.member", sender)]))
        inv = state.get(("m.room.member", sender))
        if inv is None or inv.membership != "join":
            return None, "inviter not joined"
        # INTERNAL 2
        need = get_send_level(FM_TYPE, "", state.get(("m.room.power_levels", "")))
        if get_user_power_level(sender, state) < need:
            return None, "inviter below power %d" % (need,)
        # The send bypasses the account checks a client request goes through.
        info = await self._api.get_userinfo_by_id(sender)
        if info is None or info.is_deactivated or info.suspended or info.locked or info.is_shadow_banned:
            return None, "inviter is suspended, locked, shadow-banned or deactivated"
        return sender, ""

    async def _mark_locked(self, room_id: str, agent: str, fresh: bool) -> bool:
        state = await self._read(room_id, agent)
        got = self._gate(room_id, agent, state)
        if got is None:
            return False
        content, members = got
        create = state.get(("m.room.create", ""))
        if fresh and self._cfg.mark_own_rooms and create is not None and create.sender == agent \
                and self._cfg.own_room_delay_seconds > 0:
            # The chat is being created: let its initial events land first (the creator's invites
            # among them, which arrive after its join), then read again and count the people.
            await self._api.sleep(self._cfg.own_room_delay_seconds)
            state = await self._read(room_id, agent)
            got = self._gate(room_id, agent, state)
            if got is None:
                return False
            content, members = got
        if not await self.holds_two_people(room_id):
            # Not a skip line: the mark follows when a second person joins or is invited (D8).
            self._few_people += 1
            logger.debug("agent_marker: %s in %s waits for a second person", agent, room_id)
            return False
        sender, why = await self._writer(room_id, agent, state)
        if sender is None:
            self._skip(room_id, agent, why)
            return False
        content["service_members"] = members + [agent]
        try:
            await self._api.create_and_send_event_into_room(
                {"type": FM_TYPE, "state_key": "", "room_id": room_id, "sender": sender, "content": content}
            )
        except SynapseError as e:
            self._skip(room_id, agent, "refused %s" % (e.code,))
            return False
        logger.info("agent_marker: marked %s in %s as %s", agent, room_id, sender)
        return True

    async def _unmark_locked(self, room_id: str) -> bool:
        """Take the flagged entries out of the list while the chat holds fewer than two people (D8)."""
        if await self.holds_two_people(room_id):
            return False
        agents = await self._flagged_joined(room_id)
        keys = [(FM_TYPE, ""), ("m.room.create", ""), ("m.room.power_levels", "")]
        state = await self._api.get_room_state(room_id, keys)
        content, members = self._members_of(state)
        if not members:
            return False  # no list, a list that is not ours, or nothing on it
        gone = [m for m in members if await self._is_flagged_account(m)]
        if not gone:
            return False
        # The same writer rule as the mark: the inviter of one of the agents in the chat (or the
        # agent itself in its own chat). The first one that qualifies sends; none: one log line.
        sender, why = None, "no flagged member is joined"
        for agent in agents:
            sender, why = await self._writer(room_id, agent, state)
            if sender is not None:
                break
        if sender is None:
            self._skip(room_id, "unmarking", why)
            return False
        # The writer lookup awaited: decide again on what the chat holds now (a remote arrival and an
        # admin's invite run no hook of ours, a person may have edited the list), then send.
        if await self.holds_two_people(room_id):
            return False
        content, members = self._members_of(await self._api.get_room_state(room_id, [(FM_TYPE, "")]))
        if not members:
            return False
        gone = [m for m in members if await self._is_flagged_account(m)]
        if not gone:
            return False
        # Entries of unflagged accounts (and of accounts on other servers) and every other key stay.
        content["service_members"] = [m for m in members if m not in gone]
        try:
            await self._api.create_and_send_event_into_room(
                {"type": FM_TYPE, "state_key": "", "room_id": room_id, "sender": sender, "content": content}
            )
        except SynapseError as e:
            self._skip(room_id, "unmarking", "refused %s" % (e.code,))
            return False
        logger.info("agent_marker: unmarked %s in %s as %s: fewer than 2 people", ", ".join(gone), room_id, sender)
        return True
