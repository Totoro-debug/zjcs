"""Port the complete current equipment-icon declarations at explicit service boundaries."""
import hashlib
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI'
RECEIPT = ROOT / 'assets/reference/character-ui/equipment-icons-runtime-source-manifest.json'
NAMES = ('ItemIconEquip', 'ItemIconMiniGem', 'EquipLockUI')


def replace(text, old, new):
    if old not in text:
        raise ValueError('Original equipment icon boundary changed: ' + old)
    return text.replace(old, new)


def port(name, text):
    text = text.replace('\r\n', '\n')
    for line in ('using Common;\n', 'using Framework;\n', 'using Framework.DependencyInjection;\n', 'using R3;\n'):
        text = text.replace(line, '')
    text = re.sub(r'^\s*//IL_[^\n]*\n', '\n', text, flags=re.M)
    text = replace(text, '\t[Inject]\n\tprivate IResourceLoader ResourceLoader { get; set; }',
        '\tpublic IEquipmentIconServices Services { get; set; }\n'
        '\tprivate readonly List<IDisposable> resourceHandles = new List<IDisposable>();\n'
        '\tprivate T Keep<T>(IProfessionAssetOperation<T> handle) where T : UnityEngine.Object { resourceHandles.Add(handle); return handle.Result; }\n'
        '\tprivate void ReleaseResources() { foreach (var handle in resourceHandles) handle.Dispose(); resourceHandles.Clear(); }') if name != 'EquipLockUI' else text
    text = text.replace('\tprivate DisposableBag mDisposableBag;\n', '')
    text = text.replace('\t\tmDisposableBag = default;\n', '')
    text = text.replace('mDisposableBag.Dispose();', 'ReleaseResources();')
    text = text.replace('MeManager.MainPlayer', 'Services.Player')
    text = text.replace('EquipPos ', 'int ').replace('Profession profession', 'int profession')
    text = text.replace('private GemType mGemType;', 'private int mGemType;')
    text = text.replace('private EquipInfo mEquipInfo;', 'private EquipmentIconInfo mEquipInfo;')
    text = text.replace('info.PartInfo as EquipInfo', '((IEquipmentIconInfo)info).PartInfo as EquipmentIconInfo')
    text = text.replace('itemData.PlayerId', '((IEquipmentIconItem)itemData).PlayerId')
    text = text.replace('itemData.ItemIndex', '((IEquipmentIconItem)itemData).ItemIndex')
    text = text.replace('myItemData.ItemIndex', '((IEquipmentIconItem)myItemData).ItemIndex')
    text = text.replace('myItemData.Info.ItemType', '((IEquipmentIconInfo)myItemData.Info).ItemType')
    text = text.replace('myInfo.ItemType', '((IEquipmentIconInfo)myInfo).ItemType')
    if name == 'ItemIconEquip':
        text = replace(text, 'Parsers.Instance.EquipTypeInfoParser.GetEquipPosByItemType(', 'Services.PositionForItemType(')
        text = replace(text, 'Parsers.Instance.EquipTypeInfoParser.CanEquip(', 'Services.CanEquip(')
        text = replace(text, 'Parsers.GameSettings.EquipInlayCountLimit', 'Services.EquipInlayCountLimit')
        text = replace(text, 'PlanesInfoUtils.PlanesRank', 'Services.PlanesRank')
        text = replace(text, 'myItemData.GetItemParamEquip();', '((IEquipmentIconItem)myItemData).ValidateEquipmentParameters();')
        text = replace(text, 'Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(LanguageUtils.GetInlaidIcon(equipPosByItemType)), ref mDisposableBag).Result',
            'Keep(Services.LoadSprite(Services.InlaidIconPath(equipPosByItemType)))')
        text = replace(text, 'UIUtils.Instantiate<ItemIconMiniGem>(', 'Services.InstantiateMiniGem(')
    elif name == 'ItemIconMiniGem':
        text = replace(text, 'GemPartInfo gemPartInfo = Parsers.Instance.GemPartInfoParser.Get(gemClassId);',
            'EquipmentIconGemInfo gemPartInfo = Services.GemInfo(gemClassId);')
        text = replace(text, 'Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(LanguageUtils.GetMiniGemIconPath(mGemType)), ref mDisposableBag).Result',
            'Keep(Services.LoadSprite(Services.MiniGemIconPath(mGemType)))')
    else:
        text = replace(text, '\tprivate ulong mItemIndex;', '\tprivate ulong mItemIndex;\n\tpublic IEquipmentIconServices Services { get; set; }')
        text = replace(text, 'ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerSetEquipLocked(new PlayerSetEquipLockedRequest\n\t\t{\n\t\t\tIndex = mItemIndex,\n\t\t\tLocked = !locked\n\t\t}).OnComplete +=', 'Services.SetEquipLocked(mItemIndex, !locked,')
        text = replace(text, '\t\t\tRefreshLockedUI();\n\t\t};', '\t\t\tRefreshLockedUI();\n\t\t});')
        text = replace(text, 'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_tip_equip_lock"));', 'Services.SystemMessage("ui_tip_equip_lock");')
        text = replace(text, 'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_tip_equip_unlock"));', 'Services.SystemMessage("ui_tip_equip_unlock");')
    header = '''// Complete current official declaration; local player/resource/service boundaries only.
using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.EquipmentUI
{
'''
    return header + text + '\n}\n'


def prepare():
    source = OfficialSource()
    inputs = source.verify_code_files([source.prepared_path / 'official-code/client-source' / (name + '.cs') for name in NAMES])
    outputs = {}
    for name in NAMES:
        original = source.prepared_path / 'official-code/client-source' / (name + '.cs')
        text = port(name, original.read_text('utf-8-sig'))
        path = DEST / (name + '.cs')
        if path.exists() and path.read_text('utf8') != text:
            previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
            if hashlib.sha256(path.read_bytes()).hexdigest() != previous.get('outputs', {}).get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve changed equipment icon port: ' + str(path))
        path.write_text(text, 'utf8', newline='\n')
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:equipment-icon:' + name).encode()).hexdigest() + '\nMonoImporter:\n  externalObjects: {}\n', 'utf8')
        for item in (path, meta):
            outputs[item.relative_to(ROOT).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    for path in (Path(__file__).resolve(), DEST / 'EquipmentIconServices.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, scope='Complete equipment/mini-gem/lock declarations retained; explicit player, parsed metadata, sprite leases and transport services require a local host.'), ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Ported complete current equipment, mini-gem and lock icon declarations', flush=True)


if __name__ == '__main__':
    prepare()
