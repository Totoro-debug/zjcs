"""Recover the complete original treasure-fragment dialog and native dependencies."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets
from home_native_prefab import bind_prefab, register_script
from npc_travel_language import language
from official_source import ROOT
from prepare_current_partner_native import PartnerNativeRecovery, documents, identity
from prepare_treasure_detail_native import DetailBinding, detail_component
from prepare_treasure_piece_controls import build as controls
from prepare_treasure_ui_native import prepare as prepare_cache, DETAIL_BUNDLE

DEST = ROOT / 'unity/Assets/Game/Resources/Treasure/NativePiece'
RECEIPT = ROOT / 'assets/reference/treasure-piece-native-source-manifest.json'
SCOPE = 'zjcs:treasure-native-piece'


class PieceBinding(DetailBinding):
    def register_scripts(self):
        super().register_scripts()
        for name in ('TreasurePieceDialog','TreasureCanMergeRedDotItem'):
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePromoteUI' / (name+'.cs'))
        register_script(self, 'SlicedFilledImage', ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/SlicedFilledImage.cs')

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is None or obj.type.name != 'GameObject':
            return super().load(source_guid)
        path = self.native_path(source_guid, obj)
        relative = path.relative_to(self.native).as_posix()
        native = documents(path.read_text('utf8'))
        root, = [key for key, value in native.items() if 'GameObject' in value and
                 (native[value['GameObject']['m_Component'][0]['component']['fileID']].get('Transform') or
                  native[value['GameObject']['m_Component'][0]['component']['fileID']].get('RectTransform'))['m_Father']['fileID'] == 0]
        token = hashlib.md5((SCOPE + ':prefab:' + identity(obj)).encode()).hexdigest()
        result = dict(fileID=root, guid=token, type=3)
        self.redirects[source_guid] = result
        self.script_guids.add(token)
        name = 'PiecePrefab_' + hashlib.sha256(identity(obj).encode()).hexdigest()[:16]
        bundle = self.recovery.apk.provenance(obj)['bundle']
        _, _, actual, selection = bind_prefab(self, bundle, relative, name, SCOPE,
            source_root=obj, native_root_id=root, prepare_component=detail_component,
            external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
        if actual != result:
            raise ValueError('Original fragment dependency identity changed')
        self.prefab_selections[identity(obj)] = dict(path=relative, output=name + '.prefab',
                                                    pointer=result, selection=selection)
        return result


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    expected, receipt = controls()
    if (ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePromoteUI/TreasurePieceDialog.cs').read_bytes() != expected:
        raise ValueError('Generate the original fragment controller first')
    work = work.resolve(); cache = prepare_cache()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Reuse an owned isolated validation workspace')
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=DETAIL_BUNDLE)
    try:
        binding = PieceBinding(work, recovery=recovery, guid_prefix=SCOPE + ':')
        _, staged, prefab, selection = bind_prefab(binding, DETAIL_BUNDLE,
            'Prefabs/UI/ItemDetail/TreasurePieceDialog.prefab', 'TreasurePieceDialog', SCOPE,
            prepare_component=detail_component, external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
        keys = set()
        def collect(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == 'myKey' and isinstance(child, str) and child: keys.add(child)
                    collect(child)
            elif isinstance(value, list):
                for child in value: collect(child)
        for _, _, value in binding.queue: collect(value)
        source = recovery.apk.source
        texts, proofs = language(keys, source); binding.inputs.update(proofs)
        missing = keys - texts.keys()
        literals={key for key in missing if re.fullmatch(r'[+-]\d+|\{0\}|\{0\}/\{1\}|\{0\}<color=#[a-fA-F0-9]+>/\{1\}</color>',key)}
        if missing-literals: raise ValueError('Missing original fragment dialog labels: ' + repr(missing-literals))
        texts.update({key:key for key in literals})
        payload = dict(Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())])
        binding.queue.append((Path('piece-texts.json'), hashlib.md5((SCOPE + ':texts').encode()).hexdigest(),
                              (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode()))
        outputs = write_staged_assets(binding.queue, staged)
        outputs.update(binding.stage_dynamic_sprites(staged))
        partial = work / 'piece-partial-installed.json'
        previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else (
            json.loads(partial.read_bytes()) if partial.exists() else {})
        previous = {name: expected for name, expected in previous.items()
                    if (ROOT / name).resolve().is_relative_to(DEST.resolve())}
        for name, expected in previous.items():
            path = (ROOT / name).resolve()
            if not path.is_relative_to(DEST.resolve()) or sha(path) != expected:
                raise ValueError('Previously installed fragment payload differs: ' + name)
        installed = install_staged_assets(work, staged, outputs, DEST, 'treasure-piece-native', previous_outputs=previous)
        for path in (Path(__file__), ROOT / 'scripts/prepare_treasure_piece_controls.py',
                     ROOT / 'assets/reference/treasure-piece-controls-source-manifest.json',
                     ROOT / 'scripts/prepare_treasure_detail_native.py', ROOT / 'scripts/home_native_prefab.py',
                     ROOT / 'scripts/home_native_assets.py'):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        RECEIPT.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
            inputs=binding.inputs, outputs=installed, prefab=prefab, selection=selection, native_scripts=binding.script_sources,
            recovery=recovery.proof, resources=binding.proof, audio=binding.audio_proof,
            extra_prefabs=binding.prefab_selections, builtin_sprites=binding.builtin_sprites,
            dynamic_sprites=list(binding.detail_sprite_converter.sprites.values()) if hasattr(binding, 'detail_sprite_converter') else [],
            dynamic_textures=list(binding.detail_sprite_converter.textures.values()) if hasattr(binding, 'detail_sprite_converter') else [],
            language_keys=sorted(keys), scope='Complete current original fragment detail hierarchy, its merge/training controls, states, progress bars, property preview, fonts, sprites, animation and sound bindings. No screenshot or replacement layout is used.'),
            ensure_ascii=False, indent=2) + '\n', 'utf8')
        print('TREASURE_PIECE_NATIVE_INSTALLED', len(installed), 'files', flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
