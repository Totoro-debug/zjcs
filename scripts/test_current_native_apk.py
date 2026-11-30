"""Check latest-APK union priority, real dependency resolution and rejection boundaries."""
import json
import os
from pathlib import Path
from unittest.mock import patch

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


def verify(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    assert source.version == '911_156995'
    cache = source.prepared_path / 'native-conversion'
    bundle = 'defaultpackage_assets_prefabs_ecentity_fight_fightskill_10790.bundle'
    read_bytes = Path.read_bytes
    with CurrentNativeApk(cache, source.version) as apk:
        assert not set(apk.retained) & set(apk.reader._indexes['DefaultPackage'])
        objects = apk.objects(bundle)
        root, = (obj for obj in objects if obj.type.name == 'GameObject' and obj.read().m_Name == '10790')
        provenance = apk.provenance(root)
        assert provenance['manifest'] == source.apk_version and provenance['source_manifest'] == source.version
        materials = 0
        for obj in objects:
            if obj.type.name != 'ParticleSystemRenderer':
                continue
            for pointer in obj.read().m_Materials:
                if not pointer.m_PathID:
                    continue
                material = pointer.deref().read()
                assert material.m_Shader.deref().read().m_ParsedForm.m_Name == 'Effect/Noise_Mask_Pro'
                materials += 1
        assert materials > 0
        cached = (cache / apk.retained[bundle]['output']).resolve()
        apk.loaded.pop(bundle)

        def corrupt(path):
            raw = read_bytes(path)
            return raw[:-1] + bytes([raw[-1] ^ 1]) if path.resolve() == cached else raw

        with patch.object(Path, 'read_bytes', corrupt):
            try:
                apk.load(bundle)
                raise AssertionError('A changed native input was accepted')
            except ValueError as error:
                assert 'differs from the selected APK' in str(error)
    manifest = (cache / 'source-manifest.json').resolve()

    def wrong_source(path):
        raw = read_bytes(path)
        if path.resolve() != manifest:
            return raw
        value = json.loads(raw)
        value['manifest'] = '884_156692'
        return json.dumps(value).encode('utf-8')

    with patch.object(Path, 'read_bytes', wrong_source):
        try:
            with CurrentNativeApk(cache, source.version):
                raise AssertionError('A different source selection was accepted')
        except ValueError as error:
            assert 'different selected source' in str(error)
    result = dict(passed=True, checks=4, latest_apk_root=provenance,
                  resolved_particle_materials=materials,
                  boundaries=['current manifest wins', 'real APK root and shader dependencies',
                              'changed cache is rejected', 'different source is rejected'])
    (work / 'current-native-apk-result.json').write_bytes((json.dumps(result, indent=2) + '\n').encode('utf-8'))
    print('Current native APK reader checks passed: 4')


if __name__ == '__main__':
    verify(Path(os.environ['ZJCS_VALIDATION_DIR']))
