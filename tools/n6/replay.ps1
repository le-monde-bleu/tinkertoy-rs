# Optional regression orchestrator. Normal firmware builds use only Cargo.
param([ValidateSet('legacy','native','checks','observe','matrix','collect')]$Phase,
      [string]$Clone='../tinkertoy-rs-n6test')
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$root=$PWD.Path
[IO.Directory]::CreateDirectory("$root/target")|Out-Null
if($Phase -eq 'legacy'){
    # Operate only in a prepared N5 test clone.
    Push-Location $Clone
    try {
        if((git rev-parse HEAD) -ne '6af7bf35aba9f3a3a3b4ea2c0b06789980553061' -or
           !(Test-Path 'target/frozen35') -or !(Test-Path 'results/paper/r35/design.sha256')){throw 'Prepare isolated N5 clone first'}
        foreach($job in 'cpp','idle','eval','cppEnd','base','arm','host','plat','uart','attr','last','miriAll','migration','newMiri'){
            $name=@{base='base0';arm='arm0';host='host0';plat='plat0';attr='attribution';last='delivery';miriAll='miri0';migration='miri1';newMiri='miri2'}[$job]
            if(!$name){$name=$job}
            $command=python -B -c "import sys;sys.path.insert(0,'tools/r36');import rebuild;print(rebuild.jobs['$job'])"
            $options=$command.Split(' ')
            python -B -u @options *> "target/$name.log"
            Set-Content "target/$name.exit" $LASTEXITCODE
        }
    } finally {Pop-Location}
    exit
}
if($Phase -eq 'checks'){
    $env:MIRI_SYSROOT=(cargo +nightly-2025-02-01 miri setup --print-sysroot)
    Push-Location host/contract-check
    try {
        cargo build --frozen
        cargo test --frozen *> "$root/target/n6host.log"
        cargo +nightly-2025-02-01 miri test --frozen --lib *> "$root/target/n6miri.log"
    } finally {Pop-Location}
    cargo test --frozen --manifest-path systems/requests/Cargo.toml --tests *> target/n5host.log
    cargo +nightly-2025-02-01 miri test --frozen --manifest-path systems/requests/Cargo.toml --test contract -- --test-threads=1 *> target/n5miri.log
    python -B tools/r35/build.py
    python -B tools/n6/recheck.py
    pwsh -NoProfile -File tools/n6/drift.ps1 *> target/n6drift.log
}
foreach($a in 'arm','ia32'){
    if($Phase -eq 'native'){
        foreach($r in 'pipeline','monitor','actuator','client'){
            pwsh -NoProfile -File tools/n3/build.ps1 $a $r
        }
        python -B tools/n3/run.py $a pipeline monitor actuator client
        pwsh -NoProfile -File tools/n4/build.ps1 $a
        python -B tools/n4/replay.py $a native '.*'
        pwsh -NoProfile -File tools/n5/build.ps1 $a
        python -B tools/n5/run5.py $a native --force
        Set-Content "target/n6prior$a.exit" $LASTEXITCODE
    }
    if($Phase -eq 'observe'){
        pwsh -NoProfile -File tools/n6/build.ps1 $a observe
        Set-Content "target/n6observe$a.exit" $LASTEXITCODE
    }
    if($Phase -eq 'matrix'){
        foreach($g in 'matrix','sampler','n1','negative'){
            pwsh -NoProfile -File tools/n6/build.ps1 $a $g
            Set-Content "target/n6$g$a.exit" $LASTEXITCODE
            if($g -ne 'negative'){
                python -B tools/n6/matrix.py $a $g
                Set-Content "target/n6boot$g$a.exit" $LASTEXITCODE
            }
        }
    }
}
if($Phase -eq 'observe'){python -B tools/n6/observe.py}
if($Phase -eq 'collect'){python -B tools/n6/verify6.py --collect $Clone}
