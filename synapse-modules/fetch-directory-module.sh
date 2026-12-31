#!/usr/bin/env bash
#
# fetch-directory-module.sh COMMIT SHA256 DIR
#
# Fetches synapse-modules/ of inblockio/siwx-oidc at the full commit id COMMIT into
# DIR/synapse-modules and refuses it unless the files of the module inblock_directory have
# the checksum SHA256. The one way the module gets from there to here: used by the image
# build (dockerfiles/Dockerfile, which holds COMMIT and SHA256) and by run-tests.sh.
# An existing DIR/synapse-modules is not fetched again, but checked again.
#
# The checksum is over the list of the module's files and their SHA-256:
#   cd synapse-modules && find inblock_directory ! -type d ! -path '*/__pycache__/*' -print0 \
#     | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
#
# Needs: python3 (the download; the Synapse image has no curl), tar, sha256sum.
# Exit code: 0, or 2.

set -euo pipefail

[ "$#" -eq 3 ] || { echo "usage: fetch-directory-module.sh COMMIT SHA256 DIR" >&2; exit 2; }
COMMIT="$1" SHA256="$2" DIR="$3"
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo "not a full commit id: '${COMMIT}'" >&2; exit 2; }
[[ "$SHA256" =~ ^[0-9a-f]{64}$ ]] || { echo "not a SHA-256: '${SHA256}'" >&2; exit 2; }

if [ ! -d "${DIR}/synapse-modules" ]; then
  mkdir -p "${DIR}/unpack"
  python3 -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' \
    "https://github.com/inblockio/siwx-oidc/archive/${COMMIT}.tar.gz" "${DIR}/unpack/siwx-oidc.tar.gz" \
    || { echo "cannot download inblockio/siwx-oidc at ${COMMIT}" >&2; exit 2; }
  tar -xzf "${DIR}/unpack/siwx-oidc.tar.gz" -C "${DIR}/unpack" --strip-components=1 \
    "siwx-oidc-${COMMIT}/synapse-modules"
  mv "${DIR}/unpack/synapse-modules" "${DIR}/synapse-modules"
  rm -rf "${DIR:?}/unpack"
fi

GOT="$(cd "${DIR}/synapse-modules" \
  && find inblock_directory ! -type d ! -path '*/__pycache__/*' -print0 \
     | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)"
[ "$GOT" = "$SHA256" ] || {
  echo "inblock_directory from siwx-oidc@${COMMIT} is not the expected one: checksum ${GOT}, expected ${SHA256}" >&2
  exit 2
}
