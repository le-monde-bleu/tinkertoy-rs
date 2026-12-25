# Export only the reusable dependencies. The destination must be new.
param([Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference='Stop'
$kit=[IO.Path]::GetFullPath($Destination)
if(Test-Path -LiteralPath $kit){throw 'destination exists'}
$files=git ls-files src board.ld assembly platforms/arm/board/machine.rs platforms/arm/board/switch.s platforms/ia32/machine.rs platforms/ia32/pc.rs platforms/ia32/link.ld platforms/ia32/boot.s components/dispatch components/protection components/control components/urgent components/resource-guards systems/common/assembly.rs systems/requests/src
if($LASTEXITCODE){throw 'source list'}
foreach($file in $files){
    if($file -notmatch '(Cargo.toml|\.rs|\.s|\.ld)$' -or $file -match '/tests/'){continue}
    $to=Join-Path $kit $file
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))|Out-Null
    Copy-Item -LiteralPath $file -Destination $to
}
foreach($file in 'Cargo.toml','systems/requests/Cargo.toml'){
    $manifest=((Get-Content -Raw $file) -split '(?m)^\[(?:\[example\]|dev-dependencies)\]')[0]
    [IO.File]::WriteAllText((Join-Path $kit $file),$manifest.TrimEnd()+[char]10)
}
Get-ChildItem -LiteralPath $kit -File -Recurse|ForEach-Object{$_.IsReadOnly=$true}
