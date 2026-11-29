param([switch]$RecordedHistory)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'combat_sources.ps1')
$root=Split-Path -Parent $PSScriptRoot
$proof=Get-Content (Join-Path $root 'assets/reference/battle-rules/ripple-impact-source-manifest.json') -Raw|ConvertFrom-Json
$sourceEntries=@($proof.original_code)+@($proof.original_assemblies)
$nativeEntries=@($proof.native_inputs)
$verifierEntries=@($proof.verifier)
if($RecordedHistory){
    & python (Join-Path $PSScriptRoot 'verify_first_promotion_skill_sources.py') --recorded-history
    if($LASTEXITCODE -ne 0){throw 'Retained first/second-promotion configuration identities did not verify.'}
    # Reuse native input identities only through the exact upstream receipts
    # already bound by this module. Every converted runtime output remains checked.
    $retainedNative=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach($link in @($proof.runtime_inputs | Where-Object {
        $_.path -like 'assets/reference/battle-animation/*source-manifest.json'
    })){
        $receiptPath=Join-Path $root $link.path
        if((Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $link.sha256){
            throw "Retained native conversion receipt changed: $($link.path)"
        }
        $receipt=Get-Content -LiteralPath $receiptPath -Raw|ConvertFrom-Json
        foreach($native in $receipt.native_inputs){
            $null=$retainedNative.Add($native.path+'|'+$native.sha256)
        }
    }
    foreach($native in $nativeEntries){
        if(-not $retainedNative.Contains($native.path+'|'+$native.sha256)){
            throw "Native input identity is absent from retained conversion receipts: $($native.path)"
        }
    }
    Write-Output "Reused $($nativeEntries.Count) native input identities from bound conversion receipts; old cache bytes were not re-extracted."
    $retainedVerifierCheck=@'
import hashlib, subprocess, sys
from pathlib import Path
root=Path(sys.argv[1]).resolve(); name=sys.argv[2]; expected=sys.argv[3]
path=(root/name).resolve()
assert path.is_relative_to(root) and not Path(name).is_absolute()
revisions=subprocess.check_output(['git','-C',str(root),'log','--format=%H','--',name]).decode().splitlines()
for revision in revisions:
    data=subprocess.check_output(['git','-C',str(root),'show',revision+':'+name])
    lf=data.replace(b'\r\n',b'\n')
    if any(hashlib.sha256(value).hexdigest()==expected for value in (data,lf,lf.replace(b'\n',b'\r\n'))):
        print('Retained verifier identity matched committed source:',revision)
        raise SystemExit(0)
raise SystemExit('The retained verifier identity is absent from committed source history.')
'@
    & python -c $retainedVerifierCheck $root $proof.verifier.path $proof.verifier.sha256
    if($LASTEXITCODE -ne 0){throw 'Retained ripple-impact verifier identity did not verify.'}
    $sourceEntries=@()
    $nativeEntries=@()
    $verifierEntries=@()
}
foreach($entry in $sourceEntries+$nativeEntries+@($proof.runtime_inputs)+$verifierEntries) {
    if((Get-FileHash -LiteralPath (Join-Path $root $entry.path) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Ripple impact source identity changed: $($entry.path)"
    }
}
$inputPath=Join-Path $root 'unity/Assets/Official/Combat'
Add-Type -Path (@(Get-FightCombatSources)+(Join-Path $PSScriptRoot 'fixtures/battle_ripple_impact_harness.cs'))
$sp=Get-Content (Join-Path $inputPath 'skill-rules-source-manifest.json') -Raw|ConvertFrom-Json
$bp=Get-Content (Join-Path $inputPath 'battle-rules-source-manifest.json') -Raw|ConvertFrom-Json
$rp=Get-Content (Join-Path $inputPath 'rules-source-manifest.json') -Raw|ConvertFrom-Json
$catalog=[Zjcs.Combat.Official.FightOfficialCombatCatalog]::Load(
    [IO.File]::ReadAllText((Join-Path $inputPath 'skill-rules.json')),$sp.output_sha256,$sp.manifest,
    [IO.File]::ReadAllText((Join-Path $inputPath 'battle-rules.json')),$bp.output_sha256,$bp.manifest)
$rules=[IO.File]::ReadAllText((Join-Path $inputPath 'rules.json'))
$formula=$catalog.CreateDamageFormula($rules,$rp.output_sha256,$rp.manifest)
$items=[Zjcs.Combat.Official.FightOfficialSkillItemCatalog]::Load($rules,$rp.output_sha256,$rp.manifest)
[BattleRippleImpactHarness]::Run($catalog,$formula,$items)
