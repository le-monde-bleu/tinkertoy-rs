param([ValidateSet('arm','ia32')]$Arch,[string]$Bundle)
$ErrorActionPreference='Stop'
$root=$PWD.Path
$out="$root/target/n7/$Arch"
$target=if($Arch -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
$sys=(& rustc --print sysroot).Trim()
$env:PATH="$sys\bin;$env:SystemRoot\System32"
$env:RUSTC="$sys\bin\rustc.exe"
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$env:CARGO_HOME="$out/home"
foreach($key in 'ASSEMBLY','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','CARGO_BUILD_RUSTFLAGS'){
    Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue
}
if(Get-Command python,py,python3 -CommandType Application -ErrorAction SilentlyContinue){throw 'python'}
[IO.Directory]::CreateDirectory($out)|Out-Null
function Build-Image($project,$bin,$label,$features,$failure=''){
    Push-Location $project
    try{
        $env:CARGO_TARGET_DIR=if($project.StartsWith('systems')){"$out/native"}else{"$Bundle/build/$Arch"}
        $opts=@()
        if($features){$opts=@('--features',$features)}
        & cargo build --frozen --release --target $target @opts *> "$out/$label.log"
        $rc=$LASTEXITCODE
        if($failure){
            if(!$rc -or (Get-Content "$out/$label.log" -Raw) -notmatch $failure){throw "wrong reason $label"}
        }else{
            if($rc){Get-Content "$out/$label.log" -Tail 18;throw $label}
            $path="$out/$label.elf"
            Copy-Item "$env:CARGO_TARGET_DIR/$target/release/$bin" $path
            (Get-FileHash $path).Hash.ToLowerInvariant()|Set-Content "$out/$label.sha"
        }
        Write-Output "$Arch $label $rc"
    }finally{Pop-Location}
}
Build-Image systems/gateway gateway compact ''
Build-Image systems/gateway gateway fmt fmt
Build-Image systems/thermal thermal urgent ''
foreach($mode in 'plain','full','prune'){
    foreach($q in 'base','queue','pool'){
        $f=@()
        if($mode -ne 'plain'){$f+=$mode}
        if($q -ne 'base'){$f+=$q}
        $bad=if($mode -eq 'prune'){'unregistered provider'}else{''}
        Build-Image "$Bundle/meter" pipeline "$q-$mode" ($f -join ',') $bad
    }
    $bad=switch($mode){'plain'{''}'full'{'no resource contract'}'prune'{'unregistered provider'}}
    Build-Image "$Bundle/alarm" thermal "fifo-$mode" $(if($mode -ne 'plain'){$mode}) $bad
}
