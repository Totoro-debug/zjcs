"""Port the selected original native visitor queue, pool and event host."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_visitor_views import lower_logs, replace


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorHost'
RECEIPT = ROOT / 'assets/reference/home-visitor-host-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor source')
    code = source.prepared_path / 'official-code'
    original = code / 'client-source/HomeVisitorManagerMono.cs'
    inputs = source.verify_code_files([original, code / 'client-source/IHomeVisitManager.cs',
        code / 'common-source/HomeSettings.cs'])
    text = original.read_text('utf-8-sig')
    text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', text)
    text, count = re.subn(r'\s*\[Inject\]\s*private [^\n]+ \w+ \{ get; set; \}', '', text)
    if count != 4:
        raise ValueError('Recheck original visitor host dependencies')
    text = replace(text, '\n{', '\n{\n    public IHomeVisitorHostServices Services { get; set; }')
    text = replace(text, 'private DisposableBag mDisposableBag;', 'private List<IDisposable> mDisposableBag;')
    # Only the second default assignment belongs to OnEnable. Awake still leaves
    # an empty subscription set; each enable recreates the original ordered set.
    text = replace(text, 'private void OnEnable()\n\t{\n\t\tmDisposableBag = default;',
                   'private void OnEnable()\n\t{\n\t\tmDisposableBag = new List<IDisposable>();')
    for owner, event, callback in (('HomeData', 'OnPostHomeChange', 'OnPostHomeChange'),
            ('HomeVisitorManager', 'OnVisitorAdd', 'OnVisitorAdd'),
            ('HomeVisitorManager', 'OnVisitorRemove', 'OnVisitorRemove'),
            ('HomeVisitorManager', 'OnVisitorRefresh', 'OnVisitorRefresh')):
        text = replace(text, f'Disposable.AddTo<IDisposable>({owner}.{event}.Subscribe({callback}), ref mDisposableBag);',
                       f'mDisposableBag.Add(Services.Subscribe{event[2:]}({callback}));')
    text = replace(text, 'mDisposableBag.Dispose();',
        'if (mDisposableBag != null)\n        {\n            foreach (var subscription in mDisposableBag) subscription?.Dispose();\n            mDisposableBag.Clear();\n        }')
    text = replace(text, 'MeManager.MainPlayer.Id', 'Services.MainPlayerId')
    text = replace(text, 'HomeVisitorManager.VisitorList', 'Services.VisitorList')
    text = replace(text, 'HomeSettings.Value.MaxDisplayVisitorCount', 'Services.MaxDisplayVisitorCount', 2)
    text = replace(text, 'ServiceProviderExtensions.Instantiate<HomeVisitorView>(ServiceProvider, visitorViewPrefab, mSlot, false)',
                   'Services.Instantiate(visitorViewPrefab, mSlot, false)')
    text = replace(text, 'item.Deconstruct(ref num, ref homeVisitorController);',
                   'num = item.Key;\n            homeVisitorController = item.Value;')
    text = lower_logs(text, 2)
    if any(token in text for token in ('[Inject]', 'HomeData.', 'HomeSettings.', 'HomeVisitorManager.', 'ServiceProviderExtensions.', 'Disposable.AddTo')):
        raise ValueError('Recheck native visitor host boundary')
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-host edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-host:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    target = DEST / original.name
    write(target, ('// Selected official native visitor host; see its source receipt.\n'
        'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\nusing UnityEngine.Pool;\n'
        'using Zjcs.Official.HomeVisitorViews;\nusing Zjcs.Official.HomeVisitorMotion;\n'
        'using Zjcs.Official.HomeVisitorSpots;\nusing Zjcs.Official.ProfessionUI;\n'
        'using Object = UnityEngine.Object;\nnamespace Zjcs.Official.HomeVisitorHost\n{\n' + text.strip() + '\n}\n').encode())
    meta(target)
    template = ROOT / 'scripts/templates/home_visitor_host/HomeVisitorHostServices.cs'
    target = DEST / template.name
    write(target, template.read_bytes()); meta(target)
    definition = DEST / 'Zjcs.Official.HomeVisitorHost.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeVisitorHost', references=[
        'Zjcs.Official.HomeVisitorViews', 'Zjcs.Official.HomeVisitorMotion',
        'Zjcs.Official.HomeVisitorSpots', 'Zjcs.Official.ProfessionUI']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_visitor_views.py',
                 ROOT / 'assets/reference/home-visitor-views-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeEntityBindings/AssetGuidProxy.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/MonoDictionary.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / path for path in ('scripts/fixtures/home_visitor_host_validation.cs',
        'scripts/test_home_visitor_host.ps1', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original wait/display queues, capacity and self-player branch, reverse updates, pool ownership and callback ordering are retained.',
            'Event subscriptions cross explicit host ports and are disposed in their original registration order; R3 syntax and decompiler KeyValuePair helpers are lowered.',
            'Data and view creation remain with the real local owners; the host does not generate visitor records.'],
        scope='Original native visitor event/queue/pool host. Ground resources, actual local visitor data services and full scene verification remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original native visitor host:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
