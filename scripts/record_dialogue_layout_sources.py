"""Verify the current official fields restored by the legacy dialogue renderer."""
import hashlib
import json
import struct
from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas
from prepare_character_creation_opening import decode_text


def main():
    apk = Apk()
    schemas = ScriptSchemas(code_root=ROOT / '.tools/source-packages/current' / apk.version / 'official-code')
    records = []

    def record(obj, path, fields):
        records.append(dict(path=path, source=apk.provenance(obj),
            raw_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), fields=fields))

    def walk(obj, path=''):
        go = obj.read()
        path += '/' + go.m_Name
        for entry in go.m_Component:
            component = entry.component.deref()
            if component.type.name == 'RectTransform':
                for child in component.read().m_Children:
                    walk(child.read().m_GameObject.deref(), path)
            elif component.type.name == 'MonoBehaviour':
                name = component.read(check_read=False).m_Script.read().m_ClassName
                if name == 'SafeArea' and go.m_Name == 'Content':
                    original = schemas.read(component)
                    fields = {key: original[key] for key in ('PaddingTop', 'PaddingBottom', 'DisableTopAdapt', 'DisableBottomAdapt')}
                    assert fields == dict(PaddingTop=0, PaddingBottom=0, DisableTopAdapt=0, DisableBottomAdapt=1)
                    record(component, path, fields)
                elif name == 'TextMeshProUGUI' and go.m_Name == 'TalkText':
                    original = decode_text(component.get_raw_data(), go.m_Name)
                    fields = {key: original[key] for key in ('font_size', 'auto_sizing', 'font_size_range', 'word_wrap')}
                    assert fields == dict(font_size=42, auto_sizing=True, font_size_range=[18, 42], word_wrap=True)
                    record(component, path, fields)

    for name in ('TalkDialog', 'OptionTalkDialog'):
        walk(apk.asset('prefabs_ui_story', '/' + name + '.prefab'))
    assert len(records) == 4
    canvas = apk.asset('prefabs_ui_map_world', '/WorldCanvas.prefab')
    for entry in canvas.read().m_Component:
        component = entry.component.deref()
        if component.type.name != 'MonoBehaviour':
            continue
        if component.read(check_read=False).m_Script.read().m_ClassName != 'CanvasScaler':
            continue
        raw = component.get_raw_data()
        assert len(raw) == 80
        mode, ppu, factor, width, height, match, ratio = struct.unpack_from('<i4fif', raw, 32)
        fields = dict(scaleMode=mode, referencePixelsPerUnit=ppu, scaleFactor=factor,
            referenceResolution=[width, height], screenMatchMode=match, matchWidthOrHeight=ratio)
        assert fields == dict(scaleMode=1, referencePixelsPerUnit=100, scaleFactor=1,
            referenceResolution=[1080, 1920], screenMatchMode=1, matchWidthOrHeight=0)
        record(component, '/WorldCanvas', fields)
    assert len(records) == 5
    output = ROOT / 'assets/reference/official-map/dialogue-layout-source-manifest.json'
    output.write_text(json.dumps(dict(manifest=apk.version, components=records,
        binding='OfficialWorldUiRenderer.RestoreLegacyDialogueLayout'), ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Verified current dialogue TMP and SafeArea fields:', len(records))


if __name__ == '__main__':
    main()
