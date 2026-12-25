$ErrorActionPreference='Stop'
$env:CARGO_TARGET_DIR="$PWD/target/n4host"
$env:CARGO_NET_OFFLINE='true'
foreach($mode in 'host','miri'){
    foreach($exitName in 'terminate','kill'){
        $flags=@()
        if($exitName -eq 'kill'){$flags=@('--features','parent-kill')}
        $cmd=@('test')
        if($mode -eq 'miri'){$cmd=@('+nightly-2025-02-01','miri','test')}
        $log="target/n4-$mode-$exitName.log"
        & cargo @cmd --offline --locked --manifest-path tools/n4/host/Cargo.toml --lib @flags -- --test-threads=1 --nocapture *> $log
        Get-Content $log -Tail 4
        if($LASTEXITCODE){throw $log}
    }
}
