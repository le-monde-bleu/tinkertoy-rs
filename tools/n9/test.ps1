param([string]$Bundle=(Join-Path $HOME ('n9-'+[guid]::NewGuid().ToString('N').Substring(0,9))))
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$root=$PWD.Path
$out="$root/target/n9"
New-Item -ItemType Directory -Force $out|Out-Null
pwsh -NoProfile -File tools/n7/export.ps1 $Bundle
$Bundle=(Resolve-Path $Bundle).Path
Set-Content "$out/bundle" $Bundle
function Get-KitHashes {
    Get-ChildItem "$Bundle/kit" -File -Force -Recurse|Sort-Object FullName|ForEach-Object{
        (Get-FileHash $_.FullName).Hash+' '+[IO.Path]::GetRelativePath($Bundle,$_.FullName)
    }
}
$before=Get-KitHashes
$before|Set-Content "$out/kit.txt"
Copy-Item tools/n9/reservoir $Bundle -Recurse
Copy-Item examples/n7/meter/.cargo "$Bundle/reservoir" -Recurse -Force
$ren="$Bundle/probe/systems/image"
New-Item -Type Directory -Force "$Bundle/probe/platforms/ia32",$ren|Out-Null
# No meter marker: supply board files in the stock fallback layout to isolate role rejection.
New-Item -Type Directory -Force "$Bundle/platforms/ia32"|Out-Null
Copy-Item board.ld $Bundle
Copy-Item platforms/ia32/link.ld "$Bundle/platforms/ia32"
$marker="$Bundle/field/reservoir"
New-Item -Type Directory -Force $marker|Out-Null
Copy-Item examples/n7/meter/.cargo $marker -Force -Recurse
Copy-Item systems/role-build.rs "$Bundle/field/role-build.rs"
Copy-Item board.ld "$Bundle/probe"
Copy-Item platforms/ia32/link.ld "$Bundle/probe/platforms/ia32"
Copy-Item examples/n7/meter/.cargo $ren -Force -Recurse
Copy-Item systems/common/build.rs "$Bundle/probe/systems/build.rs"
@"
[workspace]
[package]
name="image-reservoir"
edition="2021"
version="0.1.0"
build="../build.rs"
[lib]
path="lib.rs"
"@ | Set-Content "$ren/Cargo.toml"
(Get-Content "$ren/Cargo.toml" -Raw).Replace('image-reservoir','reservoir').Replace('../build.rs','../role-build.rs')+"[features]`nfull=[]"|Set-Content "$marker/Cargo.toml"
'#![no_std]'|Set-Content "$marker/lib.rs"
'#![no_std]'|Set-Content "$ren/lib.rs"
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
$env:CARGO_TARGET_DIR="$Bundle/cache"
foreach($key in 'RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','CARGO_BUILD_RUSTFLAGS','RUSTC_WORKSPACE_WRAPPER'){Remove-Item "Env:$key" -ErrorAction SilentlyContinue}
$rows=@()
function Invoke-Case([string]$name,[string]$expect,[string[]]$options){
    $PSNativeCommandUseErrorActionPreference=$false
    & cargo @options *> "$out/$name.log"
    $code=$LASTEXITCODE
    $text=Get-Content "$out/$name.log" -Raw
    if(($expect -eq 'ok' -and $code -ne 0) -or ($expect -ne 'ok' -and ($code -ne 101 -or $text -notmatch $expect))){
        Get-Content "$out/$name.log" -Tail 12|Out-Host
        throw "$name failed ($code)"
    }
    Write-Host "$name $code"
    [pscustomobject]@{case=$name;exit=$code;expect=$expect;command=('cargo '+($options -join ' '));observed=(($text -split "\r?\n"|Where-Object {$_ -match 'N9 full|test result:|error\[|assertion failed|unknown role|host-target connection mismatch|unregistered provider|missing linker script'}|Select-Object -First 4) -join ' ').Replace($Bundle,'BUNDLE').Replace($root,'ROOT')}
}
Push-Location "$Bundle/reservoir"
try{
    cargo generate-lockfile --offline
    $rows+=Invoke-Case host ok @('test','--frozen','-p','water-logic')
    $rows+=Invoke-Case direct-host ok @('test','--frozen','-p','water-logic','--features','direct','--lib')
    $rows+=Invoke-Case miri ok @('+nightly-2025-02-01','miri','test','--frozen','-p','water-logic','--lib')
    $sys=(& rustc --print sysroot).Trim()
    $oldPath=$env:PATH
    $env:PATH="$sys/bin;$env:SystemRoot/System32"
    $env:RUSTC="$sys/bin/rustc.exe"
    if(Get-Command python,python3,py,pypy -ErrorAction SilentlyContinue){throw 'unexpected interpreter'}
    foreach($a in 'arm','ia32'){
        $t=if($a -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
        $opt=@('build','--release','--frozen','--target',$t)
        Push-Location $ren
        cargo generate-lockfile --offline
        $rows+=Invoke-Case "$a-name" 'assertion failed: matches!' $opt
        Pop-Location
        Push-Location $marker
        cargo generate-lockfile --offline
        $rows+=Invoke-Case "$a-marker" 'unknown role' ($opt+@('--no-default-features','--features','full'))
        Pop-Location
        foreach($case in 'direct','ack'){
            $flags=if($case -eq 'direct'){@('--features','direct')}else{@()}
            $rows+=Invoke-Case "$a-$case" ok ($opt+$flags)
            $file="$out/$a-$case.elf"
            Copy-Item "$Bundle/cache/$t/release/water" $file
            (Get-FileHash $file).Hash.ToLower()|Set-Content "$file.sha"
        }
        $rows+=Invoke-Case "$a-swap" 'E0308' ($opt+@('--features','swap'))
        $rows+=Invoke-Case "$a-drift" 'host-target connection mismatch' ($opt+@('--features','target-drift'))
        $rows+=Invoke-Case "$a-prune" 'unregistered provider cannot request omission' ($opt+@('--features','prune'))
    }
    $env:PATH=$oldPath
}finally{Pop-Location}
if(Compare-Object $before (Get-KitHashes)){throw 'kit changed'}
$rows|ConvertTo-Json -Depth 4|Set-Content "$out/cases.json"
