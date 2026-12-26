# Historical station variants use N17's driver unchanged.
$ErrorActionPreference='Stop'
$env:CARGO_INCREMENTAL='0'
$env:CARGO_NET_OFFLINE='true'
function Invoke-Recorded([string]$name,[scriptblock]$job) {
    & $job *> "target/$name.log"
    Set-Content "target/$name.exit" $LASTEXITCODE
    if($LASTEXITCODE){throw $name}
}
Invoke-Recorded miri18 {pwsh -NoProfile -File tools/n17/test.ps1}
Invoke-Recorded capacity18 {
    Push-Location examples/n18/station
    try {
        cargo test --frozen -p station-tasks --test capacity
        if($LASTEXITCODE){throw 'host'}
        cargo +nightly-2025-02-01 miri test --frozen -p station-tasks --test capacity
    }finally{Pop-Location}
}
