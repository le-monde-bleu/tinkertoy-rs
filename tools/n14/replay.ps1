# Run from the repository root after the R36 and N10 compatibility replay.
param([string]$Oracle='../tinkertoy-rs-14test')
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$env:TT_REPLAY_OUT='results/open-assembly/n14-replay'
$env:TT_PROTECTION_OUT='results/open-assembly/n14-full'
$env:TT_CHECK_OUT='results/open-assembly/n14/legacy'
$env:N10_R36=(Resolve-Path $Oracle).Path
[IO.Directory]::CreateDirectory("$PWD/target/n14")|Out-Null
function Invoke-Experiment([string]$Name,[scriptblock]$Job) {
    $log="target/n14/$Name.log"
    & $Job *> $log
    Set-Content "target/n14/$Name.exit" $LASTEXITCODE
    if($LASTEXITCODE){Get-Content $log -Tail 10;throw $Name}
}
Invoke-Experiment checker {
    $env:MIRI_SYSROOT=(cargo +nightly-2025-02-01 miri setup --print-sysroot)
    Push-Location host/contract-check
    try {
        cargo build --frozen
        if($LASTEXITCODE){throw 'checker build'}
        cargo test --frozen --lib
        if($LASTEXITCODE){throw 'checker tests'}
        cargo +nightly-2025-02-01 miri test --frozen --lib
        if($LASTEXITCODE){throw 'checker Miri'}
    } finally {Pop-Location}
    pwsh -NoProfile -File tools/n6/drift.ps1
}
Invoke-Experiment pin {
    pwsh -NoProfile -File tools/n6/replay.ps1 observe
    if($LASTEXITCODE){throw 'observation'}
    if((Get-Content target/n6/candidate.tsv -First 1) -ne (Get-Content host/contract-check/evidence.tsv -First 1)){throw 'review new input scope'}
}
Invoke-Experiment recheck {
    python -B tools/r35/build.py
    if($LASTEXITCODE){throw 'controls'}
    python -B tools/n6/recheck.py
}
Invoke-Experiment same {python -B tools/n14/path.py}
Invoke-Experiment ready {
    $opts=@('test','--frozen','--manifest-path','components/protection/Cargo.toml','--test','ready','--target-dir','target/n14/ready-tests')
    cargo @opts
    if($LASTEXITCODE){throw 'linked'}
    cargo +nightly-2025-02-01 miri @opts
}
Invoke-Experiment contracts {pwsh -NoProfile -File tools/n13/test.ps1}
foreach($a in 'arm','ia32') {
    Invoke-Experiment "matrix$a" {
        foreach($g in 'matrix','sampler','n1','negative'){
            pwsh -NoProfile -File tools/n6/build.ps1 $a $g
            if($LASTEXITCODE){throw $g}
            if($g -ne 'negative'){
                python -B tools/n6/matrix.py $a $g
                if($LASTEXITCODE){throw $g}
            }
        }
    }
    Invoke-Experiment "full$a" {python -B tools/n13/board.py $a}
    foreach($step in 'review','run','drift'){
        Invoke-Experiment "$step$a" {python -B tools/n14/board.py $a $step}
    }
}
Invoke-Experiment stack {python -B tools/n14/stack.py}
python -B tools/n13/verify.py --record
if($LASTEXITCODE){throw 'full'}
python -B tools/n14/verify.py --record
if($LASTEXITCODE){throw 'archive'}
