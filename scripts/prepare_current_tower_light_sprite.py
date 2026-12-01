"""Update the existing tower light PNG and its official sprite metadata together."""
import hashlib
import io
import json
from pathlib import Path

from official_apk import Apk, ROOT
from refresh_current_sprite_payloads import metadata


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    receipt = ROOT / 'assets/reference/tower-push/ui-source-manifest.json'
    destination = ROOT / 'assets/reference/tower-push/current-light-sprite-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    proof_raw = receipt.read_bytes()
    previous = json.loads(proof_raw)
    filename = 'ImgLight-465810ae5e.png'
    png = ROOT / 'unity/Assets/StreamingAssets/TowerPush/sprites' / filename
    config = ROOT / 'unity/Assets/StreamingAssets/TowerPush/ui.json'
    old_png, old_config = png.read_bytes(), config.read_bytes()
    if (sha(old_png) != previous['sprites'][filename]['output_sha256']
            or sha(old_config) != previous['outputs'][config.relative_to(ROOT).as_posix()]):
        raise ValueError('Tower sprite or configuration differs from its recorded source')
    with Apk.current() as apk:
        original = previous['sprites'][filename]['source']
        obj, = [obj for obj in apk.objects(original['bundle'])
                if str(obj.path_id) == str(original['path_id']) and obj.type.name == 'Sprite']
        value = obj.read()
        if value.m_Name != 'ImgLight':
            raise ValueError('Current original light Sprite identity differs')
        fields, image = metadata(obj)
        with Image.open(io.BytesIO(old_png)) as old_image:
            if old_image.mode != image.mode:
                raise ValueError('PNG channel format changed; validate the module before replacement')
            previous_size = list(old_image.size)
        # This legacy tower table stores normalized pivots; the cropped mesh
        # helper's pixel pivot belongs to a different existing table convention.
        fields['pivot'] = [value.m_Pivot.x, value.m_Pivot.y]
        document = json.loads(old_config)
        changed = []
        def visit(node, location=''):
            if isinstance(node, list):
                for i, child in enumerate(node):
                    visit(child, location + '/' + str(i))
            elif isinstance(node, dict):
                if isinstance(node.get('file'), str) and node['file'].endswith('/' + filename):
                    if node.get('name') != value.m_Name:
                        raise ValueError('Tower Sprite reference name differs')
                    for key in ('width', 'height', 'border', 'ppu', 'pivot', 'rect_size', 'trim_offset', 'trim_size'):
                        if key in node:
                            node[key] = fields[key]
                    changed.append(location)
                for key, child in node.items():
                    if isinstance(child, (list, dict)):
                        visit(child, location + '/' + key)
        visit(document)
        if len(changed) != 3:
            raise ValueError('Recover all existing tower light references before replacement')
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        payloads = {png: stream.getvalue(), config: json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode('utf8')}
        if receipt.read_bytes() != proof_raw or png.read_bytes() != old_png or config.read_bytes() != old_config:
            raise ValueError('Tower source changed during preparation')
        outputs = []
        for path, raw in payloads.items():
            before = old_png if path == png else old_config
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(), previous_sha256=sha(before), sha256=sha(raw),
                                meta_sha256=sha(Path(str(path) + '.meta').read_bytes())))
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes(raw)
            temporary.replace(path)
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            generator_sha256=sha(Path(__file__).read_bytes()),
            historical_receipt=dict(path=receipt.relative_to(ROOT).as_posix(), sha256=sha(proof_raw)),
            source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
            previous_dimensions=previous_size, metadata=fields, normalized_pivot=True,
            references=changed, outputs=outputs,
            replacement_policy='Same PNG channel format and existing JSON field layout. Dimensions, mesh trim and sprite metadata are current official values; preserve existing URI, GUIDs and importer settings. Direct replacement without runtime validation.')
        destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Updated current tower light PNG and', len(changed), 'existing metadata references')


if __name__ == '__main__':
    from PIL import Image
    prepare()
