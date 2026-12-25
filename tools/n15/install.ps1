param([Parameter(Mandatory)][string]$Lab)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath($Lab)
if(Test-Path -LiteralPath $root){throw 'use an empty new path'}
& ./tools/n15/export.ps1 "$root/kit"
Copy-Item examples/n15/downstream "$root/client" -Recurse
Copy-Item examples/n15/.cargo "$root/client" -Recurse
foreach($p in 'meter','alarm'){
    $dest="$root/client/$p"
    [IO.Directory]::CreateDirectory("$dest/src")|Out-Null
    Copy-Item "examples/n7/$p/provider/src/lib.rs" "$dest/src"
    $manifest=(Get-Content -Raw "examples/n7/$p/provider/Cargo.toml").Replace('pool=["queue"]','pool=[]')
    [IO.File]::WriteAllText("$dest/Cargo.toml",$manifest)
}
Push-Location "$root/client"
try {
    cargo generate-lockfile --offline
    if($LASTEXITCODE){throw 'lock'}
} finally {Pop-Location}
