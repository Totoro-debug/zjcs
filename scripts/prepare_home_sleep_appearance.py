"""Share the selected official appearance override between Home actors and UI."""
from official_source import current_version
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_home_auto_increase_runtime import metadata, method


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Home sleep appearance requires the selected official source')
    code = source.prepared_path / 'official-code/client-source'
    original = code / 'AppearanceSystem/AppearanceRuntimeDataOverride.cs'
    player = code / 'Home/HomePlayerBehaviour.cs'
    source.verify_code_files([original, player])
    text = original.read_text('utf-8-sig').replace('\r\n', '\n')
    text = text.replace('using AppearanceSystem.Runtime;\n', '').replace('using Common;\n', '')
    text = text.replace('namespace AppearanceSystem;', 'namespace Zjcs.Official.ProfessionUI\n{')
    text = text.replace('private List<int> mMaleOverrideList;',
        'private List<int> mMaleOverrideList;\n\tprivate readonly SpineSkinInfoParser skinParser;')
    text = text.replace('AppearanceRuntimeDataOverride(List<int>',
        'AppearanceRuntimeDataOverride(SpineSkinInfoParser skinParser, List<int>')
    text = text.replace('AppearanceRuntimeDataOverride(IEnumerable<int>',
        'AppearanceRuntimeDataOverride(SpineSkinInfoParser skinParser, IEnumerable<int>')
    text = text.replace('\n\t\tUpdateOverride(', '\n\t\tthis.skinParser = skinParser;\n\t\tUpdateOverride(')
    text = text.replace('Parsers.Instance.SpineSkinInfoParser', 'skinParser')
    text = text.replace('CreateAppearanceOverride(List<int>',
        'CreateAppearanceOverride(SpineSkinInfoParser skinParser, List<int>')
    text = text.replace('new AppearanceRuntimeDataOverride(maleOverrideList, femaleOverrideList)',
        'new AppearanceRuntimeDataOverride(skinParser, maleOverrideList, femaleOverrideList)')
    target = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceRuntimeDataOverride.cs'
    target.write_text('// Selected official appearance override; shared by scene and UI owners.\n'+text+'\n}\n', 'utf8', newline='\n')
    outputs = {p.relative_to(ROOT).as_posix(): sha(p) for p in (target, metadata(target))}
    # Preserve exact extracted host method evidence without introducing another
    # runtime implementation of the source's common override class.
    host_text = player.read_text('utf-8-sig').replace('\r\n', '\n')
    methods = {name: hashlib.sha256(method(host_text, signature).encode()).hexdigest()
        for name, signature in (
            ('SetSleepClothAppearance', 'public bool SetSleepClothAppearance(bool isWear)'),
            ('IsWearingSleepCloth', 'public bool IsWearingSleepCloth()'))}
    runtime = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionBattlePlayerResources.cs'
    outputs[runtime.relative_to(ROOT).as_posix()] = sha(runtime)
    proof = dict(manifest=source.version, generator_sha256=sha(Path(__file__)),
        inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in (original, player)},
        outputs=outputs, host_methods=methods,
        adaptation='One original override implementation with an explicit skin parser. Native HomePlayer owns the lazily-created Sleep override and restores the same saved appearance after clearing it. The host refresh endpoint is the existing native appearance binding; no wardrobe or profile mutation occurs.')
    (ROOT / 'assets/reference/home-sleep-appearance-source-manifest.json').write_text(
        json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    print('Shared official Home sleep appearance:', len(outputs), 'outputs')


if __name__ == '__main__':
    build()
