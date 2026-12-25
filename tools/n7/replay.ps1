# Optional test harness, not part of the developer's Cargo build.
param([string]$Bundle=(Join-Path $HOME ('N7-lab-'+[guid]::NewGuid().ToString('N').Substring(0,7))))
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
[IO.Directory]::CreateDirectory("$PWD/target/n7")|Out-Null
pwsh -NoProfile -File tools/n7/export.ps1 $Bundle
Set-Content target/n7/dir $Bundle
foreach($arch in 'arm','ia32'){
    pwsh -NoProfile -File tools/n7/build.ps1 $arch $Bundle
    foreach($group in 'native','sdk','clients'){
        python -B tools/n7/run.py $arch $group
    }
}
foreach($case in 'meter','alarm'){
    $p="$Bundle/$case/provider/Cargo.toml"
    cargo test --frozen --manifest-path $p --all-features --lib *> "target/n7/$case-final-host.log"
    cargo +nightly-2025-02-01 miri test --frozen --manifest-path $p --all-features --lib *> "target/n7/$case-final-miri.log"
}
python -B tools/n7/probe.py $Bundle
cargo +nightly-2025-02-01 miri test --manifest-path "$Bundle/checks/Cargo.toml" --frozen --features full --lib *> target/n7/guard-miri.log
python -B tools/n7/verify.py --collect $Bundle
