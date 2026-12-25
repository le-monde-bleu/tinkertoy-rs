# Offline experiment driver only. Cargo executes the Rust checker.
param([ValidateSet('arm','ia32')]$Arch,[ValidateSet('observe','matrix','sampler','negative','n1')]$Phase)
$ErrorActionPreference='Stop'
$root=$PWD.Path
$out="$root/target/n6/$Arch"
$sysroot=(& rustc --print sysroot).Trim()
$env:PATH="$sysroot\bin;$env:SystemRoot\System32"
$env:RUSTC="$sysroot\bin\rustc.exe"
$env:CARGO_HOME="$out/home-$Phase"
$env:CARGO_TARGET_DIR="$out/cargo-$Phase"
$env:CARGO_INCREMENTAL='0'
$env:CARGO_NET_OFFLINE='true'
if(Get-Command python,python3,py -CommandType Application -ErrorAction SilentlyContinue){throw 'python'}
$target=if($Arch -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
[IO.Directory]::CreateDirectory($out)|Out-Null
function Build-Case($role,$key,$flags,$bad=''){
    $prefix="$out/$Phase-$key"
    Push-Location "$root/systems/checked-$role"
    try {
        Write-Output "$key $flags"
        $events=& cargo build --frozen --release --target $target --features $flags --message-format=json-render-diagnostics 2> "$prefix.log"
        $rc=$LASTEXITCODE
        if($bad){
            if(!$rc -or (Get-Content "$prefix.log" -Raw) -notmatch $bad){throw "expected $bad for $key"}
            return
        }
        if($rc){Get-Content "$prefix.log" -Tail 16;throw $key}
        $build=$events|ConvertFrom-Json|Where-Object { $_.reason -eq 'build-script-executed' -and $_.cfgs -contains 'n6_checked' }
        if(@($build).Count -ne 1){throw "missing checker $key"}
        Copy-Item "$($build.out_dir)/decisions.csv" "$prefix.csv"
        Copy-Item "$env:CARGO_TARGET_DIR/$target/release/$role" "$prefix.elf"
        "$flags"|Set-Content "$prefix.flags"
        ($build.cfgs -join ',')|Set-Content "$prefix.cfg"
    }finally{Pop-Location}
}
if($Phase -eq 'n1'){
    Build-Case lifecycle default-manual 'manual,both'
    exit
}
if($Phase -eq 'negative'){
    Build-Case lifecycle unsafe 'manual,none,buddy,linked' 'manual omission'
    Build-Case lifecycle withdrawn 'manual,none,withdraw-ready' 'manual omission'
    Build-Case lifecycle ambiguous 'manual,ready,book' 'conflicting mode'
    Build-Case lifecycle modes 'auto,full' 'conflicting mode'
    Build-Case lifecycle provider 'auto,sparse' 'contains these features: sparse'
    Build-Case sampler peer 'auto,one-shot,drain-peer,private' 'peer conflict'
    Build-Case edge wrong 'manual,ready' 'inapplicable guard'
    $env:RUSTFLAGS="--cfg=tt_board_$Arch --cfg=n6_omit_book"
    if($Arch -eq 'ia32'){$env:RUSTFLAGS+=' -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld'}
    Build-Case lifecycle flags 'auto' 'unexpected flags'
    exit
}
foreach($mode in 'full','auto','manual'){
    if($Phase -eq 'sampler'){
        $i=0
        foreach($r in Import-Csv results/paper/r26/assembly.csv|Where-Object case -eq 'E'){
            $f=@($mode)
            if($mode -eq 'manual'){$f+='none'}
            if($r.queue -eq 'Shift'){$f+='shift'}
            if($r.shared -eq 'False'){$f+='private'}
            if($r.buffers -eq '1'){$f+='one-buffer'}
            if($r.protocol -eq 'OneShot'){$f+='one-shot','single-peer'}
            if($r.protocol -eq 'Draining'){$f+='draining','drain-peer'}
            $bad=if($r.legal -eq 'False'){'overlap needs tagged'}else{''}
            Build-Case sampler "$i-$mode" ($f -join ',') $bad
            $i++
        }
        continue
    }
    foreach($line in 'default||none','linked|linked|none','buddy|buddy|none','kill|kill|none','new|linked,buddy|both','no-ready|withdraw-ready|ready','no-book|withdraw-book|book','no-proof|withdraw-ready,withdraw-book|both','edge||none'){
        $key,$providers,$guards=$line.Split('|')
        if($Phase -eq 'observe' -and $key -eq 'new'){exit}
        $role=if($key -eq 'edge'){'edge'}else{'lifecycle'}
        $f=$mode
        if($providers){$f+=",$providers"}
        if($mode -eq 'manual'){$f+=",$guards"}
        Build-Case $role "$key-$mode" $f
    }
}
