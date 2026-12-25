# Copy only source inputs. No source rewriting, symlinks or generated Rust.
param([Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference='Stop'
if(Test-Path $Destination){throw 'Use a fresh destination'}
$dest=[IO.Path]::GetFullPath($Destination)
if($dest.StartsWith($PWD.Path+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Use an external directory'}
$kit='Cargo.toml','board.ld','src','apps/thermal','platforms/arm/board','platforms/ia32','platforms/shared','systems/thermal/src','systems/common/assembly.rs','systems/common/job_arm.rs','systems/field','systems/role-build.rs','systems/requests/src','systems/requests/Cargo.toml'
$files=@()
foreach($item in ($kit+@('examples/n7'))){
    foreach($file in Get-ChildItem -LiteralPath $item -Recurse -File -Force){
        $rel=[IO.Path]::GetRelativePath($PWD.Path,$file.FullName).Replace('\','/')
        if($rel -match '/target/|/system.toml$' -or $file.Extension -notin '.rs','.toml','.s','.ld','.lock'){continue}
        if($rel.StartsWith('platforms/') -and $rel -notmatch '/(mod.rs|machine.rs|assembly.rs|applications.rs|services.rs|switch.s|thermal.rs|app_pipeline.rs|app_events.rs|pc.rs|boot.s|link.ld)$'){continue}
        if($rel.StartsWith('examples/n7/')){$name=$rel.Substring(12)}else{$name="kit/$rel"}
        $path=Join-Path $dest $name
        [IO.Directory]::CreateDirectory((Split-Path $path))|Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $path
        $files+=$name
    }
}
$files|Sort-Object|Set-Content "$dest/inventory.txt"
Write-Output $dest
