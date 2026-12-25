# Only rustc, Cargo, the linker and Windows tools in the build PATH.
$ErrorActionPreference='Stop'
$root=(Resolve-Path '.').Path
$sysroot=(& rustc --print sysroot).Trim()
$work=Join-Path $HOME ("N3 space "+[guid]::NewGuid().ToString('N').Substring(0,8))
$env:PATH="$sysroot\bin;$env:SystemRoot\System32"
$env:RUSTC="$sysroot\bin\rustc.exe"
$env:CARGO_HOME=Join-Path $work 'cargo'
foreach($name in 'ASSEMBLY','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_RUSTFLAGS'){
    Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
}
foreach($exe in 'python','py','python3','pypy'){
    if(Get-Command $exe -CommandType Application -ErrorAction SilentlyContinue){throw $exe}
}
Write-Output $work
foreach($id in 'downstream','monitor','actuator','pipeline'){
    $role=if($id -eq 'downstream'){'pipeline'}else{$id}
    $src="$work/$id"
    $env:CARGO_TARGET_DIR="$work/out-$id"
    $items=@('Cargo.toml','board.ld','src',"apps/$role",'systems/common',
        'platforms/arm/board/machine.rs','platforms/arm/board/switch.s',
        'platforms/ia32/machine.rs','platforms/ia32/pc.rs','platforms/ia32/boot.s','platforms/ia32/link.ld')
    if($role -eq 'pipeline'){
        $items+='platforms/ia32/app_pipeline.rs','components/table','components/scan','components/fixed','components/pool'
        if($id -eq 'pipeline'){$items+='components/fifo'}
    }
    $files=@{}
    foreach($item in ($items+"systems/$id")){
        foreach($file in Get-ChildItem -LiteralPath $item -Recurse -File -Force){
            $path=$file.FullName.Substring($root.Length+1).Replace('\','/')
            if($path -match '(^|/)target/' -or $file.Name -eq 'system.toml'){continue}
            if($file.Extension -notin '.rs','.toml','.lock','.s','.ld'){continue}
            $dest=Join-Path $src $path
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))|Out-Null
            [IO.File]::Copy($file.FullName,$dest)
            $files[$path]=(Get-FileHash $file.FullName).Hash
        }
    }
    Push-Location "$src/systems/$id"
    try {
        foreach($arch in 'arm','ia32'){
            $target=if($arch -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
            & cargo build --frozen --release --target $target
            if($LASTEXITCODE){throw "failed $id $arch"}
            $out="$root/target/n3/iso-$id-$arch"
            [IO.Directory]::CreateDirectory($out)|Out-Null
            [IO.File]::Copy("$env:CARGO_TARGET_DIR/$target/release/$role","$out/0.elf",$true)
            $record=@{case=0;features=@();sha256=(Get-FileHash "$out/0.elf").Hash.ToLowerInvariant()}
            [IO.File]::WriteAllText("$out/records.json",(ConvertTo-Json -InputObject @($record)))
        }
        foreach($path in $files.Keys){
            if((Get-FileHash "$src/$path").Hash -ne $files[$path]){throw "mutated $path"}
        }
        $info=@{inputs=$files;rejection=@()}
        $opts=@()
        switch($id){
            'downstream' {$file="$src/systems/$id/src/system.rs";$from='Pair<Job>';$to='Pair<u8>';$expect=@('E0277','Queue<Job>')}
            'monitor' {$file="$src/apps/monitor/src/lib.rs";$from='fn notify(';$to='fn omitted(';$expect=@('E0046','notify')}
            'actuator' {$opts=@('--features','fixed,replace');$expect=@('choose one registry')}
        }
        if($id -ne 'pipeline'){
            if(!$opts.Count){[IO.File]::WriteAllText($file,[IO.File]::ReadAllText($file).Replace($from,$to))}
            $diag=(& cargo build --frozen --release --target thumbv7m-none-eabi @opts 2>&1|Out-String)
            if(!$LASTEXITCODE){throw 'negative built'}
            foreach($key in $expect){if(!$diag.Contains($key)){throw $diag}}
            $info.rejection=$expect
        }
        [IO.File]::WriteAllText("$root/target/n3/$id-inputs.json",($info|ConvertTo-Json -Depth 4))
        Write-Output "pass $id"
    } finally {Pop-Location}
}
