param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'test_rebate_confirmation_native.ps1') -ProjectPath $ProjectPath -Editor $Editor -Feature Formula
