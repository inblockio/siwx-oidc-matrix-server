# pion/turn vendored patches: the registry

This directory is the complete, canonical list of every modification we apply to
pion/turn (the embedded TURN server built into livekit-server, which this repository
builds). `dockerfiles/Dockerfile.livekit` fetches upstream at a pinned commit, applies
exactly the patches listed here with `git apply`, in file name order, runs the patch's
own tests in the patched tree, and replaces the module requirement for that build, so
**a patch that stops applying fails the image build loudly**, never silently at
runtime.

The rules are the same as `patches/livekit/README.md`: every entry states *what*,
*why*, the *evidence*, its *upstream status* and its *retirement condition*, and only
POLICY is permanent. pion/turn is MIT, like this repository's other vendored
dependencies; a file a patch adds is Apache-2.0 compatible as a modification (see
`NOTICE`).

**Bump procedure** (every change of `PION_TURN_TAG`/`PION_TURN_COMMIT` in
`dockerfiles/Dockerfile.livekit`): dry-run each patch against the new tag, then run
the patch tests in the patched tree (no Go on the host needed; the builder's toolchain
image is the one the Dockerfile pins):

```bash
d=$(mktemp -d -p ~/.cache) && git -C "$d" init -q && git -C "$d" fetch -q --depth 1 \
  https://github.com/pion/turn "refs/tags/<new tag>" && git -C "$d" checkout -q FETCH_HEAD \
  && git -C "$d" apply --check "$PWD/patches/pion-turn/0001-downlink-padding.patch" && echo OK
# then, in $d with the patch applied:
podman run --rm -v "$d":/src -w /src -e GOTOOLCHAIN=local <golang image of the Dockerfile> \
  go test -count=1 ./internal/allocation/ ./internal/server/ .
```

## 1. `0001-downlink-padding.patch`

**What.** Per-allocation fixed-size downlink padding for the embedded TURN server.
`ServerConfig.DownlinkPadTargetHandler` is invoked during `Allocate` after
`MESSAGE-INTEGRITY` authentication and quota checks succeed, receiving the
authenticated STUN `USERNAME`, `userID`, `realm`, and `srcAddr`, and returning an
immutable per-allocation padding target in bytes (`<= 0` disables padding, giving exact
upstream ChannelData / Data indication behaviour). For allocations with a positive
target, every permitted media packet the server relays *to that client* is sent as a
STUN Data indication padded up to that many bytes, so the message sizes that client's
connection carries do not reveal call media (audio is normally ~200-byte packets at
50 Hz, video ~1200-byte bursts). Non-padded allocations on the same TURN server run
concurrently with zero padding overhead. The knob and credential opt-in live in
[`patches/livekit/0002-turn-downlink-padding.patch`](../livekit/0002-turn-downlink-padding.patch)
(`LIVEKIT_TURN_DOWNLINK_PAD_BYTES`, scoped to relay policies with
`downlink_padding: true`; unset = off).

**How.** The padding rides an unregistered STUN attribute inside the Data indication
(`stunAttrTypePadding`, 0x8070), not bytes between messages: TURN-over-TCP framing is
self-delimiting (`proto.STUNConn`), so anything between messages would corrupt the
stream, and comprehension-optional attribute types (0x8000-0xFFFF) must be ignored by
receivers that do not understand them (RFC 8489 s. 14.2), so no client change is
needed. `Allocation.downlinkPadTarget` is set by `CreateAllocationWithDownlinkPadTarget`
strictly before `packetConnHandler` starts (immutable thereafter, zero atomics in the
relay loop; `CreateAllocation` retains its upstream signature delegating with target 0).
Inside `packetConnHandler`, RFC 5766 s. 10.3 channel/permission checks always run
first (unpermitted peers are always dropped even on padded allocations). For permitted
or channel-bound peers on a padded allocation, the server sends a padded Data
indication instead of ChannelData: ChannelData's TCP framing tolerates at most 3
padding bytes (`consumeSingleTURNFrame` rounds up to 4), so it cannot be padded, while
the Data indication is the base TURN delivery every client implements. RFC 5766 s. 11.7
says the server sends a ChannelData message when a channel is bound - a deliberate
deviation for padded allocations only, accepted for the traffic-shape goal. Only
server-to-client media is padded; client-to-server messages and TURN control traffic
(allocate, refresh, permissions) are untouched.

**Why.** Per-allocation policy scoping behind `caddy-l4`: callers in UAE carrier ranges
(`config/relay-policy/ae-carriers.yaml`, `downlink_padding: true`) need fixed-size
downlink framing over TURN/TLS, while non-UAE callers (`config/relay-policy/all.yaml`,
`downlink_padding: false`) stay on TURN/TLS :443 without padding bandwidth overhead.
Because `caddy-l4` terminates TLS and proxies plaintext TCP without PROXY protocol,
`pion/turn` sees Caddy's bridge IP as `SrcAddr` for all clients, so the per-allocation
callback resolves padding from the authenticated TURN `USERNAME` rather than `SrcAddr`.
POLICY.

**Evidence.** `downlink_padding.go` (`DownlinkPadTargetHandler`), `server_config.go`,
`server.go`, `internal/server/server.go`, `internal/server/turn.go` (`handleAllocateRequest`
invokes `DownlinkPadTargetHandler` after `authenticateRequest` and `QuotaHandler`),
`internal/allocation/allocation_manager.go` (`CreateAllocationWithDownlinkPadTarget`),
`internal/allocation/allocation.go` (`packetConnHandler` permission-first per-allocation
dispatch), `internal/proto/stun_conn.go`, `internal/proto/chandata.go`. Tests:
`internal/allocation/downlink_padding_test.go` (unit padding invariants, concurrent
padded vs unpadded allocations under one `Manager` with channel-bound and permission-only
peers, and RFC 5766 s. 10.3 drop of unpermitted peers on padded allocations) and
`downlink_padding_test.go` (real `turn.NewServer` over TCP with concurrent padded and
unpadded clients sharing `127.0.0.1`, asserting exact `[1297, 1300]` padded Data
indication vs unpadded ChannelData on the wire, using `pion/stun/v4` on `pion/turn`
`v5.1.4`), run by the Dockerfile in the patched tree (`go test -count=1
./internal/allocation/ ./internal/server/ .`, also verified with `-race`).

**Upstream status.** Not filed. Upstream has no padding concept; the attribute is a
reserved-range type, but the "ignore ChannelData, send indications" deviation makes
the patch unfit for upstream as is.

**Retirement condition.** Call media stops being relayed through this TURN server
(the relay policy is retired), or upstream grows a server-side padding mechanism
that covers the same surface; then drop the patch.
