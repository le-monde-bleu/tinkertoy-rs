$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
New-Item -ItemType Directory -Force target | Out-Null
foreach ($package in 'qemu-arm/9.2.4-1.1','arm-none-eabi-gcc/11.3.1-1.1.2') {
    $bin=(Invoke-RestMethod "https://registry.npmjs.org/@xpack-dev-tools/$package").xpack.binaries
    $asset=$bin.platforms.'win32-x64'
    $file="target/"+$asset.fileName
    if (!(Test-Path $file)) { Invoke-WebRequest ($bin.baseUrl+'/'+$asset.fileName) -OutFile $file }
    if ((Get-FileHash $file).Hash -ne $asset.sha256) { throw "SHA256 mismatch $file" }
    tar -xf $file -C target
    if ($LASTEXITCODE) {throw "Cannot extract $file"}
}

