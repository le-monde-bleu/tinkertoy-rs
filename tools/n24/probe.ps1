$ErrorActionPreference='Stop'
$r=@{}
foreach($k in 'host','miri'){
    $cmd=@('test','--frozen','--manifest-path','tools/n23/probe/Cargo.toml','--target-dir','target/n24/probe','--lib','--','--test-threads=1')
    if($k -eq 'miri'){$cmd=@('+nightly-2025-02-01','miri')+$cmd}
    cargo @cmd *> "target/n24/probe-$k.log"
    if($LASTEXITCODE){throw $k}
    $r[$k]=@(Get-Content "target/n24/probe-$k.log" | Where-Object {$_ -match '^test .* \.\.\. ok$'})
    if($r[$k].Count -ne 6){throw $k}
}
$r | ConvertTo-Json | Set-Content results/open-assembly/n24/probe.json
