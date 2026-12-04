param(
    [Parameter(Mandatory)][string]$AssemblyPath,
    [Parameter(Mandatory)][string]$OutputPath,
    [ValidateSet('Camera', 'Unlock')][string]$Selection = 'Camera'
)
$ErrorActionPreference = 'Stop'
$repository = Split-Path $PSScriptRoot
Add-Type -Path (Join-Path $repository '.tools/ilspycmd/tools/net10.0/any/Mono.Cecil.dll')
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($AssemblyPath)
try {
    $methods = if ($Selection -eq 'Unlock') { @(
        @('Common.AreaAgentComponent', 'GridToArea', 1),
        @('Common.AreaAgentComponentInfo', 'GridToArea', 1),
        @('Common.AreaAgentComponentInfo', 'GetAreaInfo', 1),
        @('Common.Pos2d', 'Distance', 2),
        @('Common.Pos2d', 'Magnitude', 0),
        @('Common.Pos2d', 'op_Subtraction', 2)
    ) } else { @(
        @('Common.Player', 'get_WorldCameraMode', 0),
        @('Common.Player', 'ChangeWorldCameraMode', 1),
        @('Common.Player', 'add_OnWorldCameraModeChange', 1),
        @('Common.Player', 'remove_OnWorldCameraModeChange', 1),
        @('Common.PlayerDataWrap', 'get_WorldCameraMode', 0),
        @('Common.ActionAgentComponent', 'FindAction', 1),
        @('Common.ActionAgentComponentImplement', 'FindAction', 1),
        @('Common.ActionAgentComponentImplement', 'FindAction', 2),
        @('Common.EcEntityIdentifier', 'IsValid', 0)
    ) }
    $records = foreach ($row in $methods) {
        $type = $assembly.MainModule.GetType($row[0])
        $matches = @($type.Methods | Where-Object { $_.Name -eq $row[1] -and $_.Parameters.Count -eq $row[2] })
        if ($matches.Count -ne 1 -or -not $matches[0].HasBody) { throw "Original method differs: $row" }
        $method = $matches[0]
        $indices = @{}
        for ($index = 0; $index -lt $method.Body.Instructions.Count; $index++) { $indices[$method.Body.Instructions[$index].Offset] = $index }
        $instructions = foreach ($instruction in $method.Body.Instructions) {
            $operand = $instruction.Operand
            if ($null -eq $operand) { $value = '' }
            elseif ($operand -is [Mono.Cecil.Cil.Instruction]) { $value = 'branch:' + $indices[$operand.Offset] }
            elseif ($operand -is [Mono.Cecil.Cil.Instruction[]]) { $value = 'switch:' + (($operand | ForEach-Object { $indices[$_.Offset] }) -join ',') }
            elseif ($operand -is [Mono.Cecil.Cil.VariableDefinition]) { $value = 'local:' + $operand.Index }
            elseif ($operand -is [Mono.Cecil.ParameterDefinition]) { $value = 'argument:' + $operand.Index }
            elseif ($operand -is [IFormattable]) { $value = $operand.ToString($null, [Globalization.CultureInfo]::InvariantCulture) }
            else { $value = $operand.ToString() }
            $instruction.OpCode.Code.ToString() + ':' + $value
        }
        function InstructionIndex($instruction) {
            if ($null -eq $instruction) { return $null }
            return $indices[$instruction.Offset]
        }
        $handlers = foreach ($handler in $method.Body.ExceptionHandlers) {
            [ordered]@{ Type = $handler.HandlerType.ToString(); CatchType = $handler.CatchType.FullName;
                TryStart = InstructionIndex $handler.TryStart; TryEnd = InstructionIndex $handler.TryEnd;
                HandlerStart = InstructionIndex $handler.HandlerStart; HandlerEnd = InstructionIndex $handler.HandlerEnd;
                FilterStart = InstructionIndex $handler.FilterStart }
        }
        [ordered]@{ Signature = $method.FullName; Instructions = @($instructions); ExceptionHandlers = @($handlers);
            Locals = @($method.Body.Variables | ForEach-Object { $_.VariableType.FullName }); InitLocals = $method.Body.InitLocals }
    }
    [ordered]@{ Methods = @($records) } | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $OutputPath -Encoding utf8NoBOM
}
finally { $assembly.Dispose() }
