# Minimum version: v1.157.0. The stable matrix_authentication_service block
# exists since v1.136.0 (2025-08-12); v1.157.0 is the first release that
# REQUIRES it, because it removed experimental_features.msc3861.
# Moved to v1.159.0 on 2026-08-30. That bump was FORCED: 1.157.2 is a security
# release (6 high / 3 moderate / 2 low) with no backport to 1.156.x, and 1.157.0
# removed experimental_features.msc3861 outright — so taking the security fix
# required migrating the entrypoint to the stable matrix_authentication_service
# config block. entrypoints/matrix_server.sh::apply_mas_config() now writes that
# block AND deletes any leftover msc3861 on every boot (the migration path for
# already-provisioned deployments, whose homeserver.yaml is otherwise
# first-boot-only). Do NOT roll this image back without also restoring a
# pre-migration homeserver.yaml: the old entrypoint will not re-create the
# msc3861 block on an existing volume. Do not float :latest; bump deliberately.
#
# Bumped to v1.161.0 (2026-09-25, latest stable, released 2026-09-15). Picks up
# 1.160.0's rustls-webpki / pyo3 advisory updates (GHSA-82j2-j2ch-gfr8,
# GHSA-36hh-v3qg-5jq4, GHSA-chgr-c6px-7xpp). The MSC4133 patch was forward-ported
# (its header records the 403-before-404 ordering decision against upstream
# #20172). DB rollback to v1.159.0 is schema-compatible (SCHEMA_VERSION 94 and
# SCHEMA_COMPAT_VERSION 84 at both tags), but 1.161 queues three new background
# updates (9408-9410); roll back only once they have finished, see
# patches/synapse/README.md "Rollback".
#
# Bumped to v1.162.0 (2026-10-11). Why: v1.162.0 ships MSC4502 (the membership
# look-up `is_joined`, behind experimental_features.msc4502_enabled), which the
# lk-jwt-service (upstream v0.9.0, element-hq/lk-jwt-service#250) needs to
# check that a caller is joined to the room before it hands out an SFU token.
# The MSC4133 patch applies unchanged (`scripts/check-patch-hunks.py` and the
# image build). The patch header still names the version it was forward-ported
# to; see patches/synapse/README.md. Rollback to v1.161.0 stays schema-compatible
# only after 1.162's background updates have finished, see "Rollback" there.
#
# Bumped to v1.163.0 (2026-10-18; released 2026-10-14, a Redis-on-pip fix over
# 1.163.0rc1). Upgrade note: Synapse now refuses to start when
# limit_profile_requests_to_users_who_share_rooms is true without
# require_auth_for_profile_requests; this bundle sets neither. It also rejects
# user creation through PUT /_synapse/admin/v2/users/<id> under MAS delegation
# (element-hq/synapse#20241); nothing here creates users that way. The MSC4133
# patch applies unchanged (hunk 2 of config/experimental.py moves by 3 lines).
# Rollback to v1.162.0 is schema-compatible: SCHEMA_VERSION 94 and
# SCHEMA_COMPAT_VERSION 84 at both tags, and 1.163 adds one table
# (destination_rooms_sticky_events_backlog, delta 94/11) and queues no
# background update. See patches/synapse/README.md "Rollback".
#
# Bumped to v1.164.1 (2026-10-30; v1.164.0 released 2026-10-27, v1.164.1 on
# 2026-10-28 adds the msgpack fix GHSA-j586-36cw-2gc2). 1.164.0 stabilised
# MSC4222 and removed experimental_features.msc4222_enabled, so the entrypoint
# now deletes that key instead of setting it. 1.164 requires an access token for
# the MSC4140 delayed-event cancel/restart/send endpoints; lk-jwt-service sends
# its application-service token there from v0.8.0 (this bundle builds v0.9.0).
# The MSC4133 patch applies unchanged (offsets only: +3 lines in
# config/experimental.py, +27 in handlers/profile.py). Rollback to v1.163.x is
# schema-compatible: SCHEMA_VERSION 94 -> 95, SCHEMA_COMPAT_VERSION stays 84. See
# patches/synapse/README.md "Rollback".
#
# Bumped to v1.165.0 (2026-11-20; released 2026-11-10). 1.165 drops Python 3.10
# (the base image runs 3.13.18, unchanged from 1.164.1), stabilises MSC4143
# (/_matrix/client/v1/rtc/transports is always served; the unstable twin and the
# `livekit` transport type with `livekit_service_url` stay, so the entrypoint's
# matrix_rtc block and experimental_features.msc4143_enabled are unchanged), and
# carries 1.164.2's restored /auth_metadata endpoint. The MSC4133 patch needed ONE
# re-anchor: hunk 2 of config/experimental.py, whose trailing context moved when
# upstream rewrote the MSC4143 comment (patches/synapse/README.md, "Bump to
# v1.165.0"). Rollback to v1.164.1 is schema-compatible (SCHEMA_VERSION 95 and
# SCHEMA_COMPAT_VERSION 84 at both tags) with one condition: 1.165 queues the
# background update users_lower_name, which 1.164.1 has no handler for, so it must
# have finished before a rollback. See patches/synapse/README.md "Rollback".
#
# Bumped to v1.167.1 (2026-12-18; released 2026-12-17). Security release fixing
# 5 critical federation vulnerabilities (GHSA-8rmq-64fp-85fp, GHSA-gww6-985p-v6q7,
# GHSA-x5rg-w87j-96q7, GHSA-85qm-j8xp-c5c8, GHSA-5932-7xvf-gh5q), moderate
# legacy SSO XSS (GHSA-g6m5-2jr6-xcjx), and serde_json RUSTSEC-2026-0650. Also
# carries v1.166.0 (Postgres 18 planner-stats delta 95/03, sync/device-list
# fixes) and v1.167.0 (built-in MSC4195 LiveKit endpoints when no appservice
# proxies them; matrix_rtc.advertise_msc4195_stable defaults to false and this
# bundle keeps type=livekit + livekit_service_url, so entrypoints/matrix_server.sh
# is unchanged). The MSC4133 patch applies cleanly unchanged under --fuzz=0
# (offsets only: +55 lines in config/experimental.py hunk 2, +54 lines in
# handlers/profile.py). Rollback to v1.165.0 is schema-compatible: SCHEMA_VERSION
# 95 -> 96 (reader support for NULL state_groups_state tombstones; nothing writes
# them yet), SCHEMA_COMPAT_VERSION stays 84, no new background updates, and the
# only new SQL delta (delta/95/03_device_lists_changes_in_room_stats.sql.postgres)
# updates Postgres planner statistics only. See patches/synapse/README.md.
#
# Pinned by tag AND by the multi-arch index digest: the tag says which release,
# the digest fixes the bytes (a re-pushed tag cannot change what we build on),
# and it also fixes the Debian release the apt step below resolves against. A
# bump changes both; resolve the digest with
#   skopeo inspect --raw docker://docker.io/matrixdotorg/synapse:vX.Y.Z | sha256sum
# and run the bump procedure in patches/synapse/README.md first.
FROM matrixdotorg/synapse:v1.167.1@sha256:7349ce7195d8154b9aa1ba683cbae695d94b8eae172819bd3b372b94f2eb0550
# The release of the FROM line above; change both together.
LABEL org.opencontainers.image.base.version="v1.167.1"
# yq, pinned by version and SHA-256 (was `.../releases/latest/download/...`,
# which re-resolved to whatever was newest on every rebuild). Bump deliberately:
# the version, the binary's checksum and the LICENSE's (below) change together.
# Fetched with curl, which the base image already ships (its own HEALTHCHECK
# uses it), so no package manager is involved.
RUN curl -fsSL https://github.com/mikefarah/yq/releases/download/v4.53.3/yq_linux_amd64 -o /usr/bin/yq \
    && echo "fa52a4e758c63d38299163fbdd1edfb4c4963247918bf9c1c5d31d84789eded4  /usr/bin/yq" | sha256sum -c - \
    && chmod +x /usr/bin/yq
# yq is MIT-licensed, and MIT requires its notice in every copy of the binary:
# the LICENSE of the same release tag, checked like the binary. A remote ADD
# gets mode 0600, hence --chmod.
ADD --chmod=0644 --checksum=sha256:697db34dabb21562fe84487a2ccd031fbd45382b89c2cbdec8ef31682c486040 \
    https://raw.githubusercontent.com/mikefarah/yq/v4.53.3/LICENSE /usr/share/licenses/yq/LICENSE
# ---------------------------------------------------------------------------
# Vendored Synapse patches. patches/synapse/README.md is the registry: no patch
# ships without an entry there stating why, the evidence, and its retirement
# condition.
#
# `patch`, not `git apply`: this base image ships neither `git` nor `patch`,
# and the installed tree under site-packages is not a git repository.
#
# `patch` comes from apt and is NOT version-pinned, on purpose. Exact Debian
# version pins break the build whenever the security archive supersedes that
# version, and the digest-pinned base above already fixes the Debian release,
# so the package floats only within that release and keeps getting its security
# fixes. It is a build tool only: installed, used and purged in this ONE layer,
# so no package from the floating index remains in the image, and what the
# image carries is decided by the patch file (`--fuzz=0` applies it exactly or
# fails), not by which `patch` build apt delivered. The cost: once that Debian
# release leaves the mirrors, `apt-get update` fails and so does the build,
# loudly. The fix then is a base-image bump, never an archive workaround.
#
# The synapse package directory is resolved at build time rather than
# hard-coded as python3.13 — a base image that bumps its Python would otherwise
# leave the patch silently unapplied. --fuzz=0 so a hunk that only *nearly*
# matches fails instead of landing somewhere plausible, and the whole RUN fails
# the build loudly if the patch no longer applies. That is the point: see rule 6
# in the registry for why we do not COPY pre-patched files instead.
COPY ./patches/synapse/msc4133-profile-field-write-policy.patch /tmp/synapse-msc4133-acl.patch
RUN apt-get update \
    && apt-get install -y --no-install-recommends patch \
    && SYNAPSE_PKG="$(python -c 'import synapse, os; print(os.path.dirname(synapse.__file__))')" \
    && patch -p1 --forward --batch --fuzz=0 --verbose \
         -d "$(dirname "$SYNAPSE_PKG")" < /tmp/synapse-msc4133-acl.patch \
    && python -c 'import synapse.handlers.profile, synapse.config.experimental' \
    && apt-get purge -y patch \
    && rm -rf /var/lib/apt/lists/* /tmp/synapse-msc4133-acl.patch

# ---------------------------------------------------------------------------
# inblock_directory: the directory search module, our own code (Apache-2.0), baked
# into the image so a deployment needs no mount. It is inert until the entrypoint
# registers it (DIRECTORY_ADMITTED_SERVICES).
#
# The code lives in inblockio/siwx-oidc (server and client part of the directory in
# one repository; operator guide: docs/directory-search.md there) and is taken from
# ONE commit, written down here and nowhere else. The build fails when the files are
# not the ones of the checksum (synapse-modules/fetch-directory-module.sh, which
# says how to compute it). To move to a newer module, change both lines together.
# run-tests.sh tests this same commit.
# A .pth file in the interpreter's own site-packages puts /opt/inblock-modules on
# sys.path for every process of this Python, whatever the user or environment
# (Synapse runs as an unprivileged user after /start.py drops root, so the files
# are made world-readable). Like the patch step above, the site-packages
# directory is asked of the interpreter instead of being hard-coded, and the last
# command imports the module with the installed Synapse: if a Synapse bump moved
# something it imports, the build fails here and not at the first boot.
ARG SIWX_OIDC_DIRECTORY_COMMIT=1486ac0bf7f6b942033c62f09ff13d026ead3e5b
ARG SIWX_OIDC_DIRECTORY_SHA256=14ba01a7968b198038c7a2bd3e009a903f690be1d4e7385ae5f5989d7c7e5524
COPY ./synapse-modules/fetch-directory-module.sh /usr/local/lib/fetch-directory-module.sh
RUN bash /usr/local/lib/fetch-directory-module.sh \
         "$SIWX_OIDC_DIRECTORY_COMMIT" "$SIWX_OIDC_DIRECTORY_SHA256" /tmp/siwx-oidc \
    && mkdir -p /opt/inblock-modules \
    && cp -r /tmp/siwx-oidc/synapse-modules/inblock_directory /opt/inblock-modules/ \
    && rm -rf /tmp/siwx-oidc /usr/local/lib/fetch-directory-module.sh \
    && SITE="$(python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
    && echo /opt/inblock-modules > "${SITE}/inblock-modules.pth" \
    && python -m compileall -q /opt/inblock-modules \
    && chmod -R a+rX /opt/inblock-modules \
    && python -c 'from inblock_directory import DirectoryModule'

# inblock_agent_marker: the agent marker module (docs/agent-marker.md), same packaging as
# inblock_directory above (it shares /opt/inblock-modules and the .pth file). It is inert
# until the entrypoint registers it (AGENT_MARKER_ENABLED). The import check also loads the
# Synapse internals the module names at its top, so a bump that moved one fails the build.
COPY ./synapse-modules/inblock_agent_marker /opt/inblock-modules/inblock_agent_marker
RUN python -m compileall -q /opt/inblock-modules \
    && chmod -R a+rX /opt/inblock-modules \
    && python -c 'from inblock_agent_marker import AgentMarker'

COPY ./entrypoints/matrix_server.sh /matrix_server.sh

# LICENSE and NOTICE travel with the image. It redistributes this repository's
# files (Apache-2.0 §4(a) and (d)), and NOTICE states the license of the patch
# applied above and where the upstream source lives.
COPY --chmod=0644 LICENSE NOTICE /usr/share/licenses/siwx-oidc-matrix-server/

ENTRYPOINT ["/matrix_server.sh"]

# Harmless content marker: proved that the `dev` branch CI trigger produced a
# genuinely new, distinct :dev image (not a coalesced/reused build from a
# simultaneous `main` push). The `dev` branch was folded into `main` on
# 2026-09-01; the labels have been inert since.
LABEL io.inblock.dev-branch-ci-test="2026-07-31"
LABEL io.inblock.dev-branch-ci-test-s5-live-check="2026-07-31T00:48Z"
