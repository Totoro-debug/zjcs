"""Port the complete official drag indicator and camera guide panel."""
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT, OfficialSource


def generate():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in
        ('DragGuide', 'GuideCameraDragPanel', 'GuideDragCameraNode', 'DragGuideNode', 'UIUtils',
         'AppearanceSystem.Runtime/YooAssetTextureLoader', 'AppearanceAssetManager')])
    destination = ROOT / 'unity/Assets/Game/Runtime/Official/StoryMasks'
    receipt_path = ROOT / 'assets/reference/official-map/story-camera-drag-runtime-source-manifest.json'
    previous = json.loads(receipt_path.read_bytes())['outputs'] if receipt_path.exists() else {}
    outputs = {}
    for name in ('DragGuide', 'GuideCameraDragPanel'):
        text = (code / (name + '.cs')).read_text('utf8')
        text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '\n', text)
        text = text.replace('using Framework.DependencyInjection;', '')
        text = text.replace('[UIWindow("Story/GuideCameraDragPanel")]', '')
        text = text.replace('[Inject]', '')
        text = text.replace('GuideDragCameraNode.GuideDragDirection', 'GuideDragDirection')
        text = text.replace('protected IInputOperationModule InputOperationModule', 'public IInputOperationModule InputOperationModule')
        text = text.replace('UIUtils.GetUiCamera()', 'StoryMaskProjection.GetUiCamera(this)')
        text = text.replace('UIUtils.WorldToUIPos(pos, Canvas)', 'WorldToUIPos(pos, Canvas)')
        text = text.replace('Vector2.op_Implicit(', '(Vector2)(')
        text = text.replace('uiCamera, ref val2)', 'uiCamera, out val2)')
        text = text.replace('(Camera)null, ref val2)', '(Camera)null, out val2)')
        text = text.replace('(Camera)null, ref val3)', '(Camera)null, out val3)')
        if name == 'DragGuide':
            marker = '\tprivate Vector3 GetPostion('
            projection = '''\tprivate static Vector3 WorldToUIPos(Vector3 pos, Canvas canvas)
    {
        Rect pixelRect = canvas.pixelRect;
        Vector3 view = Camera.main.WorldToViewportPoint(pos);
        Vector3 local = new Vector3(pixelRect.width / canvas.scaleFactor * (view.x - 0.5f),
            pixelRect.height / canvas.scaleFactor * (view.y - 0.5f), 0f);
        return canvas.transform.TransformPoint(local);
    }

'''
            if text.count(marker) != 1:
                raise ValueError('Review changed original drag guide projection')
            text = text.replace(marker, projection + marker)
        declarations = ('public enum StoryRegisterKeyType { UI, SceneObject }\n' if name == 'DragGuide'
            else 'public enum GuideDragDirection { None, Up, Down, Right, Left }\n')
        text = ('using UIBase = Zjcs.Official.ProfessionUI.UIBase;\n'
            'using IInputOperationModule = Zjcs.Official.HomeCamera.InputOperationModule;\n'
            'using InputOperationLayer = Zjcs.Official.HomeCamera.InputOperationLayer;\n'
            'namespace Zjcs.Official.StoryMasks\n{\n' + text.replace('public class ' + name,
                declarations + 'public class ' + name, 1) + '\n}\n')
        text = '\n'.join(line.rstrip() for line in text.splitlines()) + '\n'
        path = destination / (name + '.cs')
        metadata = Path(str(path) + '.meta')
        if path.exists() and path.read_text('utf8') != text and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve independently changed drag guide: ' + str(path))
        path.write_text(text, 'utf8', newline='\n')
        if not metadata.exists():
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs:story-camera-drag:' + name).encode()).hexdigest()
                + '\nMonoImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata):
            outputs[item.relative_to(ROOT).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    definition = destination / 'Zjcs.Official.StoryMasks.asmdef'
    data = json.loads(definition.read_bytes())
    for name in ('Zjcs.Official.ProfessionUI', 'Zjcs.Official.HomeCameraInput', 'Zjcs.Official.HomeCamera'):
        if name not in data['references']:
            data['references'].append(name)
    definition.write_text(json.dumps(data, indent=2) + '\n', 'utf8', newline='\n')
    outputs[definition.relative_to(ROOT).as_posix()] = hashlib.sha256(definition.read_bytes()).hexdigest()
    for relative in ('unity/Assets/Game/Runtime/Presentation/World/StoryCameraDragSession.cs',
        'unity/Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs',
        'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryCameraDrag.cs'):
        path = ROOT / relative
        metadata = Path(str(path) + '.meta')
        if not metadata.exists():
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs:story-camera-drag:' + relative).encode()).hexdigest()
                + '\nMonoImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata):
            outputs[item.relative_to(ROOT).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    receipt = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        adaptation='Complete original indicator and panel; preserve serialized fields, sixty-frame animation, pause/restart behavior, direction ordering and game-object input block. UI camera comes from the actual canvas; world projection retains UIUtils formula. The scene host binds the input module before Init.')
    receipt_path.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    generate()
