"""Exercise current purchase conditions with the actual shared catalog and rules."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from official_apk import ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(work, editor):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    plan = json.loads((work / 'home-currency-plan.json').read_bytes())
    overlay = json.loads((work / 'home-currency-code-overlay.json').read_bytes())
    assert sha(work / 'home-currency-plan.json') == overlay['plan_sha256']
    for path, digest in plan['inputs'].items():
        assert sha(ROOT / path) == digest, path
    catalog = work / 'candidate-code/unity/Assets/Game/Runtime/Offline/HomeUI/OfficialCurrentHomeRuleAssetCatalog.cs'
    assert sha(catalog) == overlay['outputs']['unity/Assets/Game/Runtime/Offline/HomeUI/OfficialCurrentHomeRuleAssetCatalog.cs']['sha256']
    payload = ROOT / plan['staged']['path']
    assert sha(payload) == plan['staged']['sha256']
    data = editor.parent / 'Data'
    refs = data / 'UnityReferenceAssemblies/unity-4.8-api'
    program = work / 'HomeCurrencyConditions.exe'
    command = [str(ROOT / '.tools/dotnet/dotnet.exe'), str(data / 'DotNetSdkRoslyn/csc.dll'),
        '-nologo', '-target:exe', '-out:' + str(program), '-nostdlib']
    command += ['-r:' + str(refs / name) for name in ('mscorlib.dll', 'System.dll', 'System.Core.dll', 'Facades/netstandard.dll')]
    command += ['-r:' + str(data / 'Managed/Newtonsoft.Json.dll')]
    sources = [catalog,
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeConditions/HomeConditionRules.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/Partners/PartnerConditionRules.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/Partners/NpcRosterRules.cs',
        ROOT / 'scripts/fixtures/current_884_home_currency_condition_validation.cs']
    command += [str(path) for path in sources]
    options = dict(cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    with (work / 'condition-compile.log').open('w', encoding='utf8') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, **options)
    environment = dict(os.environ, MONO_PATH=str(data / 'Managed'))
    with (work / 'condition-result.log').open('w', encoding='utf8') as log:
        subprocess.run([str(data / 'MonoBleedingEdge/bin/mono.exe'), str(program),
            str(ROOT / 'unity/Assets/Official/Home/home-rules-current.json'), str(payload)],
            check=True, env=environment, stdout=log, stderr=subprocess.STDOUT, **options)
    receipt = dict(plan_sha256=overlay['plan_sha256'], sources={str(path.relative_to(ROOT)): sha(path) for path in sources},
        output=sha(payload), result=(work / 'condition-result.log').read_text('utf8').strip())
    (work / 'condition-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8')
    print(receipt['result'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--editor', type=Path, default=Path('D:/Tool/Unity/Editor/Unity.exe'))
    args = parser.parse_args()
    main(args.work, args.editor)
