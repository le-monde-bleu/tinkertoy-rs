param([string]$Clone='../tinkertoy-rs-n8test',[string[]]$Jobs=@('setup'))
$ErrorActionPreference='Stop'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$root=$PWD.Path
$pin='6ab3f0e4372546619b2c816e57063401ff15431b'
if($Jobs -contains 'setup'){
 if(Test-Path $Clone){throw 'Choose a fresh path'}
 git clone -q --no-checkout --local . $Clone
 if($LASTEXITCODE){throw 'clone'}
 git -C $Clone -c core.autocrlf=false checkout -q --detach $pin
 if($LASTEXITCODE){throw 'checkout'}
}
Push-Location $Clone
try {
 if((git rev-parse HEAD) -ne $pin){throw 'unexpected revision'}
 if($Jobs -contains 'setup'){
    if((git status --porcelain) -or (Test-Path target)){throw 'not clean'}
    New-Item -ItemType Directory target|Out-Null
    Move-Item -LiteralPath 'results/paper/r35' -Destination 'target/frozen35'
    New-Item -ItemType Directory results/paper/r35|Out-Null
    Copy-Item target/frozen35/design.sha256 results/paper/r35/
    foreach($tool in 'cc26','xpack-arm-none-eabi-gcc-11.3.1-1.1','xpack-qemu-arm-9.2.4-1'){
        New-Item -ItemType Junction -Path "target/$tool" -Target "$root/target/$tool"|Out-Null
    }
    python -B tools/r36/dependencies.py $root
    if($LASTEXITCODE){throw 'pins'}
 }
 foreach($job in $Jobs){
    if($job -eq 'setup'){continue}
    $command=python -B -c "import sys;sys.path.insert(0,'tools/r36');import rebuild;print(rebuild.jobs['$job'])"
    if($LASTEXITCODE){throw $job}
    $options=$command.Split(' ')
    python -B -u @options *> "target/$job.log"
    Set-Content "target/$job.exit" $LASTEXITCODE
    if($LASTEXITCODE){Get-Content "target/$job.log" -Tail 10;throw $job}
    Write-Output "pass $job"
 }
}finally{Pop-Location}
