"""Stage only changed-format entity textures in an owned Unity validation project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT


def prepare(work, project):
    work, project = work.resolve(), project.resolve()
    assert work.parent == ROOT / 'output/validation' and project.parent.parent == ROOT / 'output/validation'
    for folder in (work, project.parent):
        marker = json.loads((folder / '.zjcs-validation.json').read_bytes())
        assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    plan = json.loads((work / 'current-entity-textures-staged.json').read_bytes())
    assert len(plan['changed_formats']) == 1
    relative = plan['changed_formats'][0]['path']
    entry = plan['outputs'][relative]
    for name in (relative, relative + '.meta'):
        source = ROOT / name
        expected = entry['meta_sha256'] if name.endswith('.meta') else entry['current_sha256']
        assert hashlib.sha256(source.read_bytes()).hexdigest() == expected
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    fields = entry['original_fields']
    sampler = fields['m_TextureSettings']
    expected = dict(path=relative.removeprefix('unity/'), pixelsSha256=entry['mips'][0]['rgba_sha256'],
        width=fields['m_Width'], height=fields['m_Height'], format=entry['imported_topology']['m_TextureFormat'],
        mips=fields['m_MipCount'], filter=sampler['m_FilterMode'], wrapU=sampler['m_WrapU'],
        wrapV=sampler['m_WrapV'], wrapW=sampler['m_WrapW'], aniso=sampler['m_Aniso'],
        mipBias=sampler['m_MipBias'], readable=fields['m_IsReadable'])
    (work / 'changed-texture-expected.json').write_bytes((json.dumps(expected, indent=2) + '\n').encode())
    shutil.copy2(ROOT / 'scripts/fixtures/current_entity_texture_mip_validation.cs',
                 project / 'Assets/Editor/CurrentEntityTextureMipValidation.cs')
    print('Staged installed changed-mip texture for Unity verification', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work, args.project)
