$ErrorActionPreference="Stop";
$path=(Get-Location).Path;
foreach($a in 'thumbv7m-none-eabi','i686-unknown-linux-gnu'){foreach($case in @("pipeline:","pipeline:inline-stage","edge:","edge:closed-session","sampler:","sampler:one-shot,single-peer,one-buffer","sampler:draining,drain-peer,private","sampler:one-shot,single-peer","edge:closed-session,shift","sampler:one-shot","sampler:draining,single-peer,private")){$k,$f=$case.Split(':');
$opts=@('build','--frozen','--release','--target',$a,'--target-dir',"$path/target/doc30/$k");
if($f){$opts+=@('--features',$f)};
Push-Location examples/n15/$k;
try{cargo @opts *> "$path/target/doc30-$a-$k-$f.log";
$code=$LASTEXITCODE}finally{Pop-Location};
"$a $case $code" |Add-Content target/doc30.txt;
if(($code -eq 0) -ne ($f -notin @("one-shot,single-peer","closed-session,shift","one-shot","draining,single-peer,private"))){throw $case}}}
