# Extra host and Miri tests for ARM geometry and the dispatch gate.
param([switch]$Collect)
$ErrorActionPreference='Stop'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
$out='results/open-assembly/n12-opt'
if($env:TT_REPLAY_OUT){$out=$env:TT_REPLAY_OUT}
foreach($path in 'target/opt',$out){[IO.Directory]::CreateDirectory((Join-Path $PWD $path))|Out-Null}
foreach($runner in 'host','miri'){
    $file="target/opt/geometry-$runner"
    if(!$Collect){
        $options=@('test','--frozen','--manifest-path','components/dispatch/Cargo.toml','--test','permanent')
        if($runner -eq 'miri'){cargo +nightly-2025-02-01 miri @options *> "$file.log"}
        else{cargo @options *> "$file.log"}
        Set-Content "$file.exit" $LASTEXITCODE
    }
    if((Get-Content "$file.exit") -ne '0'){throw $runner}
    $names=@(Get-Content "$file.log"|Select-String '^test (\w+) \.\.\. ok$'|ForEach-Object {$_.Matches[0].Groups[1].Value}|Sort-Object)
    if($names.Count -ne 3){throw $runner}
    @{exit=0;passed=$names}|ConvertTo-Json|Set-Content "$out/geometry-$runner.json"
}
