"""Bind verified original TMP gradient presets to the native Resources lookup."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import uuid
from pathlib import Path
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from current_component_schemas import CurrentSchemas
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/current-text-gradients-source-manifest.json'
FOLDER = 'unity/Assets/Game/Resources/Color Gradient Presets'
SDK = 'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TMP_ColorGradient.cs'
SETTINGS = 'unity/Assets/TextMesh Pro/Resources/TMP Settings.asset'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(names):
    package = json.loads((ROOT/'unity/Packages/manifest.json').read_bytes())
    if package['dependencies']['com.unity.textmeshpro'] != '3.0.6':
        raise ValueError('Review the current native TMP dependency')
    sdk = ROOT / SDK
    script_meta = Path(str(sdk) + '.meta').read_bytes()
    script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode()
    settings = (ROOT / SETTINGS).read_bytes()
    if b'm_defaultColorGradientPresetsPath: Color Gradient Presets/' not in settings:
        raise ValueError('Review the actual native gradient resource path')
    inputs = {name:sha((ROOT/name).read_bytes()) for name in (SDK, SDK+'.meta', SETTINGS, 'unity/Packages/manifest.json')}
    outputs, records = {}, []
    with Apk.current() as apk:
        schemas = CurrentSchemas()
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        for name in sorted(names):
            if re.fullmatch(r'[A-Za-z0-9_-]+', name) is None:
                raise ValueError('Use an exact native gradient preset name')
            address = 'Assets/TextMesh Pro/Assets/Color Gradient Presets/' + name + '.asset'
            row, = [row for row in manifest if row['path'] == address]
            obj = apk.asset(row['bundle'], row['path'])
            script = obj.read(check_read=False).m_Script.read()
            if script.m_ClassName != 'TMP_ColorGradient' or script.m_Namespace != 'TMPro':
                raise ValueError('Resolve the actual original TMP gradient object')
            native = apk.source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets' / address.removeprefix('Assets/')
            raw = native.read_bytes()
            data = next(iter(documents(raw.decode('utf8')).values()))['MonoBehaviour']
            fields = schemas.read(obj)
            if data['m_Name'] != fields['m_Name'] or data['m_Name'] != name or int(data['colorMode']) != fields['colorMode']:
                raise ValueError('Original native gradient identity differs')
            for color in ('topLeft','topRight','bottomLeft','bottomRight'):
                for channel in 'rgba':
                    if struct.pack('<f',float(data[color][channel])) != struct.pack('<f',float(fields[color][channel])):
                        raise ValueError('Original native gradient color differs: ' + name)
            output, count = re.subn(rb'(?m)^  m_Script: \{[^\r\n]+\}',
                ('  m_Script: {fileID: 11500000, guid: '+script_guid+', type: 3}').encode(), raw)
            if count != 1:
                raise ValueError('Resolve the original gradient script binding')
            path = FOLDER + '/' + name + '.asset'
            search = subprocess.run(['rg','--files','unity/Assets','-g',name+'.asset'],cwd=ROOT,text=True,capture_output=True)
            if search.returncode not in (0,1):
                raise ValueError('Gradient resource collision search failed: '+search.stderr)
            collisions = search.stdout.splitlines()
            if any(candidate.replace('\\','/').endswith('/Resources/Color Gradient Presets/'+name+'.asset') and candidate.replace('\\','/')!=path for candidate in collisions):
                raise ValueError('Preserve the existing gradient resource binding')
            outputs[path] = output
            outputs[path+'.meta'] = ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-text-gradient:'+name).hex+
                '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
            inputs[native.relative_to(ROOT).as_posix()] = sha(raw)
            records.append(dict(name=name, address=row['address'], path=row['path'], source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), native_source=native.relative_to(ROOT).as_posix(),
                output=path, output_sha256=sha(output), script_binding=dict(fileID=11500000,guid=script_guid,type=3)))
        outputs[FOLDER+'.meta'] = ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-text-gradient:folder').hex+
            '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, names=sorted(names), inputs=inputs,
            generator_sha256=sha(Path(__file__).read_bytes()), schemas=schemas.records, gradients=records,
            outputs={path:sha(raw) for path,raw in outputs.items()},
            operation='Preserve the verified complete original native gradient asset and bind only its SDK script pointer; the existing native TMP Resources lookup handles gradient tags unchanged.')
    return outputs, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--names', nargs='+', default=[])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    receipt_path = ROOT / RECEIPT
    previous = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else None
    names = set(args.names) | set(previous['names'] if previous else [])
    if not names:
        parser.error('Select at least one original gradient preset')
    outputs, receipt = build(names)
    for name, raw in outputs.items():
        path = ROOT / name
        if args.verify:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('The native gradient binding differs: ' + name)
        else:
            if path.exists() and (previous is None or sha(path.read_bytes()) != previous['outputs'].get(name)):
                raise ValueError('Preserve the existing native gradient resource: ' + name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    if args.verify:
        if previous != receipt:
            raise ValueError('The native gradient receipt differs')
    else:
        receipt_path.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
    print('Verified current original native text gradients:', ', '.join(sorted(names)))


if __name__ == '__main__':
    main()
