# Experiment only. Each input is a complete Rust recipe copied into a fresh checkout.
param([ValidateSet('arm','ia32')]$Arch,[string]$Match='.*')
$ErrorActionPreference='Stop'
$root=(Resolve-Path '.').Path
$out="$root/target/n4/$Arch"
$sysroot=(& rustc --print sysroot).Trim()
$work=Join-Path $HOME ("N4 "+$Arch+" "+[guid]::NewGuid().ToString('N').Substring(0,7))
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
foreach($item in 'Cargo.toml','board.ld','src','components/resource-guards','apps/lifecycle','systems/common/assembly.rs','systems/common/build.rs','systems/lifecycle','platforms/arm/board/machine.rs','platforms/arm/board/switch.s','platforms/ia32/machine.rs','platforms/ia32/pc.rs','platforms/ia32/boot.s','platforms/ia32/link.ld','platforms/shared/arena.rs','platforms/shared/buddy.rs'){
    foreach($f in Get-ChildItem -LiteralPath $item -Recurse -File -Force){
        $path=$f.FullName.Substring($root.Length+1).Replace('\','/')
        if($path -match '(^|/)target/' -or $f.Name -eq 'system.toml'){continue}
        if($f.Extension -notin '.rs','.toml','.lock','.s','.ld'){continue}
        $dest=Join-Path $work $path
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))|Out-Null
        [IO.File]::Copy($f.FullName,$dest)
    }
}
Push-Location "$work/systems/lifecycle"
try {
    $source=(Resolve-Path src/system.rs).Path
    foreach($line in Get-Content "$root/tools/n4/recipes.txt"){
        $name,$feature,$recipe=$line.Split('|')
        if($name -notmatch $Match){continue}
        if($name -ne 'default'){[IO.File]::WriteAllText($source,$recipe+[char]10)}
        $flags=@()
        if($feature){$flags=@('--features',$feature)}
        & cargo build --frozen --release --target $target @flags
        if($LASTEXITCODE){throw $name}
        [IO.File]::Copy("$work/out/$target/release/lifecycle","$out/$name.elf",$true)
        Write-Output "OK $name"
    }
    $baseline=[IO.File]::ReadAllText("$root/systems/lifecycle/src/system.rs")
    $evidence=@()
    foreach($case in @(
        @('alignment','constant(8)','constant(3)','invalid alignment',''),
        @('zero-budget','countdown(2)','countdown(0)','invalid quantum',''),
        @('large-budget','countdown(2)','standard(17)','invalid quantum',''),
        @('rotate-budget','countdown(2)','rotate(2)','invalid quantum',''),
        @('feedback','4, round_robin','1, feedback','feedback requires',''),
        @('fifo','lazy','fifo','fifo requires',''),
        @('retain','lazy, drop','lazy, retain','no rules expected',''),
        @('heap','lazy','lazy','sparse requires','alloc'),
        @('no-heap','lazy','sparse','sparse requires',''),
        @('level','4, round_robin','5, round_robin','levels outside',''),
        @('event','Higher','Balance','OnCreate','')
    )){
        $id,$from,$to,$marker,$feature=$case
        $inputText=$baseline.Replace($from,$to)
        [IO.File]::WriteAllText($source,$inputText)
        $flags=@()
        if($feature){$flags=@('--features',$feature)}
        $diag=(& cargo build --frozen --release --target $target @flags 2>&1|Out-String)
        if(!$LASTEXITCODE -or !$diag.Contains($marker)){throw "$id $diag"}
        $evidence+=[ordered]@{case=$id;expected=$marker;exit=$LASTEXITCODE}
        Write-Output "rejected $id"
    }
    [IO.File]::WriteAllText("$out/rejections.json",(ConvertTo-Json -InputObject $evidence))
} finally {Pop-Location}
