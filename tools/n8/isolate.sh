#!/bin/bash
# Run on the Linux build host. The project and compiler are immutable mounts.
set -eu
cd "$(dirname "$0")"
root=$PWD
tc=$root/rustup/toolchains/1.82.0-x86_64-unknown-linux-gnu
test "$(id -u)" != 0
mkdir -p "$root/out" "$root/cache" "$root/result"
args=(--unshare-net --unshare-ipc --unshare-pid --unshare-uts --die-with-parent
 --clearenv --setenv PATH /rust/bin:/bin --setenv TMPDIR /cache --setenv HOME /cache
 --setenv CARGO_HOME /cache --setenv CARGO_NET_OFFLINE true
 --setenv CARGO_INCREMENTAL 0 --setenv LC_ALL C
 --ro-bind /etc/ld.so.cache /etc/ld.so.cache --dev /dev --proc /proc --tmpfs /tmp
 --ro-bind /usr/lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu
 --ro-bind /usr/lib/gcc /usr/lib/gcc --ro-bind /usr/libexec/gcc /usr/libexec/gcc --symlink /bin /usr/bin --setenv COMPILER_PATH /usr/lib/gcc/x86_64-linux-gnu/13:/usr/libexec/gcc/x86_64-linux-gnu/13
 --symlink usr/lib /lib --ro-bind /usr/lib64 /usr/lib64 --symlink usr/lib64 /lib64
 --ro-bind "$tc/lib" /rust/lib --tmpfs /rust/lib/rustlib/etc
 --ro-bind "$tc/bin/cargo" /rust/bin/cargo --ro-bind "$tc/bin/rustc" /rust/bin/rustc
 --ro-bind "$root/src" /src --ro-bind "$root/build.sh" /build.sh
 --bind "$root/cache" /cache --bind "$root/out" /out --bind "$root/result" /result)
for program in bash cc ld as setpriv strace sha256sum cp cat find sort mkdir date; do
 args+=(--ro-bind "$(readlink -f "$(command -v "$program")")" "/bin/$program")
done
sudo -n bwrap "${args[@]}" --chmod 0755 / --chmod 0755 /usr --chmod 0755 /usr/lib --chmod 0755 /usr/libexec --chmod 0755 /rust --chmod 0755 /rust/bin --chmod 0755 /bin --chmod 0755 /etc --chdir /src /bin/setpriv --reuid="$(id -u)" --regid="$(id -g)" --clear-groups --no-new-privs /bin/bash /build.sh "$@"
