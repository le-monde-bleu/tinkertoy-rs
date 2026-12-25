$ErrorActionPreference='Stop'
$r='target/n8/result'
$d='results/native/n8'
$lines=@(Get-Content "$r/scope")
foreach($a in 'arm','ia32'){
 $t=if($a -eq 'arm'){'thumbv7m-none-eabi'}else{'i686-unknown-linux-gnu'}
 $x=Get-Content "$d/proof-$a.json" -Raw|ConvertFrom-Json
 foreach($p in 'default lazy-free_list','linked linked-free_list','buddy lazy-buddy','kill lazy-free_list-kill'){
  $k,$pair=$p.Split(' ')
  $row=$x."$k-proof"
  $h=(Get-FileHash "$r/$a/$k-proof.elf").Hash.ToLower()
  if($h -cne $row.sha256 -or $row.trace -cne ('SCT*W'*6+"PASS`n")){throw "$a $k"}
  $file="$d/$a-$pair.json"
  [IO.File]::WriteAllText((Join-Path $PWD $file),($row|ConvertTo-Json -Compress -Depth 15)+"`n")
  $lines+="$t`t$pair`t$h`t"+(Get-FileHash $file).Hash.ToLower()
 }
}
[IO.File]::WriteAllText((Join-Path $PWD "$d/linux.tsv"),($lines -join "`n")+"`n")
