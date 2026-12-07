function Assert-UnityShaderLog {
    param([Parameter(Mandatory)][string]$Path)

    $failures = @(Select-String -LiteralPath $Path -Pattern '^Shader error\b')
    if ($failures.Count) {
        $details = ($failures | Select-Object -First 5 | ForEach-Object { $_.Line }) -join [Environment]::NewLine
        throw "Unity shader compilation failed ($Path):$([Environment]::NewLine)$details"
    }
}
