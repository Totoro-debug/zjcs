"""Bind the selected ordinary income detail images to their original sprites."""
import argparse
import hashlib
import json
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, identity
from prepare_partner_card_native import PartnerCardBinding, ROOT, guid, sha
from prepare_pet_item_detail_native import BUNDLE, DEST as SHARED, PetItemDetailBinding
from validation_workspace import validation_directory

DEST = ROOT / 'unity/Assets/Official/Home/IncomeItemDetails'
CATALOG = ROOT / 'unity/Assets/Game/Resources/Home/IncomeItemDetailImages.asset'
RECEIPT = ROOT / 'assets/reference/home-income-item-detail-images-source-manifest.json'
SHARED_RECEIPT = ROOT / 'assets/reference/pet-item-detail-native-source-manifest.json'


class IncomeDetailImagesBinding(PartnerCardBinding):
    def register_scripts(self):
        self.script_guids, self.original_refs = set(), {}

    def asset_guid(self, source_guid):
        obj = self.objects.get(source_guid)
        previous = self.previous.get('objects', {}).get(identity(obj)) if obj is not None else None
        if previous is not None:
            if previous['original_sha256'] != sha(obj.get_raw_data()) or previous['type'] != obj.type.name:
                raise ValueError('The installed income image has a different original object')
            target = DEST / previous['output']
            for path in (target, Path(str(target) + '.meta')):
                if sha(path.read_bytes()) != self.previous['outputs'][path.relative_to(ROOT).as_posix()]:
                    raise ValueError('Preserve changed installed income image: ' + str(path))
            if guid(Path(str(target) + '.meta')) != previous['guid']:
                raise ValueError('The installed income image GUID differs')
            return previous['guid']
        return hashlib.md5(('zjcs:home-income-detail-images:' + source_guid).encode()).hexdigest()

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        key = identity(obj) if obj is not None else None
        shared = self.shared['objects'].get(key, {})
        if obj is not None and obj.type.name == 'Texture2D' and shared.get('type') == 'Texture2D':
            if shared['original_sha256'] != sha(obj.get_raw_data()):
                raise ValueError('Shared native income texture has a different original object')
            target = SHARED / shared['output']
            meta = Path(str(target) + '.meta')
            for path in (target, meta):
                relative = path.relative_to(ROOT).as_posix()
                if sha(path.read_bytes()) != self.shared['outputs'][relative]:
                    raise ValueError('Shared native income texture changed: ' + relative)
                self.inputs[relative] = self.shared['outputs'][relative]
            if guid(meta) != shared['guid']:
                raise ValueError('Shared native income texture GUID changed')
            result = dict(fileID=2800000, guid=shared['guid'], type=2)
            self.redirects[source_guid] = result
            self.script_guids.add(result['guid'])
            self.borrowed[key] = shared
            return result
        return super().load(source_guid)

    def build_images(self):
        self.previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.is_file() else {}
        if self.previous and self.previous['manifest'] != self.recovery.apk.version:
            raise ValueError('Preserve income image identities from a different official source')
        self.shared = json.loads(SHARED_RECEIPT.read_bytes())
        if self.shared['manifest'] != self.recovery.apk.version:
            raise ValueError('Income and shared detail images must use the same official input')
        self.inputs[SHARED_RECEIPT.relative_to(ROOT).as_posix()] = sha(SHARED_RECEIPT.read_bytes())
        self.records = read_asset_manifest(self.recovery.apk.source.manifest_bytes('DefaultPackage', self.recovery.apk.archive))
        self.resources, self.dynamic_sources, self.borrowed = [], {}, {}
        PetItemDetailBinding.sprite(self, 'UI/ItemDetailDialog/ImgWhite_PopUps')
        for _, _, data in self.queue:
            if isinstance(data, dict):
                resolved = self.replace(data)
                data.clear()
                data.update(resolved)
        folder = self.work / 'income-detail-image-assets'
        outputs = write_staged_assets(self.queue, folder)
        script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
            m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
            m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
            m_Name=CATALOG.stem, m_EditorClassIdentifier='',
            Entries=[dict(Path=row['path'], AssetGuid=row['assetGuid'], Asset=row['asset']) for row in self.resources])
        catalog_folder = self.work / 'income-detail-image-catalog'
        catalog_outputs = write_staged_assets([(Path(CATALOG.name), hashlib.md5(b'zjcs:home-income-detail-images:catalog').hexdigest(),
            {11400000: dict(MonoBehaviour=fields)})], catalog_folder)
        for path in (Path(__file__), ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/prepare_partner_card_native.py',
                ROOT / 'scripts/prepare_pet_item_detail_native.py', script, Path(str(script) + '.meta')):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        return folder, outputs, catalog_folder, catalog_outputs


def install():
    recovery = PartnerNativeRecovery(bundle=BUNDLE)
    try:
        # The current export is a checkpoint. Each consumed sprite, dependency
        # and metadata file is checked against its recorded output hash;
        # borrowing a texture additionally requires identical original bytes.
        binding = IncomeDetailImagesBinding(validation_directory(), recovery=recovery, allow_checkpoint=True)
        folder, outputs, catalog_folder, catalog_outputs = binding.build_images()
        prior = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.is_file() else {}
        installed = install_staged_assets(binding.work, folder, outputs, DEST, 'home-income-detail-images', previous_outputs=prior)
        installed.update(install_staged_assets(binding.work, catalog_folder, catalog_outputs, CATALOG.parent,
            'home-income-detail-images-catalog', previous_outputs=prior))
        receipt = dict(manifest=recovery.apk.version, inputs=binding.inputs, outputs=installed,
            objects=binding.proof, sprites=binding.dynamic_sources, borrowed=binding.borrowed,
            scope='Original ordinary income detail quality sprite; existing verified native texture payloads are shared.')
        RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    finally:
        recovery.apk.reader.close()


def check():
    receipt = json.loads(RECEIPT.read_bytes())
    for section in ('inputs', 'outputs'):
        for relative, expected in receipt[section].items():
            if sha((ROOT / relative).read_bytes()) != expected:
                raise ValueError('Original ordinary income detail image input/output changed: ' + relative)
    print('HOME_INCOME_ITEM_DETAIL_IMAGES_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        check()
    else:
        install()
        check()
