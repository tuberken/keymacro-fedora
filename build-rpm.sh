#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VERSION="0.1.0"
TARBALL="keymacro-fedora-${VERSION}.tar.gz"

mkdir -p rpmbuild/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

tar --exclude='./rpmbuild' \
    --exclude='./.git' \
    --exclude='*/__pycache__' \
    --exclude='*.pyc' \
    --transform="s,^\.,keymacro-fedora-${VERSION}," \
    -czf "rpmbuild/SOURCES/${TARBALL}" .

RPM_OPTS=()
if ! rpm -q python3-evdev >/dev/null 2>&1; then
    RPM_OPTS+=(--without check)
fi

rpmbuild --define "_topdir ${SCRIPT_DIR}/rpmbuild" --define "_tmppath /tmp" "${RPM_OPTS[@]}" -ba keymacro.spec

echo ""
echo "Built RPMs:"
ls -lh rpmbuild/RPMS/noarch/keymacro-*.rpm rpmbuild/SRPMS/keymacro-*.src.rpm
