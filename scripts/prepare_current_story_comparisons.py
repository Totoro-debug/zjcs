"""Bind story comparisons to the unchanged current SerializableObj implementation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_map13_sources import meta

TARGET = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/NativeStoryComparison.cs'
RECEIPT = ROOT / 'assets/reference/official-map/current-story-comparison-source-manifest.json'


def build(install=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/CompareNode.cs'
    inputs = source.verify_code_files([original, code / 'client-source/QueryStoryCountNode.cs',
        code / 'client-source/IfNode.cs', code / 'common-source/Common/ECompareOption.cs',
        code / 'common-source/SerializableObj.cs'])
    methods = {'==': 'op_Equality', '!=': 'op_Inequality', '>': 'op_GreaterThan', '<': 'op_LessThan',
        '>=': 'op_GreaterThanOrEqual', '<=': 'op_LessThanOrEqual'}
    comparisons = re.findall(r'ECompareOption\.(\w+) => result (==|!=|>=|<=|>|<) result2', original.read_text('utf-8-sig'))
    if len(comparisons) != 6:
        raise ValueError('Review changed original comparison branches')
    rows = '\n'.join('                { "' + name + '", "' + methods[operator] + '" },' for name, operator in comparisons)
    text = '''// Invoke the original current enum, transfer and comparison operators.
using System;
using System.Collections.Generic;
using System.Reflection;

namespace Zjcs.Offline.World.NativeMap14SharedEntities
{
    public sealed class NativeStoryComparison
    {
        public Type ValueType { get; }
        private readonly MethodInfo transfer;
        private readonly Dictionary<int, MethodInfo> operators = new Dictionary<int, MethodInfo>();
        public NativeStoryComparison(NativeMap14SharedAssemblies shared)
        {
            if (shared == null) throw new ArgumentNullException(nameof(shared));
            ValueType = shared.Shared.GetType("SerializableObj", true);
            transfer = ValueType.GetMethod("TryTransfer", BindingFlags.Public | BindingFlags.Static);
            var names = new Dictionary<string, string>(StringComparer.Ordinal)
            {
ROWS
            };
            var options = shared.CommonType("ECompareOption");
            foreach (object option in Enum.GetValues(options))
                if (names.TryGetValue(Enum.GetName(options, option), out string method))
                    operators.Add(Convert.ToInt32(option), ValueType.GetMethod(method, BindingFlags.Public | BindingFlags.Static,
                        null, new[] { ValueType, ValueType }, null) ?? throw new MissingMethodException(ValueType.FullName, method));
        }

        public bool Evaluate(object origin, object target, int option)
        {
            var left = new[] { origin, null };
            var right = new[] { target, null };
            if (!(bool)transfer.Invoke(null, left) || !(bool)transfer.Invoke(null, right))
            {
                UnityEngine.Debug.LogError("[Story] CompareNode: different type can`t compare!");
                return false;
            }
            return operators.TryGetValue(option, out var compare)
                && (bool)compare.Invoke(null, new[] { left[1], right[1] });
        }
    }
}
'''.replace('ROWS', rows)
    if install:
        if TARGET.exists() and TARGET.read_text('utf8') != text:
            raise ValueError('Preserve modified original comparison boundary')
        TARGET.write_text(text, 'utf8', newline='\n')
        meta(TARGET)
    if not TARGET.exists() or TARGET.read_text('utf8') != text:
        raise ValueError('Original comparison boundary differs from source-derived enum/operator names')
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    adapter = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryValues.cs'
    body = adapter.read_text('utf8')
    begin = '                case "CompareNode":'
    end = '\n                default:'
    offset = body.index(begin)
    fragment = body[offset:body.index(end, offset)]
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, verified_code=inputs,
        tools={Path(__file__).relative_to(ROOT).as_posix(): digest(Path(__file__))},
        outputs={p.relative_to(ROOT).as_posix(): digest(p) for p in (TARGET, Path(str(TARGET) + '.meta'))},
        adapter_fragments=[dict(path=adapter.relative_to(ROOT).as_posix(), begin=begin, end=end,
            normalized_sha256=hashlib.sha256(fragment.encode()).hexdigest())],
        operation='Resolve ECompareOption values by original enum names; invoke original SerializableObj.TryTransfer and original comparison operators. '
            'The story adapter preserves both connected inputs and full original serialized literal types.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Verified original current enum, SerializableObj transfer and comparison operators')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    build(parser.parse_args().install)
