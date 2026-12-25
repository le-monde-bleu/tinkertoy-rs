$ErrorActionPreference='Stop'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
$root=$PWD.Path
$out="$root/results/open-assembly/n12-opt"
if($env:TT_REPLAY_OUT){$out=Join-Path $PWD $env:TT_REPLAY_OUT}
[IO.Directory]::CreateDirectory($out)|Out-Null
[IO.Directory]::CreateDirectory("$root/target/opt")|Out-Null
Push-Location examples/n12/level
try {
 $rows=@()
 foreach($mode in 'host','miri'){
  foreach($features in 'default','stats','threads','threads,stats','coop','clock','coop,stats','clock,stats','lifecycle','lifecycle,stats','lifecycle,coop','lifecycle,clock','lifecycle,coop,stats','lifecycle,clock,stats'){
    $flags=if($features -eq 'default') {@()}else{@('--features',$features)}
    $log="$root/target/opt/$mode-$features.txt"
    if($mode -eq 'host'){cargo test --frozen -p level-logic --lib @flags *> $log}
    else {cargo +nightly-2025-02-01 miri test --frozen -p level-logic --lib @flags *> $log}
    if($LASTEXITCODE){Get-Content $log -Tail 25;throw "$mode-$features"}
    $names=@(Get-Content $log |Select-String '^test tests::(\w+).* ok$'|ForEach-Object {$_.Matches[0].Groups[1].Value})
    if($names.Count -ne 5){throw "missing $log"}
    $rows+=[pscustomobject]@{runner=$mode;features=$features;passed=$names;exit=0}
    $rows|ConvertTo-Json -Depth 4|Set-Content "$out/level-tests.json"
    Write-Output "$mode $features $($names.Count)"
  }
 }
}finally{Pop-Location}
