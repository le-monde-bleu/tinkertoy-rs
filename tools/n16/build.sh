#!/bin/bash
set -euo pipefail
phase=$1; arch=$2
case $arch in arm) target=thumbv7m-none-eabi;; ia32) target=i686-unknown-linux-gnu;; *) exit 2;; esac
dir=/result/$arch
export CARGO_TARGET_DIR=/out/$arch
test ! -e "$CARGO_TARGET_DIR"
test ! -e "$dir"
mkdir "$dir"
{
  rustc -Vv; cargo -V; cc --version
  cat /proc/net/dev
  for exe in python python3 py pypy; do
    if command -v "$exe"; then exit 3; fi
  done
  echo "PATH=$PATH CARGO_NET_OFFLINE=$CARGO_NET_OFFLINE"
} > "$dir/env.txt"
(cd /src; find . -type f -exec sha256sum {} + | sort -k2) > "$dir/source.sha"
(cd /rust;find . -type f -exec sha256sum {} + | sort -k2) > "$dir/compiler.sha"
image(){
  local pkg=$1 bin=$2 key=$3 start end
  shift 3
  cd "/src/$pkg"
  start=$(date +%s%N)
  strace -f -qq --seccomp-bpf -s 256 -e trace=process,network -o "$dir/$key.tree" cargo build --release --frozen --target "$target" "$@" 2>"$dir/$key.log" || { cat "$dir/$key.log";exit 1; }
  end=$(date +%s%N)
  cp "$CARGO_TARGET_DIR/$target/release/$bin" "$dir/$key.elf"
  (cd "$dir"; sha256sum "$key.elf") > "$dir/$key.sha"
  echo "$key $((end-start))" >> "$dir/time"
}
case "$phase" in
  n8|open)
    for app in edge lifecycle pipeline monitor actuator gateway sampler thermal edge;do
      key=$app
      if [[ -f "$dir/$app.sha" ]];then key=edge-repeat;fi
      if [[ $phase == open ]];then image examples/n15/$app node "$key";else image systems/$app "$app" "$key";fi
    done
    if [[ $phase == open ]];then
      for mode in full auto manual;do
        feature=$mode
        if [[ $mode == manual ]];then feature=manual,ready;fi
        image examples/n14/level level contract-$mode --features "$feature"
      done
      image examples/n14/level level contract-repeat --features manual,ready
      for f in "$CARGO_TARGET_DIR/$target/release/build"/tt-protection-*/out/decision.txt;do cat "$f";echo;done > "$dir/decisions"
      if strace -f -qq --seccomp-bpf -s 256 -e trace=process,network -o "$dir/refusal.tree" cargo build --release --frozen --target "$target" --features manual 2>"$dir/refusal.log"; then exit 4;else test "$?" = 101;fi
    fi;;
  client)
    for mode in held event direct held,queue held,pool held,queue,pool held,stats meter meter,queue meter,pool meter,queue,pool alarm fifo held;do
      key=$mode
      if [[ -f "$dir/$mode.sha" ]];then key=held-repeat;fi
      if [[ $mode == direct ]];then image client station "$key";else image client station "$key" --features "$mode";fi
    done;;
  *) exit 2;;
esac
(cd /src; find . -type f -exec sha256sum {} + | sort -k2) > "$dir/end.sha"
