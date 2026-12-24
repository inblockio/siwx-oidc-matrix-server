# livekit-server vendored patches: the registry

This directory is the **complete, canonical list of every modification we apply to
upstream livekit-server** (livekit/livekit, the SFU and embedded TURN server behind
MatrixRTC calls). `dockerfiles/Dockerfile.livekit` is the single build source of our own
image. It fetches upstream at a pinned commit and applies exactly the patches listed here
with `git apply`, in file name order, so **a patch that stops applying fails the image
build loudly**, never silently at runtime. The tests a patch carries run in the builder
stage, so a red test fails the build too.

The rules are the same as `patches/element-web/README.md`: every entry states *what*,
*why*, the *evidence*, its *upstream status* and its *retirement condition*. Behavioral
patches name their tests. Classifications are UPSTREAM DEFECT, UPSTREAM-TRACKED and
POLICY; only POLICY is permanent. livekit-server is Apache-2.0, like this repository; a
file a patch adds is Apache-2.0 too (see `NOTICE`).

**Bump procedure** (every change of `LIVEKIT_TAG`/`LIVEKIT_COMMIT` in the Dockerfile, and
the two `FROM` lines, which follow upstream's own Dockerfile at the new tag): dry-run each
patch against the new commit, then run the patch tests and upstream's service tests on the
patched tree (no Go on the host needed; the golang image is the one the Dockerfile pins):

```bash
d=$(mktemp -d -p ~/.cache) && git -C "$d" init -q && git -C "$d" fetch -q --depth 1 \
  https://github.com/livekit/livekit "refs/tags/<new tag>" && git -C "$d" checkout -q FETCH_HEAD \
  && for p in patches/livekit/*.patch; do git -C "$d" apply --check "$PWD/$p" && echo "OK $p"; done
# then, in $d with the patches applied:
podman run --rm -v "$d":/src -w /src -e GOTOOLCHAIN=local <golang image of the Dockerfile> \
  go test -count=1 ./pkg/service/... -args -docker=false
```

**Shipping.** The image is built by `dockerfiles/Dockerfile.livekit` and published by the
CI build-and-push matrix as `ghcr.io/inblockio/siwx-oidc-matrix-server/livekit-server`.
`docker-compose.yml` defaults `LIVEKIT_IMAGE_REF` to it; a deployment that pins
`LIVEKIT_IMAGE_REF` to the stock `livekit/livekit-server` image runs without these patches
(the relay policy is then ignored, calls work as before).

## 1. `0001-relay-policy.patch`

**What.** A relay policy: a client whose address falls in a configured IP range gets
relay-only ICE over TURN/TLS on :443 from the first second of a join or resume. Ranges come
from a directory of YAML files, one file per policy (a country or a carrier group), named by
`LIVEKIT_RELAY_POLICY_DIR`. Unset, the server behaves exactly as upstream. The patch adds
`pkg/service/relaypolicy.go` (loader, matcher, hot reload, TURN guard) and a small change in
`pkg/service/roommanager.go`: the policy at construction, the match in `getIceConfigForAddr`,
and `resumeICEForAddr` for a resume (keeping upstream `setIceConfig`, `getIceConfig`, and
`resumeICE` signatures unchanged).

**How.** It reuses upstream's own fallback: after ICE failures upstream caches an
`ICEConfig` with `PreferenceSubscriber = ICT_TLS` for the participant, and on the next join
`iceServersForParticipant(..., tlsOnly)` hands out only `turns:<turn.domain>:443` and the
participant's `ClientConfiguration.ForceRelay` becomes `ENABLED`. The patch returns that
config up front for a matching address. A join matches the address it comes from. A resume
matches the address the client resumes from (not the join address, so moving onto a listed
network mid-call counts), via `resumeICEForAddr` inside `Room.ResumeParticipant`'s
`resolveICE` callback, so the ICE config is applied before `ReconnectResponse` is built
(`ClientConfiguration.ForceRelay` follows the applied config). A resume that does not match
falls through to upstream's learned `iceConfigCache` and `supportedCandidateProtocol`
preference, so a client that fell back to TURN/TLS on its own keeps what it was told. Every livekit-client honours `forceRelay`
(`iceTransportPolicy: 'relay'`) and the server's ICE servers; Element Call (in Element Web,
in Element X, and as aqua-meet's fork) never overrides either, so one server patch covers
every client. The address is LiveKit's `ClientInfo.Address` (`GetClientIP`:
`CF-Connecting-IP`, then `X-Forwarded-For`, of which the first element counts, then
`X-Real-IP`, then the TCP peer). The proxy must not pass a client-supplied
`X-Forwarded-For` through unless it is a trusted hop; a forged header can only force relay
for the forger, which costs TURN bandwidth and nothing else.

**File format and reload.** `name` (required, unique), `description`, `asns` (input for
`scripts/relay-policy-refresh`, not matched), optional `downlink_padding` (boolean,
defaults to `false`), `manual_prefixes` and `prefixes` (CIDRs, IPv4 and IPv6;
IPv4-mapped IPv6 addresses match IPv4 ranges). `MatchPolicy` evaluates all loaded policy
files without short-circuiting so a catch-all file (`all.yaml`, `downlink_padding: false`)
can never shadow a carrier file (`ae-carriers.yaml`, `downlink_padding: true`) regardless
of filename order; `DownlinkPadding` is true if any matching policy sets it. Unknown
keys, a non-boolean `downlink_padding`, a bad CIDR, a missing or duplicate name or an
unreadable directory stop the server at startup. A server without embedded TURN and its
TLS leg (`turn.enabled`, `turn.domain`, `turn.tls_port`) ignores the policy with a
warning, because forced relay without a TURN/TLS server would leave a matching client
with no candidate at all. The directory is re-checked at most every 30 s on a join; a
change of the file set or of a file's content is loaded without a restart, and a reload
that fails keeps the previous policy and logs at error level. A match logs
`relay policy matched` with `policy`, `policies`, and `downlinkPadding` (never the raw
address).

**Why.** Some carriers filter UDP media (VoIP blocking): ICE then either fails slowly
before reaching TURN/TLS, or a UDP path connects and is cut later. Team members abroad on
such networks need calls that work from the start, and all callers default to TURN/TLS
:443 via `all.yaml`, with per-policy `downlink_padding` opt-in for UAE carriers. POLICY.

**Evidence.** Mechanism: `pkg/service/roommanager.go` (`getIceConfigForAddr`,
`resumeICEForAddr`, `iceServersForParticipant`), `pkg/rtc/room.go` (`ResumeParticipant`
`resolveICE` callback), `pkg/rtc/transportmanager.go` (`SetICEConfig`, ForceRelay) at
v1.14.1; livekit-client 2.22.3 `src/room/RTCEngine.ts` (iceServers, forceRelay). Tests:
`pkg/service/relaypolicy_test.go` (matching for IPv4, IPv6, mapped, zones, ports and
forwarded lists; `downlink_padding` true/false/omitted and non-bool startup errors;
multi-policy non-shadowing in both filename orders; hot reload on added, changed,
toggled `downlink_padding`, broken, fixed and removed files; `PaddedPolicyNames`; the
TURN/TLS guard; `getIceConfig` / `getIceConfigForAddr` with and without a match, cached
config and client preference fallback, and resume address override; `resumeICEForAddr`
applying `ICT_TLS` before the response and preserving learned/requested fallback on
non-match), run by the Dockerfile alongside upstream's `roommanager_token_test.go`,
which also loads this repository's `config/relay-policy/` (`TestRelayPolicyValidateDir`,
asserting `all-clients` has `downlink_padding: false`, `ae-carriers` has
`downlink_padding: true`, UAE IP matches padded, and non-UAE IP matches unpadded).

**Upstream status.** Not filed. Upstream has no per-address client configuration
(`clientconfiguration.StaticConfigurations` is compiled in and matches client metadata).

**Retirement condition.** Upstream gains a configurable way to force relay or TLS-only
ICE for clients by address range; then move the policy files to it and drop the patch.

## 2. `0002-turn-downlink-padding.patch`

**What.** Policy-scoped fixed-size TURN downlink padding: `LIVEKIT_TURN_DOWNLINK_PAD_BYTES`
sets the target size, in bytes, applied ONLY to allocations whose caller matched a relay
policy with `downlink_padding: true` (e.g. `config/relay-policy/ae-carriers.yaml`),
while all non-matching callers (including `config/relay-policy/all.yaml`, which sets
`downlink_padding: false`) stay on TURN/TLS :443 with normal unpadded ChannelData.
Unset or empty disables padding for everyone; setting `LIVEKIT_TURN_DOWNLINK_PAD_BYTES`
without an active relay policy (or with no `downlink_padding: true` policy) fails safe
to unpadded and logs a startup warning. A set but invalid value (not a number, outside
64-60000) stops the server at startup. The wire-level per-allocation padding lives in
[`patches/pion-turn/0001-downlink-padding.patch`](../pion-turn/README.md).

**How.** Because `caddy-l4` terminates TLS and proxies plaintext TCP without PROXY
protocol, the embedded TURN server sees Caddy's Docker bridge IP as `SrcAddr`, never the
caller's real IP. Instead, `RoomManager` evaluates `RelayPolicy.MatchPolicy(addr)` using
LiveKit's real client address (`ClientInfo.Address` on join, `pi.Client.GetAddress()` on
resume/roam) and mints credentials via `TURNAuthHandler.createTurnCredentials`: unpadded
callers get the exact upstream 3-part format (`<apiKey>|<pID>|<expiry>`, password from
`<secret>|<pID>|<expiry>`), preserving 100% compatibility with `scripts/turnprobe` and
external probes; padded callers get a 4-part format (`<apiKey>|<pID>|<expiry>|pad`,
password from `<secret>|<pID>|<expiry>|pad`) that cryptographically binds `|pad` to
`MESSAGE-INTEGRITY` so a client cannot strip or forge padding without the API secret.
`TURNAuthHandler.HandleAuth` accepts both 3-part and 4-part `|pad` usernames while
returning the same `userID = string(pID)` — where `iceServersForParticipantForAddr` passes
upstream v1.14.1's cross-rejoin `turnQuotaPrincipal(apiKey, roomName, participant.Identity())`
(LiveKit PR #5335) so padded and unpadded credentials for the same participant share one
per-user allocation quota bucket across roaming and rejoins — and keeping
expired-`Allocate` rejection vs expired non-`Allocate` refresh semantics. `NewTurnServer`
wires `serverConfig.DownlinkPadTargetHandler = newTurnDownlinkPadTargetHandler(padBytes)`
which resolves the per-allocation target from the authenticated username and logs only
opaque `participantID`, `downlinkPadding`, and `downlinkPadBytes` (no raw IP, API key,
username, or secret).

**Why.** Tim ruling D59: keep TURN/TLS :443 default for all callers, while turning
1300-byte fixed-size downlink padding on only for UAE callers so non-UAE callers do not
pay padding overhead on every audio packet. POLICY.

**Evidence.** `pkg/service/turnpad.go`, `pkg/service/turn.go` (`NewTurnServer`,
`TURNAuthHandler.HandleAuth` on `pion/stun/v4` alongside upstream `StrictAddressFamily`,
`turnPermissionBudget`, and `turnQuotaPrincipal`), `pkg/service/roommanager.go`
(`NewLocalRoomManager`, `resumeICEForAddr`, `shouldPadParticipantDownlink`,
`iceServersForParticipantForAddr`, `relayPolicyIceConfig` effective
`downlinkPadding` log). Tests: `pkg/service/turnpad_test.go`
(`TestParseTurnDownlinkPadEnv`; `TestTurnDownlinkPadCredentialsAndAuth` covering 3-part
compat, 4-part auth, quota `userID`, expired Allocate vs non-Allocate, tamper resistance,
and malformed usernames; `TestTurnDownlinkPadRoomManagerJoinAndResume` covering UAE and
non-UAE joins, non-UAE↔UAE roaming on resume, cross-rejoin `turnQuotaPrincipal` quota
sharing between padded and unpadded credentials, env-unset disable, and nil-policy
fail-safe; `TestTurnDownlinkPadRelayPolicyMatchLog` verifying `relayPolicyIceConfig` logs
effective `downlinkPadding` gated on `turnDownlinkPadBytes > 0`;
and `TestTurnDownlinkPadEndToEndMixedAllocations` running a real `NewTurnServer` over
loopback TCP with concurrent UAE padded, Germany unpadded, `turnprobe` 3-part, and
tampered clients sharing `127.0.0.1`), run by the Dockerfile (`TestTurnDownlinkPad*`,
`TestTURNAuthHandler*`, `TestTURNQuotaPrincipal*`, `TestTURNPermissionBudget*`) and
verified with `-race` at v1.14.1.

**Upstream status.** Not filed. Upstream has no such setting.

**Retirement condition.** The pion/turn padding patch is retired (see its entry); then
this knob goes with it.

## 3. `0003-turn-relay-local-delivery.patch`

**What.** A relayed TURN write that targets this host's own mapped address
(its public or 1:1-NAT IP, what the SFU advertises with `use_external_ip`) on
an RTC media port is delivered on one of this host's interface addresses
instead, so it never leaves the host; and, symmetrically, an inbound relay
packet from that interface address on a media port is presented to the TURN
allocation as coming from the mapped address the write targeted. Without the
outbound rewrite, such a write hairpins out of the container to the host's
**published** port for the media range (docker-proxy), and that publish cannot
be closed while relayed calls must work: a client's relayed ICE checks address
the SFU's advertised candidate (mapped IP, media port), and with the
catch-all relay policy every client is relay-only, so nothing else can carry
them. Without the return rewrite the delivery breaks the call: the client's
TURN permission (keyed by peer IP) and its ICE remote candidate both name the
mapped address, so an answer that arrives from the container's interface
address is dropped by the allocation and would be discarded by the client's
ICE even if relayed. This is what allows `docker-compose.yml` to publish no
media ports at all.

**How.** `turnRelayPacketConn` (already the choke point of every allocation
relay socket) now rewrites both directions. `WriteTo` keeps the upstream
policy check and hands the address to `localDeliveryPair`: a UDP destination
that is one of `localIPs` but not an interface address, on a media port, is
rewritten to a deterministic interface address of the same address family
(port kept), and the pair (delivery target -> mapped address) is recorded on
the connection. `ReadFrom` presents an inbound packet from a recorded delivery
target on a media port as coming from the mapped address, port kept -
exactly what the docker-proxy hairpin's conntrack presents, so the
allocation's permission lookup (pion/turn fingerprints permissions by peer IP
only, `internal/allocation/allocation.go`) and the Data indication's
XOR-PEER-ADDRESS both name the public IP. The rewrite target must be an
address the ICE stack actually gathers a candidate on, so it is NEVER the
loopback (pion's IP filter drops loopback remote peers - observed live:
rewritten checks arrived on 127.0.0.1 and were never answered) and NEVER
inside `rtc.ips.excludes` (observed live: checks delivered on the proxy
network's subnet 172.18.0.4, sorted lowest, were read by the media socket and
silently dropped, no candidate there; `NewTurnServer` mirrors the excludes
into the policy, and a malformed entry is a startup error). Destinations that
are already interface addresses (the loopback is one: delivering to a service
bound on it is local delivery and stays untouched), other hosts' addresses,
and non-media ports pass through unchanged, inbound packets from sources that
were never a rewrite target pass through unchanged, and an empty,
loopback-only or fully excluded interface set disables the rewrite (fail-open
to upstream behavior). `collectInterfaceIPs` enumerates the candidates at
TURN construction.

**Why.** The 2026-10-18 port closure (compose `ports:` removal) broke relayed
calls on dev until the media range was republished: bisected live (removal ->
join failure, re-add -> 3-way E2EE call green), root cause docker-proxy
hairpin. With local delivery the media range stays closed and the traffic
shape goal holds (no UDP listener answers an external probe). POLICY.

**STATUS: QUALIFIED ON DEV (2026-10-18, evening).** Revisions 1-3 (each
deployed to dev) broke relayed joins: (1) the rewrite target picked
127.0.0.1, which pion's ICE IP filter drops as a remote peer; (2) after the
loopback exclusion it picked the `rtc.ips.excludes` proxy-network address,
where the ICE agent gathers no candidate; (3) with both exclusions the
rewritten flow reached the SFU and the SFU answered (in-container capture:
237 checks in, 237 binding responses and 245 triggered checks out) but the
client completed nothing - no DTLS/RTP ever started. The root cause is
PROVEN, not theorized, by the comparison revision 3 never had: an
in-container capture of a PASSING relayed call (meet.spec 2/2 against the
last-good image, `pass-live.pcap`, 2026-10-18) against the failing-state
`in3.pcap`. The docker-proxy hairpin is a symmetric NAT: the client's checks
reach the SFU from the bridge gateway (172.21.0.1:relay-port, SNAT) and the
SFU's answers reach the relay socket FROM THE PUBLIC IP (<public IP>:
media-port, conntrack-restored source), which is what both the client's TURN
permission and its ICE remote candidate name. Revision 3 rewrote only the
outbound leg, so the answers arrived from the container's interface address
(172.21.0.2) and matched neither. Revision 4 (this patch) adds the symmetric
`ReadFrom` rewrite, making the local-delivery path byte-identical at the
allocation and client to the docker-proxy path.

Dev qualification of revision 4 (image
`livekit-server:sha-94111e8@sha256:dba793badf26…`, dev-aquafire, 2026-10-18):
meet.spec 2/2 with the range still published (capture: all relay traffic
already in-container, `172.21.0.2↔172.21.0.2`, ICE in ~110 checks, DTLS+RTP
flowing, zero hairpin flows); then the `20100-20200/udp` publish REMOVED
from the dev compose and 2/2 again, twice, with captures showing the same
fully-local shape (132 DTLS + 15k RTP/RTCP per run, zero packets toward the
public IP). Host side verified: no docker-proxy listeners, no DNAT rules,
no ufw allow left for the range, and external UDP probes to 20100/20150/20200
go unanswered. One behavioral note for the closed state: LiveKit's
`use_external_ip` STUN *validation* needs the publish's return path, so with
the range closed the startup log shows `could not validate external IP` and
falls back to `no external IPs found, using node IP for NAT1To1Ips` with the
STUN-discovered `<public IP>` - the same advertised candidates; the old
"grep 'using external IPs' must show one entry" check no longer applies in a
port-closed deployment.

Promoted 2026-10-20: prod runs `sha-8529000` (revision 4) with no media
publishes since 2026-10-19 22:23Z, and the `docker-compose.yml` default pin
moved to the same build in the same change that removed the media-range
publish. The two travel together: removing the publish from a deployment
whose image predates revision 4 breaks every relayed join.

**Evidence.** Live bisect on dev-aquafire (2026-10-18): no publishes ->
`Failed to connect to Livekit server` on join, media range republished ->
suite green twice; the padded module unchanged in both. Second round, in the
container's netns (`nsenter -t <pid> -n tcpdump`, SLL2): revision 1's
rewritten checks left the allocation for 127.0.0.1:201xx and the SFU never
answered (loopback peers dropped); revision 3's failing capture
(`in3.pcap`: checks in from 172.21.0.2:relay, responses out to
172.21.0.2:relay, XOR-MAPPED-ADDR=172.21.0.2, zero client answers, no DTLS
in 80 s) against the passing capture (`pass-live.pcap`: checks in from
172.21.0.1:relay after the docker-proxy SNAT, responses in from
<public IP>:media, XOR-MAPPED-ADDR=172.21.0.1:relay, client answers
present, DTLS + RTP/RTCP flowing within seconds). Tests:
`pkg/service/turnrelay_localdelivery_test.go` (a real-socket end to end over
both legs: mapped-IP media-port write delivered on an interface address while
the loopback sorts lower and must lose, and the peer's answer read back as
coming from the MAPPED address, not the interface address; return-leg unit
cases: passthrough before any rewrite, rewrite for a recorded target on a
media port with the port kept, passthrough for a non-media port and for a
non-target source; loopback-only interfaces disable the rewrite; an excluded
CIDR is skipped and an all-excluded set disables the rewrite, a malformed
exclude rejected; the same write to a non-media port dropped; unit cases for
every non-rewrite shape; the interface enumerator's exclusions), run by the
Dockerfile beside the other livekit patch tests, and upstream v1.14.1's
`TestTURNRelayPolicy_PacketConn`, `TestTURNRelayPolicy_LocalAliases`
(`!peer.IsLoopback() && !peer.IsUnspecified()` preserved),
`TestNoBroadcastRelayAddressGenerator*` (`noBroadcastRelayAddressGenerator`
preserved), and `TestNewTurnServer_RelayPolicy` (loopback delivery,
`NewTurnServer` with the excludes wiring) still pass unchanged.

**Upstream status.** Not filed. Upstream's embedded TURN relay policy
(`turnRelayPolicy` in `pkg/service/turnrelay.go`) restricts relays to local
media ports but delivers them via the host's own published ports; the rewrite
fixes that generally and could be filed upstream.

**Retirement condition.** The catch-all relay policy is retired (direct ICE
returns, the publishes come back with it), or upstream grows its own local
delivery for own-address relays; then drop the patch.
