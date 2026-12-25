$ErrorActionPreference='Stop'
$items=git ls-files Cargo.toml board.ld apps src components platforms systems host/contract-check
if($LASTEXITCODE){throw 'git'}
$files=foreach($n in $items){
 if($n -match '^apps/reference/|/system.toml$|\.mjs$|^platforms/arm/[^/]+$|^systems/(requests|field|downstream)/'){continue}
 if($n -notmatch '^host/contract-check/' -and $n -notmatch '\.(rs|s|toml|ld|lock)$'){continue}
 if($n -eq 'host/contract-check/evidence.tsv'){continue}
 if($n -match '\.(py|pyc|elf|exe|ram)$|/target/'){throw $n}
 $n
}
[IO.Directory]::CreateDirectory("$PWD/target/n8")|Out-Null
$files | Set-Content target/n8/inputs.txt -Encoding utf8NoBOM
tar -cf target/n8/input.tar -T target/n8/inputs.txt
if($LASTEXITCODE){throw 'archive'}
