$ErrorActionPreference='Stop'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
$out='results/open-assembly/n13'
if($env:TT_PROTECTION_OUT){$out=$env:TT_PROTECTION_OUT}
foreach($path in 'target/n13',$out){[IO.Directory]::CreateDirectory((Join-Path $PWD $path))|Out-Null}
$rows=@()
foreach($runner in 'host','miri'){
 foreach($mode in 'contracts','direct','held','managed','held,managed','probe','probe,shift','held,stats'){
    $log="target/n13/test-$runner-$mode.log"
    $options=@('test','--frozen','--target-dir','target/n13/unit')
    if($mode -eq 'contracts'){
        $options+=@('--manifest-path','components/protection/Cargo.toml','--test','contracts')
    }else{
        $options+=@('--manifest-path','examples/n13/level/Cargo.toml','-p','sense-logic','--lib')
        if($mode -ne 'direct'){$options+=@('--features',$mode)}
    }
    if($runner -eq 'host'){cargo @options *> $log}
    else{cargo +nightly-2025-02-01 miri @options *> $log}
    if($LASTEXITCODE){Get-Content $log -Tail 22;throw $mode}
    $names=@(Get-Content $log|Select-String '^test ([\w:]+) \.\.\. ok$'|ForEach-Object {$_.Matches[0].Groups[1].Value}|Sort-Object)
    $expected=if($mode -eq 'contracts'){10}else{1}
    if($names.Count -ne $expected){throw $log}
    $rows+=[pscustomobject]@{runner=$runner;features=$mode;passed=$names;exit=0}
    Write-Output "$runner $mode $expected"
    $rows|ConvertTo-Json -Depth 4|Set-Content "$out/tests.json"
 }
}

# Exhaust the complete u16 domain on the host separately from interpreter runs.
cargo test --frozen --manifest-path components/protection/Cargo.toml --test exhaustion --target-dir target/n13/unit *> target/n13/exhaustion.log
if($LASTEXITCODE -or !(Select-String -Path target/n13/exhaustion.log -Pattern '^test serial_never_wraps \.\.\. ok$')){throw 'exhaustion'}
[pscustomobject]@{runner='host';passed='serial_never_wraps';requests=65535;exit=0}|ConvertTo-Json|Set-Content "$out/exhaustion.json"
