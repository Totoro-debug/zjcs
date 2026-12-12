param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
foreach ($required in @('Assets/Game/Runtime/Official/ProfessionUI/Zjcs.Official.ProfessionUI.asmdef',
    'Assets/Game/Runtime/Official/HomeSceneUiControls/Zjcs.Official.HomeSceneUiControls.asmdef')) {
    if (-not (Test-Path -LiteralPath (Join-Path $project $required) -PathType Leaf)) {
        throw ('Independent validation source is incomplete; restore its source snapshot before staging: '+$required)
    }
}
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running validation project.' }
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-presence-tips-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original visitor tip.' }
foreach ($entry in $proof.inputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { continue }
    $original=Join-Path $repository $entry.Name
    $shared=Join-Path $project $entry.Name.Substring(6)
    if (-not (Test-Path -LiteralPath $shared) -or (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Refresh the visitor shared type or its validation snapshot: '+$entry.Name)
    }
    if ((Get-FileHash -LiteralPath $shared -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        if (-not $entry.Name.EndsWith('.cs') -or
            [IO.File]::ReadAllText($shared).Replace("`r`n","`n") -cne [IO.File]::ReadAllText($original).Replace("`r`n","`n")) {
            throw ('Validation source differs from the shared type: '+$entry.Name)
        }
        Copy-Item -LiteralPath $original -Destination $shared -Force
    }
}
foreach ($group in @($proof.outputs,$proof.validation_inputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed visitor-tip input: '+$entry.Name)
        }
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected visitor tip runtime output.' }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    if (-not (Test-Path -LiteralPath $target) -or
        (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeVisitorPresenceTipsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_visitor_presence_tips_validation.cs') -Destination (Join-Path $fixture 'HomeVisitorPresenceTipsValidation.cs') -Force
@{ name='HomeVisitorPresenceTipsValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeVisitorPresenceTips','Zjcs.Official.HomeSceneUiControls','Zjcs.Official.ProfessionUI') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeVisitorPresenceTipsValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-visitor-presence-tips'
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeVisitorPresenceTipsValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Visitor-tip runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
foreach ($group in @($proof.inputs,$proof.outputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if (-not $entry.Name.StartsWith('unity/')) { continue }
        $validated=Join-Path $project $entry.Name.Substring(6)
        if (-not (Test-Path -LiteralPath $validated) -or (Get-FileHash -LiteralPath $validated -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Validated source was changed or removed during execution: '+$entry.Name)
        }
    }
}
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_VISITOR_PRESENCE_TIPS_PASSED:' -Quiet)) {
    throw ('Original visitor-tip validation failed: '+$log)
}
Write-Output 'HOME_VISITOR_PRESENCE_TIPS_PASSED'
