$ErrorActionPreference='Stop'
$report=@{}
foreach($key in 'host','miri'){
    $opts=@('test','--frozen','--manifest-path','tools/n26/probe/Cargo.toml','--target-dir','target/n26/closed','--lib','--','--test-threads=1','--nocapture')
    if($key -eq 'miri'){$opts=@('+nightly-2025-02-01','miri')+$opts}
    cargo @opts *> "target/n26/closed-$key.log"
    if($LASTEXITCODE){throw $key}
    $report[$key]=@(Get-Content "target/n26/closed-$key.log"|Where-Object {$_ -match '^test .*|^ok$'})
}
$report|ConvertTo-Json|Set-Content results/open-assembly/n26/histories.json
