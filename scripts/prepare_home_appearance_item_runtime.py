"""Port the fixed-source original appearance icon through explicit item and clock ports."""
import argparse
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_pay_info_table import metadata

MODULE = ROOT / 'unity/Assets/Game/Runtime/Official/ItemAppearanceUI'
RECEIPT = ROOT / 'assets/reference/home-appearance-item-runtime-source-manifest.json'

CONTRACTS = '''using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ItemAppearanceUI
{
    // Projections of the original item/append-appearance/time-limit records.
    // The actual item catalog supplies these values, rather than the icon.
    public interface IAppendAppearanceItemInfo : IProfessionItemInfo
    {
        object PartInfo { get; }
        bool IsTimeLimit { get; }
        ItemTimeLimitInfo ItemTimeLimitInfo { get; }
    }
    public sealed class ItemTimeLimitInfo
    {
        public int Duration;
    }
    public sealed class AppendAppearanceInfo
    {
        public int ClassId;
        public Dictionary<Sex, int> SkinDict;
        public Dictionary<Sex, string> IconDict;
        public bool IsUseSpine;
        public IAppendAppearanceItemInfo ItemInfo;
    }
}
'''

ASSETS = '''using System;
using UnityEngine;

namespace Zjcs.Official.ItemAppearanceUI
{
    public sealed class OfficialHomeAppearanceItemAssets : ScriptableObject
    {
        [Serializable] public sealed class Sound { public uint eventId; public AudioClip clip; }
        public string manifest;
        public GameObject iconPrefab;
        public TextAsset data, texts;
        public Sound[] sounds;
        public static OfficialHomeAppearanceItemAssets LoadDefault()
        {
            var value = Resources.Load<OfficialHomeAppearanceItemAssets>("HomeAirship/Rebate/OfficialHomeAppearanceItemAssets");
            if (!value || value.manifest != "911_156995" || !value.iconPrefab || !value.data || !value.texts || value.sounds == null)
                throw new InvalidOperationException("Bind the fixed-source original appearance item assets.");
            return value;
        }
    }
}
'''


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Review the original appearance icon boundary: ' + old[:100])
    return text.replace(old, new)


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    originals = source.verify_code_files([
        code / 'client-source/ItemIconAppendAppearance.cs',
        code / 'client-source/ItemIconManager.cs', code / 'client-source/IconConfigPool.cs',
        *[code / 'common-source/Common' / (name + '.cs')
          for name in ('AppendAppearanceInfo', 'ItemTimeLimitInfo', 'ItemInfo')]])
    text = (code / 'client-source/ItemIconAppendAppearance.cs').read_text('utf-8-sig')
    text = re.sub(r'^using [^\n]+;\n', '', text, flags=re.M)
    text = replace(text, 'public class ItemIconAppendAppearance : ItemIcon',
                   'public class ItemIconAppendAppearance : ItemIcon, IHomeAwardAppearanceIcon')
    text = replace(text, 'Init(ItemInfo info)', 'Init(IProfessionItemInfo info)')
    text = replace(text, 'Init(PlayerItemDataWrap itemData)', 'Init(IProfessionItemData itemData)')
    text = text.replace('myInfo.PartInfo', 'AppearanceInfo.PartInfo')
    text = text.replace('myInfo.IsTimeLimit', 'AppearanceInfo.IsTimeLimit')
    text = text.replace('myInfo.ItemTimeLimitInfo', 'AppearanceInfo.ItemTimeLimitInfo')
    text = replace(text, 'TimeManager.Instance.GetDateTime()', 'GetDateTime()')
    start = text.index('\t\t\tGLoggerErrorInterpolatedStringHandler message =')
    end = text.index('\n\t\t}', start)
    text = text[:start] + '\t\t\tDebug.LogError("ItemIconAppendAppearance InitContent Failed! ItemId:" + myInfo.ClassId);' + text[end:]
    opening = 'public class ItemIconAppendAppearance : ItemIcon, IHomeAwardAppearanceIcon\n{'
    text = replace(text, opening, opening + '''
    private Func<DateTime> clock;
    private IAppendAppearanceItemInfo AppearanceInfo => myInfo as IAppendAppearanceItemInfo
        ?? throw new InvalidOperationException("Bind the original appearance item records.");
    public void BindClock(Func<DateTime> value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance icon.");
        clock = value ?? throw new ArgumentNullException(nameof(value));
    }
    private DateTime GetDateTime() => (clock ?? throw new InvalidOperationException("Bind the actual local clock."))();
''')
    for forbidden in ('TimeManager.', 'GLogger', 'Framework.', 'PlayerItemDataWrap'):
        if forbidden in text:
            raise ValueError('Unbound original appearance icon dependency: ' + forbidden)
    text = '''// Fixed official source 911_156995; original appearance icon state/count behavior.
using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeAwardUI;
namespace Zjcs.Official.ItemAppearanceUI
{
''' + text.strip() + '\n}\n'
    MODULE.mkdir(exist_ok=True)
    folder_meta = Path(str(MODULE) + '.meta')
    if not folder_meta.exists():
        folder_meta.write_bytes(metadata(MODULE.relative_to(ROOT).as_posix(), True))
    files = {'ItemIconAppendAppearance.cs': text, 'AppendAppearanceItemBindings.cs': CONTRACTS,
             'OfficialHomeAppearanceItemAssets.cs': ASSETS,
             'Zjcs.Official.ItemAppearanceUI.asmdef': json.dumps({
                 'name': 'Zjcs.Official.ItemAppearanceUI',
                 'references': ['Unity.ugui', 'Zjcs.Official.WorldUI', 'Zjcs.Official.ProfessionUI',
                                'Zjcs.Official.HomeAwardUI']}, indent=2) + '\n'}
    outputs = [folder_meta]
    for name, value in files.items():
        path = MODULE / name
        path.write_text(value, 'utf8', newline='\n')
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_bytes(metadata(path.relative_to(ROOT).as_posix()))
        outputs.extend((path, meta))
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, original_code=originals,
                 generator=identity(Path(__file__)), outputs={row['path']: row['sha256'] for row in map(identity, outputs)},
                 adaptations='Keep original serialized fields, initialization order, count/time rounding, selection/sex flags and clear behavior. Replace only catalog record interfaces, local clock and diagnostic logging. The original shared award appearance interface is implemented directly; selected native resources and owning item factory are verified separately.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_ICON_RUNTIME_PREPARED')


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed official appearance icon source')
    for field in ('original_code', 'outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('Original appearance icon input changed: ' + path)
    if identity(Path(__file__)) != proof['generator']:
        raise ValueError('The original appearance icon generator changed')
    print('CURRENT_APPEARANCE_ICON_RUNTIME_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    verify() if args.verify else build()
