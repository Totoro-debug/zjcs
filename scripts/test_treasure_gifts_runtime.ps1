param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($SourceWork)
$project = [IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running source project.' }
python (Join-Path $PSScriptRoot 'prepare_achievement_reward_records.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Original shared reward record verification failed.' }
python (Join-Path $PSScriptRoot 'prepare_achievement_segments.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Original generated achievement segment verification failed.' }
python (Join-Path $PSScriptRoot 'record_treasure_gift_runtime.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Treasure gift runtime source verification failed.' }
$spec = @{
    work = $work; project = $project; repository = $repository
} | ConvertTo-Json -Compress
$env:ZJCS_TREASURE_GIFT_STAGE = $spec
try {
@'
import hashlib,json,os,shutil
from pathlib import Path
spec=json.loads(os.environ['ZJCS_TREASURE_GIFT_STAGE']);root=Path(spec['repository']);work=Path(spec['work']);project=Path(spec['project'])
assert work.parent.resolve()==(root/'output/validation').resolve() and project.is_relative_to(work)
assert json.loads((work/'.zjcs-validation.json').read_text('utf-8-sig'))['format']==1
checkpoint=json.loads((work/'verified-source.json').read_bytes())
for name in ['achievement-reward-records','treasure-gift-runtime','achievement-segments']:
 d=json.loads((root/f'assets/reference/{name}-source-manifest.json').read_bytes())
 for relative,expected in d['outputs'].items():
  source=root/relative;target=project/Path(relative).relative_to('unity')
  assert hashlib.sha256(source.read_bytes()).hexdigest()==expected,relative
  target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
  assert hashlib.sha256(target.read_bytes()).hexdigest()==hashlib.sha256(source.read_bytes()).hexdigest()==expected
  checkpoint['overlays'][target.relative_to(project).as_posix()]=expected
(work/'verified-source.json').write_text(json.dumps(checkpoint,ensure_ascii=False,indent=2)+'\n','utf8')
folder=project/'Assets/TreasureGiftRuntimeValidation';folder.mkdir(parents=True,exist_ok=True)
shutil.copyfile(root/'scripts/fixtures/treasure_gifts_validation.cs',folder/'TreasureGiftsValidation.cs')
(folder/'TreasureGiftRuntimeValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.TreasureGifts',includePlatforms=['Editor'],references=['Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Offline.CharacterCreation','Zjcs.Official.AchievementRules','Unity.Newtonsoft.Json']),indent=2)+'\n','utf8')
print('TREASURE_GIFTS_FIXTURE_STAGED',flush=True)
'@ | python -
    if ($LASTEXITCODE -ne 0) { throw 'Treasure gift staging failed.' }
} finally { Remove-Item Env:ZJCS_TREASURE_GIFT_STAGE -ErrorAction SilentlyContinue }
$previousWork = $env:ZJCS_TREASURE_GIFTS_OUTPUT
try {
    $env:ZJCS_TREASURE_GIFTS_OUTPUT = $work
    $log = Join-Path $work ('treasure-gifts-' + [guid]::NewGuid().ToString('N') + '.log')
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.TreasureGifts.TreasureGiftsValidation.Run',
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Treasure gift runtime PID=$($process.Id): $log"
    $deadline = [DateTime]::UtcNow.AddMinutes(15)
    while (-not $process.WaitForExit(10000)) {
        if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet)) {
            Stop-Process -Id $process.Id -Force
            Get-Content -LiteralPath $log -Tail 25
            throw "Treasure gift compilation failed: $log"
        }
        if ([DateTime]::UtcNow -ge $deadline) { Stop-Process -Id $process.Id -Force; throw "Treasure gift runtime timed out: $log" }
    }
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'TREASURE_GIFTS_RUNTIME_PASSED:' -Quiet)) {
        Select-String -LiteralPath $log -Pattern '^\w+(Exception|Error):|error CS[0-9]+:' -Context 0,6 | Select-Object -Last 5
        Get-Content -LiteralPath $log -Tail 8
        throw "Treasure gift runtime failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch 'TREASURE_GIFTS_RUNTIME_PASSED:' | ForEach-Object { $_.Line }
} finally { $env:ZJCS_TREASURE_GIFTS_OUTPUT = $previousWork }
