# Independent, no Python, empty Cargo home and a warm target dir.
$ErrorActionPreference='Stop'
$root=$PWD.Path
$base=Join-Path $root ('target/n6/drift-'+[guid]::NewGuid().ToString('N').Substring(0,6))
$files=git ls-files --cached --others --exclude-standard
$sysroot=(& rustc --print sysroot).Trim()
$env:PATH="$sysroot\bin;$env:SystemRoot\System32"
$env:RUSTC="$sysroot\bin\rustc.exe"
$env:CARGO_HOME="$base/home"
$env:CARGO_TARGET_DIR="$base/build"
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
foreach($name in $files){
    if($name -match '^(Cargo.toml$|board.ld$|src/|apps/(lifecycle|sampler|edge)/|components/(control|resource-guards)/|systems/(common|lifecycle|checked-lifecycle|checked-edge|checked-sampler|staging)/|platforms/(arm/board|ia32|shared)/|host/contract-check/)'){
        $dest=Join-Path $base $name
        [IO.Directory]::CreateDirectory((Split-Path $dest))|Out-Null
        Copy-Item -LiteralPath $name -Destination $dest
    }
}
Push-Location "$base/systems/checked-lifecycle"
function Invoke-Check($label,$reason){
    & cargo build --frozen --release --features auto --target thumbv7m-none-eabi *> "$base/$label.log"
    $status=$LASTEXITCODE
    if($reason){
        if(!$status -or (Get-Content "$base/$label.log" -Raw) -notmatch $reason){throw "unexpected $base/$label.log"}
    }elseif($status){throw "unexpected $base/$label.log"}
    Write-Output "$label $status $reason"
}
try {
    Invoke-Check clean ''
    Add-Content profile.rs '// local provider drift'
    Invoke-Check changed 'stale source or toolchain'
    Copy-Item "$root/systems/checked-lifecycle/profile.rs" .
    [IO.File]::WriteAllText("$base/src/extra.rs",'// extra')
    Invoke-Check added 'stale source or toolchain'

}finally{Pop-Location}
