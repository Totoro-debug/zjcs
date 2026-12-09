"""Port the pinned gem icon against the shared native item icon and resource bag."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_partner_ui_helpers import meta
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI'
RECEIPT = ROOT / 'assets/reference/gem-item-icon-controls-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/ItemIconGem.cs'
    language = code / 'common-source/Common/LanguageUtils.cs'
    position = code / 'common-source/Common/EquipPos.cs'
    resources = code / 'framework-firstpass-source/ResourceLoaderExtensions.cs'
    inputs = source.verify_code_files([original, language, position, resources])
    load_sprite = original_method(resources.read_text('utf-8-sig'), 'public static AssetOperationHandle<Sprite> LoadSprite(this IResourceLoader resourceLoader, string spriteName)')
    if 'returnresourceLoader.LoadAsset<Sprite>("Assets/Image/"+spriteName);' not in re.sub(r'\s+', '', load_sprite):
        raise ValueError('Reconcile the original sprite address prefix')
    text = re.sub(r'^using [^\n]+\n', '', original.read_text('utf-8-sig'), flags=re.M)
    text = text.replace('private DisposableBag mDisposableBag;',
                        'private ProfessionResourceOperationBag mDisposableBag;')
    text = re.sub(r'\[Inject\]\s*private IResourceLoader ResourceLoader \{ get; set; \}',
                  'public IGemItemIconServices Services { get; set; }', text)
    text = text.replace('ItemInfo info', 'IProfessionItemInfo info')
    text = text.replace('mDisposableBag = default;', 'mDisposableBag = new ProfessionResourceOperationBag();')
    text = text.replace('new LanguageUtils.TextKeyArgWrap("GemItem.Rank", rank)',
                        'new ProfessionItemText { Key = "GemItem.Rank", Args = new object[] { rank } }')
    text = text.replace('myInfo.Rank', 'Services.GetRank(myInfo)')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(LanguageUtils.GetInlaidIcon(pos)), ref mDisposableBag)',
                        'mDisposableBag.Add(Services.Resources.LoadAsset<Sprite>("Assets/Image/" + GemItemIconLanguage.GetInlaidIcon(pos)))')
    text = text.replace('mDisposableBag.Dispose();', 'mDisposableBag?.Dispose();')
    for token in (r'\bDisposableBag\b', r'\[Inject\]', r'\bIResourceLoader\b', r'LanguageUtils\.', r'\bAssetOperationHandle\b', r'\bItemInfo info'):
        if re.search(token, text):
            raise ValueError('Unbound gem icon dependency: ' + token)
    helper = original_method(language.read_text('utf-8-sig'), 'public static string GetInlaidIcon(EquipPos pos)')
    # The common icon already owns this exact official enum; do not introduce another copy.
    bound_position = (DEST / 'EquipPos.cs').read_text('utf-8-sig')
    body = re.search(r'public enum EquipPos\s*(\{[^}]+\})', position.read_text('utf-8-sig'))[1]
    if re.sub(r'\s+', '', body) != re.sub(r'\s+', '', re.search(r'public enum EquipPos\s*(\{[^}]+\})', bound_position)[1]):
        raise ValueError('Shared original equipment position enum differs')
    outputs = {
        DEST / 'ItemIconGem.cs': ('// Complete original gem icon; explicit local resource and item-rank services.\n'
            'using UnityEngine;\nusing UnityEngine.UI;\nnamespace Zjcs.Official.ProfessionUI {\n' + text + '\n}\n').encode(),
        DEST / 'IGemItemIconServices.cs': ('''namespace Zjcs.Official.ProfessionUI {
public interface IGemItemIconServices {
    IProfessionImageResourceLoader Resources { get; }
    int GetRank(IProfessionItemInfo info);
}
internal static class GemItemIconLanguage {
''' + helper + '\n}\n}\n').encode(),
    }
    hashes = {}
    for path, raw in outputs.items():
        if check:
            if path.read_bytes() != raw:
                raise ValueError('Original gem icon port differs: ' + str(path))
        else:
            if not path.exists() or path.read_bytes() != raw:
                path.write_bytes(raw)
            meta(path)
        hashes[path.relative_to(ROOT).as_posix()] = sha(raw)
        sidecar = Path(str(path) + '.meta')
        hashes[sidecar.relative_to(ROOT).as_posix()] = sha(sidecar.read_bytes())
    for path in (Path(__file__), DEST / 'EquipPos.cs', DEST / 'ProfessionImageResourceBridge.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validation = [ROOT / 'scripts/test_gem_item_icon.ps1', ROOT / 'scripts/fixtures/gem_item_icon_validation.cs']
    record = dict(manifest=source.version, inputs=inputs, outputs=hashes,
        validation_inputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in validation},
        adaptations=['Keep all original gem icon fields and method bodies; inject item-rank/resource services.',
                     'Reuse the shared original item icon, equipment-position enum, text packet and ordered resource bag.',
                     'Preserve the exact original inlaid icon path and Init/Clear order.'],
        scope='Shared original gem icon controller. Native resource binding, gem page and complete furnace remain separate.')
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Gem icon controller receipt differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified original gem item icon:', source.version, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
