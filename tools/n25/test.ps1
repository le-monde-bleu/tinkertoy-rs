$ErrorActionPreference='Stop'
$r=@{}
foreach($k in 'host','miri'){
    $cmd=@('test','--frozen','--manifest-path','tools/n25/probe/Cargo.toml','--target-dir','target/n25/inline','--lib','--','--test-threads=1')
    if($k -eq 'miri'){$cmd=@('+nightly-2025-02-01','miri')+$cmd}
    cargo @cmd *> "target/n25/inline-$k.log"
    if($LASTEXITCODE){throw $k}
    $r[$k]=@(Get-Content "target/n25/inline-$k.log" | Where-Object {$_ -match '^test .* \.\.\. ok$'})
    if($r[$k].Count -ne 4){throw $k}
}
$r | ConvertTo-Json | Set-Content results/open-assembly/n25/inline.json
