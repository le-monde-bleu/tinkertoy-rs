$ErrorActionPreference='Stop'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$root=$PWD.Path
Push-Location examples/n17/station
try {
    foreach($mode in 'host','miri'){
        foreach($case in 'default','single','pair','triple','four','eight','reverse','uniform'){
            $opts=@('test','--frozen','-p','station-tasks','--test','static')
            if($case -ne 'default'){$opts+=@('--features',$case)}
            $log="$root/target/n17-$mode-$case.log"
            if($mode -eq 'host'){cargo @opts *> $log}
            else {cargo +nightly-2025-02-01 miri @opts *> $log}
            if($LASTEXITCODE){Get-Content $log -Tail 14;throw $case}
            if(@(Select-String '^test \w+ \.\.\. ok$' $log).Count -ne 4){throw $log}
            Write-Output "$mode $case pass"
        }
    }
}finally{Pop-Location}
