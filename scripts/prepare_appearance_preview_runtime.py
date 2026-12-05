"""Port the complete fixed-source generic appearance preview controllers."""
import argparse
import json
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_pay_info_table import metadata

MODULE = ROOT / 'unity/Assets/Game/Runtime/Official/AppearancePreviewUI'
RECEIPT = ROOT / 'assets/reference/appearance-preview-runtime-source-manifest.json'
HEADER = '''// Fixed official source 911_156995; generic appearance preview.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.WorldUI;
using PlayerAnimationAppearance = Zjcs.Official.CombatAppearance.PlayerAnimationAppearance;
using Profession = Zjcs.Official.ProfessionUI.Profession;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using Object = UnityEngine.Object;
namespace Zjcs.Official.AppearancePreviewUI
{
'''
CONTRACTS = '''using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.AppearancePreviewUI
{
    public interface IAppearancePreviewPlayer
    {
        long Id { get; }
        Sex Sex { get; }
        Profession Profession { get; }
        AppearanceData AppearanceData { get; }
        Profession GetSafeProfession();
    }
    public interface IAppearancePreviewProfessions
    {
        ProfessionAppearanceBaseInfo Get(Profession profession);
        Profession GetProfessionsSerial(Profession profession);
        bool BodyClotheIsProfessionAppearance(int id);
        IEnumerable<Profession> GetProfessionsByRank(int rank);
        bool TryGetAppendAppearanceRewardItemId(Profession profession, Sex sex, SkinType type, out int result);
    }
    public interface IAppearancePreviewServices
    {
        IAppearancePreviewPlayer Player { get; }
        ProfessionAppearanceTables Tables { get; }
        IAppearancePreviewProfessions Professions { get; }
        ItemInfo GetItemInfo(int id);
        AppendAppearanceInfo GetAppearanceInfo(int id);
        bool IsHonorItemType(ItemType type);
        IEnumerable<SkinType> ProfessionSkinTypeList { get; }
        List<EquipPos> GetEquipPosByProfession(Profession profession);
        SkinType ToSkinType(ItemType type);
        AppearanceData CloneAppearance();
        bool IsFilterSkinInfo(SpineSkinInfo current, SpineSkinInfo target);
        string GetProfessionIdStr(Profession profession);
        void PlayAnimation(Component graphic, string name, bool loop);
    }
    public interface IAppearancePreviewIcons
    {
        ItemIcon GetIcon(int itemId, Transform parent);
        void RecycleIcon(ItemIcon icon);
    }
}
'''


def original_text(path):
    text = path.read_text('utf-8-sig')
    text = re.sub(r'^using [^\n]+;\n', '', text, flags=re.M)
    text = re.sub(r'^\[UIWindow\([^\n]+\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]+\n', '\n', text, flags=re.M)
    return text


def logging(text):
    # Only replace unavailable logging machinery. Branches, returns and
    # mutations surrounding every diagnostic retain the original order.
    start = re.compile(r'(?m)^\s*(?:GLoggerErrorInterpolatedStringHandler )?message = new GLoggerErrorInterpolatedStringHandler\(')
    while match := start.search(text):
        end = text.index(';', text.index('Log.Error(', match.end())) + 1
        block = text[match.start():end]
        literals = re.findall(r'message.AppendLiteral\(("(?:[^"\\]|\\.)*")\);', block)
        message = ' + '.join(literals) if literals else '"Original appearance preview diagnostic"'
        text = text[:match.start()] + '\n        Debug.LogError(' + message + ');' + text[end:]
    text = re.sub(r'^\s*GLoggerErrorInterpolatedStringHandler message;\n', '\n', text, flags=re.M)
    text = re.sub(r'^\s*bool enabled;\n', '\n', text, flags=re.M)
    return text


def bind(text, name, service_type):
    opening = re.search(r'public class ' + name + r' : [^\n]+\n\{', text).group()
    return text.replace(opening, opening + '''
    private TYPE services;
    private TYPE Services => services ?? throw new InvalidOperationException("Bind the original preview services.");
    public void Bind(TYPE value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance preview.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
'''.replace('TYPE', service_type), 1)


def build():
    source = OfficialSource(); code = source.prepared_path / 'official-code/client-source'
    names = ('PreviewAppearance', 'PreviewAppearanceDialog', 'PreviewAnimConfigItem', 'PreviewAnimData')
    originals = source.verify_code_files([code / (name + '.cs') for name in names])
    outputs = []
    MODULE.mkdir(exist_ok=True)
    def emit(path, text, folder=False):
        if not folder: path.write_text(text, 'utf8', newline='\n')
        meta = path.with_name(path.name + '.meta')
        if not meta.exists(): meta.write_bytes(metadata(path.relative_to(ROOT).as_posix(), folder))
        outputs.extend(([path] if not folder else []) + [meta])
    emit(MODULE, '', True)
    for name in names:
        text = original_text(code / (name + '.cs'))
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        if name == 'PreviewAppearance':
            text = bind(logging(text), name, 'IAppearancePreviewServices')
            text = text.replace('private Player mPlayer;', 'private IAppearancePreviewPlayer mPlayer;')
            text = text.replace('protected SkeletonGraphic mSkeletonGraphic;', 'protected Component mSkeletonGraphic;')
            text = text.replace('MeManager.MainPlayer', 'Services.Player')
            text = text.replace('Parsers.Instance.ProfessionBaseInfoParser', 'Services.Professions')
            text = text.replace('ProfessionBaseInfoParser professionBaseInfoParser', 'IAppearancePreviewProfessions professionBaseInfoParser')
            text = text.replace('ProfessionBaseInfo professionBaseInfo', 'ProfessionAppearanceBaseInfo professionBaseInfo')
            text = text.replace('Parsers.Instance.EquipTypeInfoParser.GetEquipPosByProfession', 'Services.GetEquipPosByProfession')
            text = text.replace('Parsers.GameSettings.ProfessionSkinTypeList', 'Services.ProfessionSkinTypeList')
            text = text.replace('Parsers.GameSettings.HonorItemTypes.Contains', 'Services.IsHonorItemType')
            text = text.replace('ItemInfoParser itemInfoParser = Parsers.Instance.ItemInfoParser;', 'Func<int, ItemInfo> itemInfoParser = Services.GetItemInfo;')
            text = text.replace('itemInfoParser.Get(', 'itemInfoParser(')
            text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItemInfo(')
            text = text.replace('AppendAppearanceInfoParser appendAppearanceInfoParser', 'ProfessionAppendAppearanceInfoParser appendAppearanceInfoParser')
            text = text.replace('Parsers.Instance.AppendAppearanceInfoParser.Get(mPreviewItemId)', 'Services.GetAppearanceInfo(mPreviewItemId)')
            for parser in ('AppendAppearanceInfoParser', 'SpineSkinInfoParser', 'CharacterSkinInfoParser'):
                text = text.replace('Parsers.Instance.' + parser, 'Services.Tables.' + parser)
            text = text.replace('AppearanceUtils.GetDeepCopyAppearanceData()', 'Services.CloneAppearance()')
            text = text.replace('AppearanceUtils.IsFilterSkinInfo(', 'Services.IsFilterSkinInfo(')
            text = text.replace('AppearanceUtils.GetProfessionIdStr(', 'Services.GetProfessionIdStr(')
            text = text.replace('AppearanceAnimUtils.PlayAnimation(', 'Services.PlayAnimation(')
            text = text.replace('itemInfo.ItemType.ToSkinType()', 'Services.ToSkinType(itemInfo.ItemType)')
            text = text.replace('mCurProfession, mAppearanceData)', '(int)mCurProfession, mAppearanceData)')
            for call in ('AddListener', 'RemoveListener'):
                text = text.replace('((UnityEvent)mChangeAnimBtn.onClick).' + call + '((UnityAction)OnChangeAnim);',
                                    'mChangeAnimBtn.onClick.' + call + '(OnChangeAnim);')
        elif name == 'PreviewAppearanceDialog':
            text = bind(text, name, 'IAppearancePreviewIcons')
            text = re.sub(r'\n\t\[Inject\]\n\tprivate IItemIconManager ItemIconManager \{ get; set; \}\n', '\n', text)
            text = text.replace('ItemIconManager', 'services')
        for forbidden in ('Parsers.', 'MeManager.', 'AppearanceUtils.', 'AppearanceAnimUtils.', '[Inject]', 'GLogger', 'Log.Error'):
            if forbidden in text: raise ValueError('Unbound original preview dependency: ' + forbidden)
        emit(MODULE / (name + '.cs'), HEADER + text.strip() + '\n}\n')
    emit(MODULE / 'AppearancePreviewServices.cs', CONTRACTS)
    emit(MODULE / 'OfficialAppearancePreviewAssets.cs', '''using System;
using UnityEngine;
namespace Zjcs.Official.AppearancePreviewUI
{
    public sealed class OfficialAppearancePreviewAssets : ScriptableObject
    {
        public string manifest;
        public GameObject prefab;
        public TextAsset data, texts;
        public static OfficialAppearancePreviewAssets LoadDefault()
        {
            var value = Resources.Load<OfficialAppearancePreviewAssets>("HomeAirship/Rebate/OfficialAppearancePreviewAssets");
            if (!value || value.manifest != "911_156995" || !value.prefab || !value.data || !value.texts)
                throw new InvalidOperationException("Bind the fixed-source original appearance preview assets.");
            return value;
        }
    }
}
''')
    emit(MODULE / 'Zjcs.Official.AppearancePreviewUI.asmdef', json.dumps(dict(name='Zjcs.Official.AppearancePreviewUI', references=[
        'Unity.ugui', 'Zjcs.Official.WorldUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.CombatAppearance',
        'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.TeamUI', 'Zjcs.Official.HomeAwardUI', 'Zjcs.Official.ItemAppearanceUI']), indent=2) + '\n')
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        original_code=originals, generator=identity(ROOT / 'scripts/prepare_appearance_preview_runtime.py'),
        outputs={row['path']: row['sha256'] for row in map(identity, outputs)},
        adaptations='Retain the complete original preview/animation selection, cloned appearance, profession fallback, weapon reset, conflict and binding removal, outfit mapping, window state and icon recycling. Bind the existing formal player/appearance parsers and native graphic/animation services explicitly; replace only unavailable diagnostic logging.'), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_PREVIEW_RUNTIME_PREPARED')


def verify():
    proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed-source original generic preview controllers')
    for field in ('original_code', 'outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('Original preview source changed: ' + path)
    row = proof['generator']
    if identity(ROOT / row['path']) != row: raise ValueError('Restage the original preview controllers')
    print('CURRENT_APPEARANCE_PREVIEW_RUNTIME_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    verify() if args.verify else build()
