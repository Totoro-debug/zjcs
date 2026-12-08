"""Port the pinned furnace host, retaining its tab and player lifecycle rules."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_partner_ui_helpers import meta
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeFurnaceUI'
RECEIPT = ROOT / 'assets/reference/home-furnace-ui-controls-source-manifest.json'
HEADER = '''// Original furnace host; explicit role services and shared native UI components.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.CookingUI;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeFurnaceUI {
'''


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(text):
    text = re.sub(r'^using [^\n]+\n', '', text, flags=re.M)
    return re.sub(r'^\[UIWindow\([^\n]+\)\]\n', '', text, flags=re.M)


def adapt(text):
    text = clean(text)
    text = text.replace(': PlayerUIBase', ': ProfessionPlayerUIBase')
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = text.replace('FunctionType>', 'FurnaceFunctionType>')
    text = text.replace('FunctionType.', 'FurnaceFunctionType.')
    # BagualuFunctionType contains the same suffix; keep that original enum name.
    text = text.replace('BagualuFurnaceFunctionType.', 'BagualuFunctionType.')
    text = text.replace('BagualuFurnaceFunctionType>', 'BagualuFunctionType>')
    text = text.replace('Parsers.Instance.FunctionLimitInfoParser.IsLimit(MeManager.MainPlayer, FurnaceFunctionType.GemMerge)',
                        'Services.IsFunctionLimited(FurnaceFunctionType.GemMerge)')
    text = text.replace('MeManager.MainPlayer.IsFunctionLimit(value)', 'Services.IsPlayerFunctionLimited(value)')
    text = text.replace('MeManager.MainPlayer.FindItemsByType(ItemType.Gem)', 'Services.FindGemItems()')
    at = text.index('\n{', text.index('public class ')) + 2
    text = text[:at] + '''
    private IHomeFurnaceViewServices services;
    private IHomeFurnaceViewServices Services => services ?? throw new InvalidOperationException("Bind the original furnace role before activation.");
    public void Configure(IHomeFurnaceViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original furnace while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
    protected override bool PlayerAvailable => Services.PlayerAvailable;
    protected override bool PlayerManagerAvailable => services != null && services.ManagerAvailable;
    protected override SafeAction PlayerUpdateEvent => Services.PlayerUpdated;
''' + text[at:]
    for token in ('MeManager.', 'Parsers.', 'ItemType.', ': PlayerUIBase'):
        if token in text:
            raise ValueError('Unbound original furnace owner: ' + token)
    return (HEADER + text + '\n}\n').encode()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/BagualuPanel.cs'
    functions = code / 'client-source/BagualuFunctionType.cs'
    limits = code / 'common-source/Common/FunctionType.cs'
    player = code / 'client-source/PlayerUIBase.cs'
    inputs = source.verify_code_files([original, functions, limits, player])
    # The existing shared base is the same original PlayerUIBase lifecycle.
    shared = DEST.parent / 'ProfessionUI/ProfessionPlayerUIBase.cs'
    original_base = player.read_text('utf-8-sig')
    bound_base = shared.read_text('utf-8-sig')
    for signature in ('protected override void Start()', 'protected override void OnDestroy()',
                      'private void Instance_OnPlayerUpdate()'):
        body = original_method(original_base, signature)
        body = body.replace('MeManager.MainPlayer != null', 'PlayerAvailable')
        body = body.replace('MeManager.MainPlayer == null', '!PlayerAvailable')
        body = body.replace('MeManager.Instance != null', 'PlayerManagerAvailable')
        body = body.replace('MeManager.Instance.OnPlayerUpdate', 'PlayerUpdateEvent')
        if re.sub(r'\s+', '', body) != re.sub(r'\s+', '', original_method(bound_base, signature)):
            raise ValueError('Reconcile the shared original player UI lifecycle: ' + signature)
    inputs[shared.relative_to(ROOT).as_posix()] = digest(shared.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = digest(Path(__file__).read_bytes())
    values = dict(re.findall(r'^\s*(\w+)\s*=\s*(-?\d+)\s*,?$', limits.read_text('utf-8-sig'), re.M))
    limit_names = ('GemMerge', 'ItemMerge', 'EquipDecompose', 'Cooking')
    ports = '''using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.HomeFurnaceUI {
public interface IHomeFurnaceViewServices {
    bool PlayerAvailable { get; }
    bool ManagerAvailable { get; }
    SafeAction PlayerUpdated { get; }
    bool IsFunctionLimited(FurnaceFunctionType type);
    bool IsPlayerFunctionLimited(FurnaceFunctionType type);
    IEnumerable<IProfessionItemData> FindGemItems();
}
}
'''
    outputs = {
        DEST / 'BagualuPanel.cs': adapt(original.read_text('utf-8-sig')),
        DEST / 'BagualuFunctionType.cs': ('namespace Zjcs.Official.HomeFurnaceUI {\n' + functions.read_text('utf-8-sig') + '\n}\n').encode(),
        DEST / 'FurnaceFunctionType.cs': ('namespace Zjcs.Official.HomeFurnaceUI {\npublic enum FurnaceFunctionType {\n'
            + ''.join('    ' + name + ' = ' + values[name] + ',\n' for name in limit_names) + '}\n}\n').encode(),
        DEST / 'IHomeFurnaceViewServices.cs': ports.encode(),
        DEST / 'Zjcs.Official.HomeFurnaceUI.asmdef': (json.dumps(dict(name='Zjcs.Official.HomeFurnaceUI', autoReferenced=False,
            references=['Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.ItemMergeUI',
                        'Zjcs.Official.CookingUI', 'Unity.ugui']), indent=2) + '\n').encode(),
    }
    if not check:
        DEST.mkdir(parents=True, exist_ok=True)
        meta(DEST, folder=True)
    hashes = {}
    for path, raw in outputs.items():
        if check:
            if path.read_bytes() != raw:
                raise ValueError('Original furnace port differs: ' + str(path))
        else:
            if not path.exists() or path.read_bytes() != raw:
                path.write_bytes(raw)
            meta(path)
        hashes[path.relative_to(ROOT).as_posix()] = digest(raw)
        sidecar = Path(str(path) + '.meta')
        hashes[sidecar.relative_to(ROOT).as_posix()] = digest(sidecar.read_bytes())
    validation = [ROOT / 'scripts/test_home_furnace_controls.ps1',
                  ROOT / 'scripts/fixtures/home_furnace_controls_validation.cs',
                  ROOT / 'scripts/fixtures/home_furnace_oracle_services.cs']
    record = dict(manifest=source.version, inputs=inputs, outputs=hashes,
        validation_inputs={path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in validation},
        adaptations=['Reuse the verified original player UI lifecycle and native tab/state controls.',
                     'Keep parser and player function-limit queries separate, with exact original function IDs.',
                     'Inject role services while inactive; preserve every original tab, selection, reset and child-page call.'],
        scope='Original furnace host controller module only. Native window resources, all four child pages, scene entry and Windows Player flow remain separate.')
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Original furnace controller receipt differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified original furnace host and shared player lifecycle:', source.version, flush=True)


def oracle(path):
    path = path.resolve()
    if not path.is_relative_to(ROOT / 'output/validation'):
        raise ValueError('Keep the original furnace oracle in an isolated validation workspace')
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    original, functions = (code / name for name in ('BagualuPanel.cs', 'BagualuFunctionType.cs'))
    source.verify_code_files([original, functions])
    header = HEADER.replace('namespace Zjcs.Official.HomeFurnaceUI {',
        'using FunctionType = Zjcs.Official.HomeFurnaceUI.FurnaceFunctionType;\nnamespace OriginalFurnaceOracle {')
    text = clean(original.read_text('utf-8-sig')).replace('StateSwitcher<', 'WorldStateSwitcher<')
    path.write_text(header + functions.read_text('utf-8-sig') + '\n' + text + '''
public enum ItemType { Gem }
public sealed class Player {
    public FurnaceHostProbe Probe;
    public bool IsFunctionLimit(FunctionType type) => Probe.IsPlayerFunctionLimited(type);
    public IEnumerable<IProfessionItemData> FindItemsByType(ItemType type) => Probe.FindGemItems();
}
public sealed class Manager { public SafeAction OnPlayerUpdate; }
public static class MeManager { public static Player MainPlayer; public static Manager Instance; }
public sealed class LimitParser {
    public bool IsLimit(Player player, FunctionType type) => player.Probe.IsFunctionLimited(type);
}
public sealed class ParserSet { public readonly LimitParser FunctionLimitInfoParser = new LimitParser(); }
public static class Parsers { public static readonly ParserSet Instance = new ParserSet(); }
public class PlayerUIBase : ProfessionPlayerUIBase {
    protected override bool PlayerAvailable => MeManager.MainPlayer != null;
    protected override bool PlayerManagerAvailable => MeManager.Instance != null;
    protected override SafeAction PlayerUpdateEvent => MeManager.Instance.OnPlayerUpdate;
}
}
''', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--oracle', type=Path)
    args = parser.parse_args()
    if args.oracle:
        oracle(args.oracle)
    else:
        prepare(args.check)
