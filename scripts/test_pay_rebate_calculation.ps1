$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$work=New-ZjcsValidationWorkspace -Name 'pay-rebate-rules'
$mock=Join-Path $work 'UnityMath.cs'
[IO.File]::WriteAllText($mock,'namespace UnityEngine { public static class Mathf { public static int CeilToInt(float value) => (int)System.Math.Ceiling(value); } }',[Text.UTF8Encoding]::new($false))
$paths=@($mock,(Join-Path $repository 'unity/Assets/Game/Runtime/Official/PayRebate/TopUpRebateCalculator.cs'),(Join-Path $PSScriptRoot 'fixtures/pay_rebate_calculation_validation.cs'))
Add-Type -Path $paths
$config=Get-Content (Join-Path $repository 'unity/Assets/Game/Resources/Commerce/pay-rebate-rules-current.json') -Raw|ConvertFrom-Json
if($config.manifest -ne $currentSource){throw 'Use the fixed official configuration.'}
$settings=@(foreach($row in $config.bands){
 $minimums=[Collections.Generic.Dictionary[Zjcs.Official.PayRebate.ECurrencyType,int]]::new()
 foreach($property in $row.MinStarValue.PSObject.Properties){$minimums.Add([Zjcs.Official.PayRebate.ECurrencyType][int]$property.Name,[int]$property.Value)}
 [Zjcs.Official.PayRebate.TopUpRebateSetting]::new($minimums,[int]$row.VoucherPercent)
})
$count=[PayRebateCalculationValidation]::Run([Zjcs.Official.PayRebate.TopUpRebateSetting[]]$settings)
$appearances=[Collections.Generic.Dictionary[int,int]]::new()
foreach($property in $config.appearance_items.PSObject.Properties){$appearances.Add([int]$property.Name,[int]$property.Value)}
$count += [PayRebateCalculationValidation]::RunAwards([Zjcs.Official.PayRebate.TopUpRebateSetting[]]$settings,[int]$config.voucher_item_id,$appearances)
Write-Output "PAY_REBATE_RULES_PASSED: $count"
