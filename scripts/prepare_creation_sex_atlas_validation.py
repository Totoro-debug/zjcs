"""Stage the real creation mesh renderer with a shader-only catalog boundary."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from validation_workspace import validation_root


ROOT = Path(__file__).resolve().parents[1]


def prepare(workspace):
    workspace = workspace.resolve()
    if workspace.parent != validation_root() or not (workspace / '.zjcs-validation.json').is_file():
        raise ValueError('Use a session created by New-ZjcsValidationWorkspace')
    package = ROOT / 'unity/Assets/StreamingAssets/CharacterCreation/creation-meshes.zip'
    receipt = json.loads((ROOT / 'assets/reference/character-creation/sex-atlases-source-manifest.json').read_bytes())
    if hashlib.sha256(package.read_bytes()).hexdigest() != receipt['output']['sha256']:
        raise ValueError('Character creation package differs from its source receipt')
    project = workspace / 'mesh-unity'
    if project.exists():
        raise FileExistsError(project)
    for folder in ('Assets/Editor', 'Assets/Runtime', 'Assets/StreamingAssets/CharacterCreation', 'ProjectSettings', 'Packages'):
        (project / folder).mkdir(parents=True, exist_ok=True)
    (project / 'ProjectSettings/ProjectVersion.txt').write_bytes((ROOT / 'unity/ProjectSettings/ProjectVersion.txt').read_bytes())
    (project / 'Packages/manifest.json').write_text(json.dumps(dict(dependencies={
        'com.unity.modules.jsonserialize': '1.0.0', 'com.unity.modules.imageconversion': '1.0.0'})))
    for name in ('CharacterCreationMeshFramePlayer.cs', 'CharacterCreationDyeMapBinding.cs'):
        shutil.copyfile(ROOT / 'unity/Assets/Game/Runtime/Presentation/Character' / name, project / 'Assets/Runtime' / name)
    shutil.copyfile(ROOT / 'unity/Assets/Game/Runtime/Presentation/CharacterCreation/CharacterCreationMeshFrameDye.shader',
                    project / 'Assets/Runtime/CharacterCreationMeshFrameDye.shader')
    shutil.copyfile(ROOT / 'scripts/fixtures/creation_sex_atlas_validation.cs', project / 'Assets/Editor/CreationSexAtlasValidation.cs')
    # The only application boundary is the unrelated UI/prefab catalog. Texture
    # selection and rendering use the unmodified production code and archive.
    (project / 'Assets/Runtime/ShaderBinding.cs').write_text('''namespace Zjcs.Offline.CharacterCreation {
public sealed class CharacterCreationAssetCatalog {
public UnityEngine.Shader NativeCreationShader => UnityEngine.Shader.Find("Zjcs/CharacterCreation/OfficialMeshFrameDye");
public static CharacterCreationAssetCatalog LoadDefault() => new CharacterCreationAssetCatalog();
} }''')
    shutil.copyfile(package, project / 'Assets/StreamingAssets/CharacterCreation/creation-meshes.zip')
    print(project)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
