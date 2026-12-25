#!/bin/bash
set -euo pipefail
phase=$1
arch=$2
case $arch in arm) target=thumbv7m-none-eabi;; ia32) target=i686-unknown-linux-gnu;; *) exit 2;; esac
dir=/result/$arch
mkdir -p "$dir"
export CARGO_TARGET_DIR=/out/$arch
report=$dir/$phase-env.txt
{
 rustc -Vv; cargo -V
 cat /proc/net/dev
 for exe in python python3 py pypy; do
   if command -v "$exe"; then exit 3; fi
 done
 echo "PATH=$PATH CARGO_NET_OFFLINE=$CARGO_NET_OFFLINE"
} > "$report"
if [[ $phase == seal ]]; then
 cd /src/host/contract-check
 export CARGO_TARGET_DIR=/out/checker
 strace -f -qq --seccomp-bpf -s 192 -e trace=process,network -o /result/checker.tree cargo build --frozen --release
 cd /src
 strace -f -qq --seccomp-bpf -s 192 -e trace=process,network -o /result/seal.tree /out/checker/release/contract-check seal >/result/scope
 exit
fi
if [[ $phase == probe ]]; then
 cd /src/systems/pipeline
 CARGO_TARGET_DIR=/out/probe cargo build --release --frozen --target "$target"
 exit
fi
if [[ $phase == default ]]; then
 test ! -e "$CARGO_TARGET_DIR"
 (cd /src; find . -type f -exec sha256sum {} + | sort -k2) > "$dir/source.sha"
 (cd /rust;find . -type f -exec sha256sum {} + | sort -k2) > "$dir/compiler.sha"
fi
image(){
 local role=$1 key=$2
 shift 2
 local bin=${role#checked-} start end
 cd "/src/systems/$role"
 start=$(date +%s%N)
 strace -f -qq --seccomp-bpf -s 192 -e trace=process,network -o "$dir/$key.tree" cargo build --release --frozen --target "$target" "$@" 2>"$dir/$key.log" || { cat "$dir/$key.log";exit 1; }
 end=$(date +%s%N)
 cp "$CARGO_TARGET_DIR/$target/release/$bin" "$dir/$key.elf"
 (cd "$dir"; sha256sum "$key.elf") > "$dir/$key.sha"
 echo "$key,$((end-start))" >> "$dir/$phase-time.csv"
 echo "$arch $key"
}
if [[ $phase == default ]]; then
 for role in edge lifecycle pipeline monitor actuator gateway sampler thermal; do image "$role" "$role";done
 image gateway fmt --features fmt
 image edge edge-warm
elif [[ $phase == observe ]]; then
 export CARGO_TARGET_DIR=/out/checked-$arch
 image checked-lifecycle default-proof --features full
 for item in linked buddy kill;do image checked-lifecycle "$item-proof" --features full,$item;done
elif [[ $phase == checked ]]; then
 export CARGO_TARGET_DIR=/out/checked-$arch
 for role in edge sampler lifecycle; do
  for mode in full auto manual; do
   feature=$mode
   if [[ $mode == manual ]]; then feature=manual,none; if [[ $role == lifecycle ]];then feature=manual,both;fi;fi
   image "checked-$role" "$role-$mode" --features "$feature"
  done
 done
fi
