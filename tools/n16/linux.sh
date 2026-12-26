#!/bin/bash
# In an empty staging directory containing the three archives, both shell
# scripts (isolate.sh and build.sh), and the preinstalled rustup tree.
set -euo pipefail
test ! -e handoff.tgz
for phase in n8 open client compat; do
    mkdir "$phase"
    mkdir "$phase/src"
    archive=$phase
    if [[ $phase == compat ]]; then archive=open; fi
    tar -xf "$archive.tar" -C "$phase/src"
    cp isolate.sh build.sh "$phase/"
    ln -s ../rustup "$phase/rustup"
    (
        cd "$phase"
        if [[ $phase == compat ]]; then
            bash isolate.sh n8 ia32
        else
            bash isolate.sh "$phase" arm
            bash isolate.sh "$phase" ia32
        fi
    )
done
tar -czf handoff.tgz n8/result open/result client/result compat/result
sha256sum handoff.tgz
