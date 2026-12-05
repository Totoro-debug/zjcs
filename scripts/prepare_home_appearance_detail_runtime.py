"""Port the fixed-source appearance detail controllers and shared UI gray rule."""
import argparse
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_pay_info_table import metadata

MODULE = ROOT / 'unity/Assets/Game/Runtime/Official/AppearanceDetailUI'
RECEIPT = ROOT / 'assets/reference/home-appearance-detail-runtime-source-manifest.json'

CONTRACTS = '''using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.AppearanceDetailUI
{
    public interface IAppearanceItemDetailServices
    {
        ItemInfo GetItemInfo(int itemId);
        AppendAppearanceInfo GetAppearanceInfo(int itemId);
        bool IsTimeLimit(ItemInfo info);
        bool HasConfigFashionExp(int itemId, ItemType type, Quality quality);
        long GetConfigFashionExp(int itemId, ItemType type, Quality quality);
        Sex Sex { get; }
        bool GetAppearanceCanUseBySex(int itemId, Sex sex);
        void SetUIGray(GameObject target, bool gray);
        void PopupPreviewAppearance(int itemId);
        void SystemMessage(string key);
    }
}
'''


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Review the original appearance detail boundary: ' + old[:100])
    return text.replace(old, new)


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    names = ('AppearanceItemDetailDialog', 'ItemDetailDialogSexGo')
    originals = source.verify_code_files([code / (name + '.cs') for name in (*names, 'UIUtils', 'IItemDetailDialog')])
    outputs = []

    def emit(path, text):
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, 'utf8', newline='\n')
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_bytes(metadata(path.relative_to(ROOT).as_posix()))
        outputs.extend((path, meta))

    MODULE.mkdir(exist_ok=True)
    folder = Path(str(MODULE) + '.meta')
    if not folder.exists():
        folder.write_bytes(metadata(MODULE.relative_to(ROOT).as_posix(), True))
    outputs.append(folder)
    for name in names:
        text = (code / (name + '.cs')).read_text('utf-8-sig')
        text = re.sub(r'^using [^\n]+;\n', '', text, flags=re.M)
        text = re.sub(r'^\[UIWindow\([^\n]+\n', '', text, flags=re.M)
        text = re.sub(r'^\s*//IL_[^\n]+\n', '\n', text, flags=re.M)
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        text = text.replace('PlayerItemDataWrap', 'IProfessionItemData')
        text = text.replace('MultiLanguageText', 'WorldMultiLanguageText')
        opening = re.search(r'public class ' + name + r' : [^\n]+\n\{', text).group()
        text = replace(text, opening, opening + '''
    private IAppearanceItemDetailServices services;
    private IAppearanceItemDetailServices Services => services
        ?? throw new InvalidOperationException("Bind the original appearance detail services.");
    public void Bind(IAppearanceItemDetailServices value)
    {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the inactive original appearance detail.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
''')
        if name == 'AppearanceItemDetailDialog':
            text = replace(text, 'Parsers.Instance.ItemInfoParser.Get(itemId)', 'Services.GetItemInfo(itemId)')
            text = text.replace('FashionExpUtil.HasConfigFashionExp(', 'Services.HasConfigFashionExp(')
            text = text.replace('FashionExpUtil.GetConfigFashionExp(', 'Services.GetConfigFashionExp(')
            text = replace(text, 'itemInfo.IsTimeLimit', 'Services.IsTimeLimit(itemInfo)')
            text = replace(text, 'Parsers.Instance.ActivityAppearanceGiftInfoParser.GetAppearanceCanUseBySex(mItemId, MeManager.MainPlayer.Sex)',
                           'Services.GetAppearanceCanUseBySex(mItemId, Services.Sex)')
            text = replace(text, '''WindowManager.Instance.Popup((PreviewAppearanceDialog go) =>
			{
				go.Init(mItemId, PreviewAppearanceDialog.PreviewType.Appearance);
			});''', 'Services.PopupPreviewAppearance(mItemId);')
            text = replace(text, 'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_appearance_gift_not_try"));',
                           'Services.SystemMessage("ui_appearance_gift_not_try");')
            for call in ('AddListener', 'RemoveListener'):
                text = text.replace('((UnityEvent)mTryDressBtn.onClick).' + call + '((UnityAction)OnTryDressClick);',
                                    'mTryDressBtn.onClick.' + call + '(OnTryDressClick);')
        else:
            text = re.sub(r'\n\t\[Inject\]\n\tprivate IScriptableObjectConfig<GlobalUIConfig> GlobalUIConfig \{ get; set; \}\n', '\n', text)
            text = replace(text, 'Parsers.Instance.AppendAppearanceInfoParser.Get(itemId)', 'Services.GetAppearanceInfo(itemId)')
            text = replace(text, 'UIUtils.SetUIGray(GlobalUIConfig.Value, mSexData.SexGo, flag);', 'Services.SetUIGray(mSexData.SexGo, flag);')
        for forbidden in ('Parsers.', 'MeManager.', 'WindowManager.', 'GlobalUIConfig', '[Inject]', 'BroadcastManager.'):
            if forbidden in text:
                raise ValueError('Unbound original appearance detail dependency: ' + forbidden)
        emit(MODULE / (name + '.cs'), '''// Fixed official source 911_156995; original appearance detail controller.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.AppearanceDetailUI
{
''' + text.strip() + '\n}\n')
    emit(MODULE / 'AppearanceItemDetailServices.cs', CONTRACTS)
    emit(MODULE / 'OfficialAppearanceDetailAssets.cs', '''using System;
using UnityEngine;
namespace Zjcs.Official.AppearanceDetailUI
{
    public sealed class OfficialAppearanceDetailAssets : ScriptableObject
    {
        public string manifest;
        public GameObject prefab;
        public TextAsset data, texts;
        public Material imageGray, textGray;
        public static OfficialAppearanceDetailAssets LoadDefault()
        {
            var value = Resources.Load<OfficialAppearanceDetailAssets>("HomeAirship/Rebate/OfficialAppearanceDetailAssets");
            if (!value || value.manifest != "911_156995" || !value.prefab || !value.data || !value.texts || !value.imageGray || !value.textGray)
                throw new InvalidOperationException("Bind the fixed-source appearance detail assets.");
            return value;
        }
    }
}
''')
    emit(MODULE / 'Zjcs.Official.AppearanceDetailUI.asmdef', json.dumps({
        'name': 'Zjcs.Official.AppearanceDetailUI',
        'references': ['Unity.ugui', 'Zjcs.Official.WorldUI', 'Zjcs.Official.ProfessionUI',
                       'Zjcs.Official.ItemAppearanceUI', 'Zjcs.Official.ItemDetailUI', 'Zjcs.Official.HomeAwardUI']}, indent=2) + '\n')

    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, original_code=originals,
                 generator=identity(Path(__file__)), outputs={row['path']: row['sha256'] for row in map(identity, outputs)},
                 shared_gray=identity(ROOT / 'unity/Assets/Game/Runtime/Official/ItemDetailUI/ItemDetailUiGray.cs'),
                 adaptations='Preserve original serialized fields, detail initialization order, fashion-value conditions, sex conflict iteration and try-dress branch. Supply actual selected item/fashion/sex, window and message owners explicitly. Reuse formal ItemDetailUiGray, whose TMP effect, separate legacy text/image materials and restoration branches match current UIUtils.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_DETAIL_RUNTIME_PREPARED')


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed-source appearance detail controllers')
    for field in ('original_code', 'outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('The original appearance detail input/output changed: ' + path)
    for field in ('generator', 'shared_gray'):
        row = proof[field]
        if identity(ROOT / row['path']) != row:
            raise ValueError('The shared appearance detail source changed: ' + row['path'])
    print('CURRENT_APPEARANCE_DETAIL_RUNTIME_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    verify() if args.verify else build()
