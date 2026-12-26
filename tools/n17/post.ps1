# In the disposable candidate checkout. Existing N16 records stay in the source worktree.
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
function Wait-Result([string]$name) {
    while(!(Test-Path "target/$name.exit")){Start-Sleep 10}
    if((Get-Content "target/$name.exit") -ne '0'){throw $name}
}
Wait-Result n14/runarm
Wait-Result n14/fullarm
python -B tools/n14/stack.py *>target/n14/stack.log
Set-Content target/n14/stack.exit $LASTEXITCODE
if($LASTEXITCODE){throw 'stack'}
Wait-Result cases17arm
Wait-Result cases17ia32
python -B tools/n15/examples.py arm --life --defaults *>target/reload17.log
if($LASTEXITCODE){throw 'reload'}
python -B tools/n15/trace.py *>target/activity17.log
Set-Content target/activity17.exit $LASTEXITCODE
if($LASTEXITCODE){throw 'trace'}
