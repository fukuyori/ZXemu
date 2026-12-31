# Run after prepare.ps1. SAVE serializes the loaded dictionary without starting a game.
param([Parameter(Mandatory)][string]$Root)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $Root
try {
    # FORTH/Sigma 0.15.10: src/core/memory_map.zig and src/core/image_format.zig.
    $version = (sigma --version)
    if ($LASTEXITCODE -ne 0 -or $version -ne '0.15.10') {
        throw "Check the image header and max_code for Sigma $version before measuring."
    }
    $limit = 65535
    foreach ($source in 'emu/zx/zx.fs','emu/zx/play.fs') {
        $name = "code-$([guid]::NewGuid().ToString('N')).img"
        $image = Join-Path $PWD.Path $name
        try {
            $output = sigma $source -e "SAVE $name BYE"
            if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $image)) {
                throw "SAVE failed for $source. $output"
            }
            $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($image))
            try {
                $magic = [Text.Encoding]::ASCII.GetString($reader.ReadBytes(8))
                if ($magic -notin 'SIGIMG45','SIGIMG46','SIGIMG47') {
                    throw "Unexpected dictionary format: $magic"
                }
                $reader.BaseStream.Position = 12
                $used = $reader.ReadUInt32()
                if ($used -gt $limit) { throw "Invalid code count: $used" }
                [pscustomobject]@{ Source=$source; Used=$used; Free=($limit-$used); Limit=$limit }
            } finally {
                $reader.Dispose()
            }
        } finally {
            if (Test-Path -LiteralPath $image) { Remove-Item -LiteralPath $image }
        }
    }
} finally {
    Pop-Location
}
