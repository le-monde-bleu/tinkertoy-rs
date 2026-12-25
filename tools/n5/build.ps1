# Experiment only. Replay N1 candidates with Cargo features in a minimal source tree.
param([ValidateSet('arm','ia32')]$Arch)
$ErrorActionPreference='Stop'
$root=(Resolve-Path '.').Path
$out="$root/target/n5/$Arch"
$sysroot=(& rustc --print sysroot).Trim()
$work=Join-Path $HOME ("N5 "+$Arch+" "+[guid]::NewGuid().ToString('N').Substring(0,7))
$env:PATH="$sysroot\bin;$env:SystemRoot\System32"
$env:RUSTC="$sysroot\bin\rustc.exe"
$env:CARGO_HOME="$work/home"
$env:CARGO_TARGET_DIR="$work/out"
$env:CARGO_INCREMENTAL='0'
foreach($name in 'ASSEMBLY','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_RUSTFLAGS'){
    Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
}
foreach($exe in 'python','py','python3','pypy'){
    if(Get-Command $exe -CommandType Application -ErrorAction SilentlyContinue){throw $exe}
}
Write-Output $work
$target=if($Arch -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
[IO.Directory]::CreateDirectory($out)|Out-Null
$items='Cargo.toml','board.ld','src','components/control','apps/sampler','apps/edge','systems/common','systems/edge','systems/sampler','systems/staging','platforms/arm/board/machine.rs','platforms/arm/board/mod.rs','platforms/arm/board/switch.s','platforms/arm/board/applications.rs','platforms/arm/board/interaction.rs','platforms/arm/board/edge.rs','platforms/ia32/machine.rs','platforms/ia32/pc.rs','platforms/ia32/boot.s','platforms/ia32/link.ld','platforms/ia32/app_edge.rs','platforms/ia32/app_sampler.rs','platforms/shared/session.rs','platforms/shared/edge.rs'
foreach($item in $items){
    foreach($f in Get-ChildItem -LiteralPath $item -Recurse -File -Force){
        $path=$f.FullName.Substring($root.Length+1).Replace('\','/')
        if($path -match '(^|/)target/' -or $f.Name -eq 'system.toml'){continue}
        if($f.Extension -notin '.rs','.toml','.lock','.s','.ld'){continue}
        $dest=Join-Path $work $path
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))|Out-Null
        [IO.File]::Copy($f.FullName,$dest)
    }
}
function Test-NativeImage($role,$id,$features,$reason){
    $opts=@()
    if($features.Count){$opts=@('--features',($features -join ','))}
    $log=(& cargo build --frozen --release --target $target @opts 2>&1|Out-String)
    $rc=$LASTEXITCODE
    $record=[ordered]@{role=$role;case=$id;arch=$Arch;features=$features;exit=$rc;reason=$reason}
    if($reason){
        if($rc -ne 101 -or !$log.Contains($reason)){throw "$role-$id $log"}
    }else{
        if($rc){throw "$role-$id $log"}
        $path="$out/$role-$id.elf"
        [IO.File]::Copy("$work/out/$target/release/$role",$path,$true)
        $record.sha256=(Get-FileHash $path).Hash.ToLowerInvariant()
    }
    Write-Host "OK $role-$id $rc"
    [IO.File]::WriteAllText("$out/$role-$id.build.json",($record|ConvertTo-Json -Depth 4))
}
foreach($role in 'sampler','edge'){
    Push-Location "$work/systems/$role"
    try{
        foreach($row in (Import-Csv "$root/results/native/n1/candidates.csv")){
            if($row.role -ne $role -or $row.arch -ne $Arch){continue}
            $c=ConvertFrom-Json $row.config
            $flags=@()
            if($c.queue -eq 'Shift'){$flags+='shift'}
            if($c.pool -eq 'external'){$flags+='external'}
            if($role -eq 'edge'){
                if($c.clients -eq 1){$flags+='one-client'}
                if($c.scheduler -eq 'cooperative'){$flags+='cooperative'}
            }else{
                if(!$c.shared){$flags+='private'}
                if($c.buffers -eq 1){$flags+='one-buffer'}
                if($c.protocol -eq 'OneShot'){$flags+='one-shot','single-peer'}
                if($c.protocol -eq 'Draining'){$flags+='draining','drain-peer'}
            }
            $reason=if($row.result -eq 'plan'){''}else{'overlapping clients require wire tags'}
            Test-NativeImage $role $row.case $flags $reason
        }
        if($role -eq 'sampler'){
            foreach($protocol in 'one-shot','draining'){
                Test-NativeImage $role "missing-$protocol" @('private',$protocol) 'requires a peer declaration'
                $wrong=if($protocol -eq 'one-shot'){'drain-peer'}else{'single-peer'}
                Test-NativeImage $role "wrong-$protocol" @('private',$protocol,$wrong) 'Compatible<'
            }
            Test-NativeImage $role 'wrong-tag' @('single-peer') 'Compatible<'
            Test-NativeImage $role 'peers' @('single-peer','drain-peer') 'conflicting peer declarations'
            Test-NativeImage $role 'protocols' @('private','one-shot','draining','single-peer') 'conflicting protocol declarations'
        }
    }finally{Pop-Location}
}
