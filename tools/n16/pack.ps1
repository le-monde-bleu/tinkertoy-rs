# Only committed sources. No output caches or local Git metadata.
param([Parameter(Mandatory)][string]$Lab)
$ErrorActionPreference='Stop'
$dir="$PWD/target/n16"
[IO.Directory]::CreateDirectory($dir)|Out-Null
$files='Cargo.toml','board.ld','src','apps','platforms','components','systems','host/contract-check'
git archive --format=tar "--output=$dir/n8.tar" f0f9c7a -- $files
if($LASTEXITCODE){throw 'N8'}
git archive --format=tar "--output=$dir/open.tar" 552f2a6 -- $files assembly examples/n12/level/application/src/level.rs examples/n13/level/application/src examples/n14/level examples/n15
if($LASTEXITCODE){throw 'open'}
tar -cf "$dir/client.tar" -C $Lab kit client/.cargo client/Cargo.toml client/Cargo.lock client/application client/meter client/alarm
if($LASTEXITCODE){throw 'client'}
