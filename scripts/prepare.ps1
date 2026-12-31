param([string]$SigmaRoot=(Join-Path $PSScriptRoot '../../../zig/forthz'),
      [ValidateSet('base','current')]$Name='current')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$SigmaRoot=(Resolve-Path $SigmaRoot).Path
$dest=Join-Path $root ".work/$Name"
if ($Name -eq 'base' -and (Test-Path $dest)) {throw 'Baseline already exists'}
$files=@('emu/z80/z80.fs','emu/z80/cpu.fs','emu/6502/bus.fs','include/zx-spectrum-audio.fs','include/zx-ay-levels.fs')
foreach($file in $files){
    $path=Join-Path $dest $file
    New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null
    Copy-Item -LiteralPath (Join-Path $SigmaRoot $file) -Destination $path
}
$zx=Join-Path $dest 'emu/zx'
New-Item -ItemType Directory -Force $zx | Out-Null
foreach($file in 'zx.fs','play.fs','load.fs','bench','tests'){
    Copy-Item -Recurse -Force -LiteralPath (Join-Path $root $file) -Destination $zx
}
if ($Name -eq 'base') {
    # Use the first revision even when preparing after the optimization work.
    $source=git -C $root show df80414d29249acb6db11eb53f7943ec33ec7979:zx.fs
    if ($LASTEXITCODE) {throw 'Cannot load the baseline from git'}
    $source | Set-Content "$zx/zx.fs" -Encoding utf8
}
foreach($rom in '48.rom','128-0.rom','128-1.rom'){
    $path=Join-Path $zx $rom
    if (!(Test-Path $path)) {New-Item -ItemType HardLink -Path $path -Target (Join-Path $root $rom) | Out-Null}
}
$manifest=Get-ChildItem -Recurse -File "$dest/emu","$dest/include" | Get-FileHash
$manifest | Select-Object Hash,Path | Export-Csv "$dest/hashes.csv" -NoTypeInformation
@("Sigma $(sigma --version)", "OS $([Environment]::OSVersion.VersionString)", "CPU $((Get-CimInstance Win32_Processor).Name)", "Source $root", "Dependencies $SigmaRoot") | Set-Content "$dest/environment.txt"
