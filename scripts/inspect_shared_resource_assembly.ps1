# Read shared assembly metadata and formatter IL without executing game methods.
param(
    [Parameter(Mandatory)][string]$AssemblyPath,
    [Parameter(Mandatory)][string]$OutputPath,
    [string]$CecilPath = 'D:/Desktop/zjcs/.tools/ilspycmd/tools/net10.0/any/Mono.Cecil.dll'
)
$ErrorActionPreference = 'Stop'
Add-Type -Path $CecilPath
$assembly = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($AssemblyPath)
try {
    function AllTypes($types) {
        foreach ($type in $types) {
            $type
            if ($type.HasNestedTypes) { AllTypes $type.NestedTypes }
        }
    }
    function TypeRecord($type) {
        if ($type -is [Mono.Cecil.ArrayType]) {
            return [ordered]@{ Array = TypeRecord $type.ElementType; Rank = $type.Rank }
        }
        if ($type -is [Mono.Cecil.GenericInstanceType]) {
            return [ordered]@{ Name = $type.ElementType.FullName; Assembly = $type.ElementType.Scope.Name;
                Arguments = @($type.GenericArguments | ForEach-Object { TypeRecord $_ }) }
        }
        return [ordered]@{ Name = $type.FullName; Assembly = $type.Scope.Name; Arguments = @() }
    }
    function MethodFingerprint($method) {
        $indices = @{}
        for ($index = 0; $index -lt $method.Body.Instructions.Count; $index++) {
            $indices[$method.Body.Instructions[$index].Offset] = $index
        }
        $instructions = foreach ($instruction in $method.Body.Instructions) {
            $operand = $instruction.Operand
            if ($null -eq $operand) { $text = '' }
            elseif ($operand -is [Mono.Cecil.Cil.Instruction]) { $text = 'branch:' + $indices[$operand.Offset] }
            elseif ($operand -is [Mono.Cecil.Cil.Instruction[]]) {
                $text = 'switch:' + (($operand | ForEach-Object { $indices[$_.Offset] }) -join ',')
            }
            elseif ($operand -is [Mono.Cecil.Cil.VariableDefinition]) { $text = 'local:' + $operand.Index }
            elseif ($operand -is [Mono.Cecil.ParameterDefinition]) { $text = 'argument:' + $operand.Index }
            elseif ($operand -is [IFormattable]) { $text = $operand.ToString($null, [Globalization.CultureInfo]::InvariantCulture) }
            else { $text = $operand.ToString() }
            $instruction.OpCode.Code.ToString() + ':' + $text
        }
        $definition = [ordered]@{ Signature = $method.FullName; Instructions = @($instructions);
            Locals = @($method.Body.Variables | ForEach-Object { $_.VariableType.FullName }) }
        $bytes = [Text.Encoding]::UTF8.GetBytes(($definition | ConvertTo-Json -Depth 20 -Compress))
        return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
    }
    $formatters = [ordered]@{}
    $opcodes = [ordered]@{}
    $constructors = [ordered]@{}
    foreach ($type in (AllTypes $assembly.MainModule.Types)) {
        foreach ($method in $type.Methods) {
            if (-not $method.HasBody) { continue }
            if ($type.Namespace.StartsWith('MessagePack.Formatters') -and $method.Name -eq 'Serialize') {
                $formatters[$method.FullName] = MethodFingerprint $method
            }
            if ($method.Name -eq 'GetOpCode' -and $method.Parameters.Count -eq 0) {
                $opcodes[$type.FullName] = MethodFingerprint $method
            }
            if ($method.Name -eq '.ctor' -and @($method.Parameters | Where-Object { $_.ParameterType.FullName -eq 'Luban.ByteBuf' }).Count -gt 0) {
                $constructors[$method.FullName] = MethodFingerprint $method
            }
        }
    }
    $lookup = $null
    $helper = $assembly.MainModule.GetType('MessagePack.Resolvers.GeneratedResolverGetFormatterHelper')
    if ($null -ne $helper) {
        $method = @($helper.Methods | Where-Object Name -eq 'GetFormatter')
        if ($method.Count -ne 1) { throw 'Ambiguous generated formatter resolver' }
        $switches = @($method[0].Body.Instructions | Where-Object { $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Switch })
        $initializer = @($helper.Methods | Where-Object Name -eq '.cctor')
        if ($initializer.Count -ne 1 -or $switches.Count -ne 2) { throw 'Generated formatter resolver structure changed' }
        $tokens = @($initializer[0].Body.Instructions | Where-Object { $_.OpCode.Code -eq [Mono.Cecil.Cil.Code]::Ldtoken })
        $closedCount = $switches[0].Operand.Count
        $openCount = $switches[1].Operand.Count
        if ($tokens.Count -ne $closedCount + $openCount) { throw 'Formatter dictionary and dispatch extents differ' }
        $closed = for ($index = 0; $index -lt $closedCount; $index++) {
            $branch = $switches[0].Operand[$index]
            if ($branch.OpCode.Code -ne [Mono.Cecil.Cil.Code]::Newobj -or $branch.Next.OpCode.Code -ne [Mono.Cecil.Cil.Code]::Ret) {
                throw "Unsupported closed formatter branch: $index"
            }
            [ordered]@{ Key = $tokens[$index].Operand.FullName; Type = TypeRecord $branch.Operand.DeclaringType }
        }
        $open = for ($index = 0; $index -lt $openCount; $index++) {
            $branch = $switches[1].Operand[$index]
            if ($branch.OpCode.Code -ne [Mono.Cecil.Cil.Code]::Ldtoken) { throw 'Unsupported open formatter branch' }
            [ordered]@{ Key = $tokens[$closedCount + $index].Operand.FullName; Type = TypeRecord $branch.Operand }
        }
        $lookup = [ordered]@{ Closed = @($closed); Open = @($open) }
    }
    $result = [ordered]@{
        Name = $assembly.Name.Name; Identity = $assembly.Name.FullName; ModuleId = $assembly.MainModule.Mvid.ToString()
        RuntimeVersion = $assembly.MainModule.RuntimeVersion
        References = @($assembly.MainModule.AssemblyReferences | ForEach-Object { $_.FullName })
        Formatters = $formatters; Opcodes = $opcodes; Constructors = $constructors; Lookup = $lookup
    }
    $result | ConvertTo-Json -Depth 40 -Compress | Set-Content -LiteralPath $OutputPath -Encoding utf8
    Write-Output "Inspected metadata: $($result.Name), $($formatters.Count) formatter methods, $($opcodes.Count) opcode methods"
}
finally { $assembly.Dispose() }
