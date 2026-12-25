# Test runner only. Every variant is an ordinary Cargo build.
param([ValidateSet('arm','ia32')]$Arch,[ValidateSet('pipeline','monitor','actuator','client')]$Role)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path '.').Path
$sysroot = (& rustc --print sysroot).Trim()
$target = if ($Arch -eq 'arm') {'thumbv7m-none-eabi'} else {'i686-unknown-linux-gnu'}
$id="$Role-$Arch"
$work=Join-Path $root "target/n3/$id"
[IO.Directory]::CreateDirectory($work) | Out-Null
$env:PATH="$sysroot\bin;$env:SystemRoot\System32"
$env:CARGO_HOME=Join-Path $work 'cargo'
$env:RUSTC="$sysroot\bin\rustc.exe"
$env:CARGO_INCREMENTAL='0'
foreach ($name in 'ASSEMBLY','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','PYTHONPATH','PYTHONHOME','CARGO_BUILD_RUSTFLAGS','CARGO_TARGET_DIR') {
    Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
}
foreach ($exe in 'python','python3','py','pypy') {
    if (Get-Command $exe -CommandType Application -ErrorAction SilentlyContinue) { throw "$exe in PATH" }
}
$package=if($Role -eq 'client'){'systems/downstream'}else{"systems/$Role"}
$bin=if($Role -eq 'client'){'pipeline'}else{$Role}
Push-Location $package
try {
    $env:CARGO_TARGET_DIR=Join-Path $work 'out'
    $count = @{pipeline=32;monitor=2;actuator=3;client=1}[$Role]
    $results=@()
    for ($case=0;$case -lt $count;$case++) {
        $features=@()
        if($Role -eq 'pipeline'){
            $names='dense','dynamic','multi','shift','slots'
            for($bit=0;$bit -lt 5;$bit++){if($case -band (1 -shl $bit)){$features+=$names[$bit]}}
        } elseif ($case -eq 1) {$features+='replace'} elseif ($case -eq 2) {$features+='fixed'}
        $options=@()
        if($features.Count){$options=@('--features',($features -join ','))}
        & cargo build --release --frozen --target $target @options
        if($LASTEXITCODE){throw "failed $id $case"}
        $path=Join-Path $work "$case.elf"
        [IO.File]::Copy("$env:CARGO_TARGET_DIR/$target/release/$bin",$path,$true)
        $results += [ordered]@{case=$case;features=$features;sha256=(Get-FileHash $path).Hash.ToLowerInvariant()}
        [IO.File]::WriteAllText("$work/records.json", (ConvertTo-Json -InputObject $results -Depth 4))
    }
} finally {Pop-Location}
