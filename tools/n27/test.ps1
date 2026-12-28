$ErrorActionPreference='Stop'
$report=@{}
foreach($key in 'host','miri'){
    $opts=@('test','--frozen','--manifest-path','tools/n27/probe/Cargo.toml','--target-dir','target/n27/probe27','--lib','--','--test-threads=1','--nocapture')
    if($key -eq 'miri'){$opts=@('+nightly-2025-02-01','miri')+$opts}
    cargo @opts *> "target/n27/$key-ports.log"
    if($LASTEXITCODE){throw $key}
    $report[$key]=@(Get-Content "target/n27/$key-ports.log"|Where-Object {$_ -match '^test |first=|^ok$'})
}
$report|ConvertTo-Json|Set-Content results/open-assembly/n27/ports.json
