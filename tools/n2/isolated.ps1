# Run from the checkout root in a fresh PowerShell process. No SDK or simulator needed.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path '.').Path
$sysroot = (& rustc --print sysroot).Trim()
$work = Join-Path $HOME ("Pipeline N2 " + [guid]::NewGuid().ToString('N').Substring(0,10))
$source = Join-Path $work 'minimal tree'
$report = Join-Path $root 'target/n2'
New-Item -ItemType Directory -Force $source,$report | Out-Null
$items = @('Cargo.toml','board.ld','src','apps/pipeline','systems/common','systems/pipeline',
    'apps/monitor/src/lib.rs','apps/actuator/src/lib.rs','apps/gateway/src/lib.rs',
    'platforms/arm/board','platforms/shared/callbacks.rs','platforms/ia32/machine.rs','platforms/ia32/pc.rs',
    'platforms/ia32/app_pipeline.rs','platforms/ia32/boot.s','platforms/ia32/link.ld',
    'components/table','components/scan','components/fixed','components/fifo','components/pool')
$inventory = @()
foreach ($item in $items) {
    foreach ($file in Get-ChildItem -LiteralPath $item -Recurse -File -Force) {
        $relative = $file.FullName.Substring($root.Length + 1).Replace('\','/')
        if ($relative -match '(^|/)target/' -or $file.Name -eq 'system.toml') { continue }
        if ($file.Extension -notin '.rs','.toml','.lock','.s','.ld') { continue }
        $dest = Join-Path $source $relative
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
        [IO.File]::Copy($file.FullName,$dest)
        $inventory += $relative
    }
}
$env:PATH = "$sysroot\bin;$env:SystemRoot\System32"
$env:CARGO_HOME = Join-Path $work 'empty cargo home'
$env:CARGO_INCREMENTAL = '0'
$env:CARGO_NET_OFFLINE = 'true'
$env:RUSTC = "$sysroot\bin\rustc.exe"
foreach ($name in 'ASSEMBLY','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','PYTHONPATH','PYTHONHOME','CARGO_BUILD_RUSTFLAGS','CARGO_TARGET_DIR') {
    Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
}
foreach ($exe in 'python','python3','py','pypy') {
    if (Get-Command $exe -CommandType Application -ErrorAction SilentlyContinue) { throw "$exe in PATH" }
}
$records = @()
foreach ($variant in 'isolated','native') {
    $folder = if ($variant -eq 'native') { $root } else { $source }
    Push-Location (Join-Path $folder 'systems/pipeline')
    try {
        foreach ($target in 'thumbv7m-none-eabi','i686-unknown-linux-gnu') {
            $env:CARGO_TARGET_DIR = Join-Path $work "$variant $target"
            if (Test-Path $env:CARGO_TARGET_DIR) { throw 'expected fresh target' }
            & cargo build --frozen --release --target $target
            if ($LASTEXITCODE) { throw "failed $variant $target" }
            $elf = Join-Path $env:CARGO_TARGET_DIR "$target/release/pipeline"
            $id = "$variant-$target"
            [IO.File]::Copy($elf, (Join-Path $report "$id.elf"), $true)
            $records += [ordered]@{variant=$variant; target=$target; sha256=(Get-FileHash $elf).Hash.ToLowerInvariant()}
        }
    } finally { Pop-Location }
}
# Cargo ignores the manifest's .cargo directory when invoked from the wrong cwd.
Push-Location $source
try {
    $env:CARGO_TARGET_DIR = Join-Path $work 'missing flags'
    $reject = & cargo build --frozen --release --manifest-path systems/pipeline/Cargo.toml --target i686-unknown-linux-gnu 2>&1 | Out-String
    if (!$LASTEXITCODE -or $reject -notmatch 'missing board flags') { throw $reject }
} finally { Pop-Location }
$details = [ordered]@{rustc=(& rustc -V);cargo=(& cargo -V);path='rust-sysroot/bin + System32';missing_flags='rejected';sources=@($inventory | Sort-Object);images=$records}
[IO.File]::WriteAllText((Join-Path $report 'isolation.json'),($details | ConvertTo-Json -Depth 5))
Write-Output "PASS $work"
