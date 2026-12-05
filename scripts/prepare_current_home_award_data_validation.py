"""Exercise the installed current award data through the original graphical queue."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from validation_workspace import require_temporary_unity_project


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert Path(marker['repository']).resolve() == ROOT
    project = require_temporary_unity_project(work / 'award-unity')
    relative = 'Assets/Game/Resources/Home/home-award-queue-data.json'
    data_path = ROOT / 'unity' / relative
    assert (project / relative).read_bytes() == data_path.read_bytes()
    data = json.loads(data_path.read_bytes())
    assert data['manifest'] == OfficialSource().version
    assert 'ChatMentionColor' not in data['global_colors']
    assert {'Green', 'White', 'TextColorConfig'} <= data['global_colors'].keys()
    source = ROOT / 'scripts/fixtures/home_award_queue_validation.cs'
    text = source.read_text(encoding='utf-8-sig')
    old = 'Resources.Load<TextAsset>("home-award-queue-fixture")'
    assert text.count(old) == 1
    text = text.replace(old, 'Resources.Load<TextAsset>("Home/home-award-queue-data")')
    old = '        SessionState.SetBool(Key, false);\n        if (error != null)'
    assert text.count(old) == 1
    text = text.replace(old, '''        SessionState.SetBool(Key, false);
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
            "current-award-data-result.json"), error == null ? "{\\"passed\\":true}" : "{\\"passed\\":false}");
        if (error != null)''')
    old_capture = '        Canvas.ForceUpdateCanvases(); camera.Render();'
    assert text.count(old_capture) == 1
    text = text.replace(old_capture, '''        Canvas.ForceUpdateCanvases();
        foreach (var label in canvas.GetComponentsInChildren<TMP_Text>())
        {
            label.ForceMeshUpdate();
            Debug.Log("CURRENT_AWARD_TEXT: " + label.text + " vertices=" + label.mesh.vertexCount
                + " shader=" + label.fontSharedMaterial.shader.name + " supported=" + label.fontSharedMaterial.shader.isSupported
                + " alpha=" + label.color.a + " texture=" + label.fontSharedMaterial.mainTexture);
        }
        camera.Render();''')
    folder = project / 'Assets/CurrentHomeAwardDataValidation'
    if folder.exists():
        prior = json.loads((work / 'current-award-data-validation-inputs.json').read_bytes())
        assert sha(folder / 'HomeAwardQueueValidation.cs') == prior['fixture_sha256']
    folder.mkdir(exist_ok=True)
    (folder / 'HomeAwardQueueValidation.cs').write_text(text, encoding='utf-8')
    references = ['Unity.ugui', 'Unity.TextMeshPro', 'Zjcs.Official.HomeAwardUI',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Official.HomeHangUpWindowsUI', 'Zjcs.Offline.HomeHudUI',
        'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.ProfessionUI', 'Coffee.UIParticle']
    (folder / 'Zjcs.CurrentHomeAwardDataValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.CurrentHomeAwardDataValidation', references=references,
        includePlatforms=['Editor']), indent=2) + '\n', encoding='utf-8')
    inputs = {path.relative_to(ROOT).as_posix(): sha(path) for path in (
        data_path, source, Path(__file__), ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeBedAwards.cs')}
    (work / 'current-award-data-validation-inputs.json').write_text(json.dumps(dict(
        manifest=data['manifest'], inputs=inputs, fixture_sha256=sha(folder / 'HomeAwardQueueValidation.cs'),
        scope='Installed current JSON, original reward merge, item color and extra split, simulated pointer, queue timing and subscription disposal.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Prepared original graphical queue using the installed current award JSON.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
