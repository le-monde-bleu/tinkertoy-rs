param([string]$Group)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8=1
$env:PYTHONDONTWRITEBYTECODE=1
$env:CARGO_NET_OFFLINE="true"
$env:CARGO_INCREMENTAL=0
$jobs=Get-Content target/n22run/jobs.json -Raw|ConvertFrom-Json -AsHashtable
foreach($k in $Group.Split(',')){
    if(!$jobs.ContainsKey($k)){throw $k}
    $job=[scriptblock]::Create($jobs[$k])
    $global:LASTEXITCODE=0
    try{
        & $job *> "target/x22$k.log"
        $code=$LASTEXITCODE
    }catch{
        Add-Content "target/x22$k.log" $_
        $code=1
    }
    Set-Content "target/x22$k.exit" $code
    if($code){throw $k}
    if($k -like "bind*"){Copy-Item "target/bind22$($k.Substring(4)).json" "results/open-assembly/n22/review"}
    Write-Output "$k done"
}
