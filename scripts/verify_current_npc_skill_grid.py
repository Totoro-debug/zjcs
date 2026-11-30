"""Verify complete current native skill-grid class bodies and enum values."""
import hashlib
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity


def declaration(text, name):
    match = re.search(r'public (?:abstract )?(?:class|enum) '+name+r'\b', text)
    if not match: raise ValueError('Missing original native declaration: '+name)
    start = text.index('{', match.start()); depth = 1; end = start+1
    while depth:
        depth += (text[end]=='{')-(text[end]=='}'); end += 1
    return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', text[match.start():end]))


def verify():
    source = OfficialSource(); original = source.prepared_path / 'official-code'
    base = ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI'
    rows = []
    for name in ('SkillGridBase','SkillGrid','StoryTarget','ItemType'):
        path = original / ('common-source/Common' if name=='ItemType' else 'client-source') / (name+'.cs')
        source.verify_code_files([path])
        expected = path.read_text('utf-8-sig')
        if name=='SkillGridBase':
            expected = expected.replace('\t[Inject]\n\tprivate IItemIconManager ItemIconManager { get; set; }',
                '\tpublic IItemIconManager ItemIconManager { get; set; }')
        port = base / (name+'.cs')
        if declaration(expected, name) != declaration(port.read_text('utf-8-sig'), name):
            raise ValueError('Retain the entire original native class body: '+name)
        rows.append(dict(original=identity(path), port=identity(port),
            operation='Whole native declaration retained. Namespace/type aliases map existing native item icons and item data; the injected icon manager is supplied explicitly. No original methods or enum values omitted.'))
    return dict(manifest=source.version, apk_sha256=source.apk_sha256, generator=identity(Path(__file__).resolve()), classes=rows,
        boundary=identity(base / 'IItemIconManager.cs'))


if __name__ == '__main__':
    print('Verified complete current skill-grid, target and item-type declarations:', len(verify()['classes']))
