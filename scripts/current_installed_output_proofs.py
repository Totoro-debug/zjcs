"""Read authenticated complete current installed output records for resource binders."""
import json
from pathlib import Path
import re
import subprocess

from bind_current_existing_font_copies import native_match, pointer as at
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from prepare_current_partner_native import documents


class InstalledOutputs:
    def __init__(self, work, source):
        self.source = source
        self.inputs, self.owners, self.dependencies = {}, {}, {}
        self.dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
        self.selection = json.loads((work / 'resource-source-selection.json').read_bytes())
        assert self.selection['manifest'] == source.version
        self.covered = {r['path']: r['proofs'] for r in self.selection['covered']}
        self.lookup = json.loads((work / 'guid-paths.json').read_bytes())

    def read(self, name):
        assert name not in self.dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in self.inputs or self.inputs[name] == sha(raw), ('Input changed', name)
        self.inputs[name] = sha(raw)
        return raw

    def owner(self, name):
        if name not in self.owners:
            value = json.loads(self.read(name))
            if name in self.selection['receipts']:
                assert self.inputs[name] == self.selection['receipts'][name], ('Changed source receipt', name)
            self.owners[name] = value, set(records(value))
        return self.owners[name]

    def add_receipt(self, name):
        document, rows = self.owner(name)
        assert document['manifest'] == self.source.version
        if 'apk_sha256' in document:
            assert document['apk_sha256'] == self.source.apk_sha256
        else:
            identity = document['native_input_union']['input_manifest']
            assert (ROOT / identity['path']).resolve() == (self.source.prepared_path / 'native-conversion/source-manifest.json').resolve()
            assert sha(self.read(identity['path'])) == identity['sha256']
        for path, digest, version, location, meta in rows:
            if version == self.source.version:
                self.covered.setdefault(path, []).append(dict(receipt=name, pointer=location,
                    manifest=version, sha256=digest, meta_sha256=meta))

    def body(self, name):
        docs = documents(self.read(name).decode('utf-8-sig').replace('\r\n', '\n'))
        assert list(docs) == [11400000], name
        return docs[11400000]['MonoBehaviour']

    def path(self, ref):
        name, = self.lookup[ref['guid']]
        return name

    def reference(self, name, file_id, kind=2):
        self.read(name)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', self.read(name + '.meta'))[1].decode()
        return dict(fileID=file_id, guid=guid, type=kind)

    def historical(self, name, receipt):
        document, rows = self.owner(receipt)
        raw, meta = self.read(name), self.read(name + '.meta')
        assert any(p == name and v == document['manifest'] and h in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            and (not m or m == sha(meta)) for p, h, v, _, m in rows), name
        return dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta), historical_receipt=receipt)

    def matches(self, value, document, native, apk, receipt, path, depth=0):
        assert depth < 8
        current = apk.provenance(native)
        if native_match(value, native, apk):
            return True
        if value.get('source') == current and re.fullmatch('[a-f0-9]{64}', current.get('bundle_sha256', current.get('raw_sha256', ''))):
            return True  # Exact PathID within the authenticated whole source bundle.
        identity = value.get('native', {}).get('identity')
        if identity and identity in document.get('native_objects', {}):
            return native_match(document['native_objects'][identity], native, apk)
        if receipt == 'assets/reference/current-existing-appearance-config-source-manifest.json':
            assert value['path'] == path
            return native_match(document['native'], native, apk)
        if receipt == 'assets/reference/current-identical-native-assets-source-manifest.json':
            if value.get('bundle') == current['bundle'] and str(value.get('original_path_id')) == str(native.path_id):
                bundle = document['bundles'][current['bundle']]
                return bundle['bundle_hash'] == current['bundle_hash'] and bundle['sha256'] == current.get('raw_sha256', current.get('bundle_sha256'))
        if receipt == 'assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json':
            prefix = 'unity/Assets/Official/Combat/SkillGraphRuntime/Resources/Combat/SkillGraphs/'
            for original in document['originals']:
                metadata_path = original.get('native_export_meta', {}).get('path', '')
                if '/ExportedProject/Assets/' not in metadata_path:
                    continue
                exported_path = metadata_path.split('/ExportedProject/Assets/', 1)[1].removesuffix('.meta')
                if path == prefix + exported_path and original.get('source') == current:
                    return original['original_game_object_sha256'] == sha(native.get_raw_data())
            for candidate in document.get('textures', []) + document.get('shaders', []):
                if not native_match(candidate, native, apk):
                    continue
                converted = candidate['converted']
                cached = self.read(converted['path'])
                assert sha(cached) == converted['sha256']
                raw = self.read(path)
                if sha(raw) == sha(cached):
                    return True
                if path.endswith('.shader') and native.type.name == 'Shader':
                    # The graph importer only gives this shared program its own
                    # ShaderLab name. Keep every program/property/pass byte.
                    normalize = lambda data: re.sub(rb'(?m)^Shader\s+"[^"]+"', b'Shader "SOURCE"',
                        data.replace(b'\r\n', b'\n'), count=1).strip()
                    if re.search(rb'(?m)^Shader "Zjcs/Official/Combat/SkillGraphs/', raw) and normalize(raw) == normalize(cached):
                        return True
        parent = value.get('proof')
        if isinstance(parent, dict) and {'path', 'pointer', 'sha256'} <= parent.keys():
            parent_doc, rows = self.owner(parent['path'])
            assert self.inputs[parent['path']] == parent['sha256']
            parent_value = at(parent_doc, parent['pointer'])
            assert parent_value['path'] == path and parent_value['sha256'] == value['sha256']
            assert parent_doc['manifest'] == self.source.version
            assert (path, parent_value['sha256'], self.source.version, parent['pointer'], parent_value.get('meta_sha256')) in rows
            return self.matches(parent_value, parent_doc, native, apk, parent['path'], path, depth + 1)
        return False

    def dependency(self, ref, *, native=None, apk=None):
        name = self.path(ref)
        raw, meta = self.read(name), self.read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw), name
        elif name.endswith('.png'):
            assert ref['fileID'] in (21300000, 2800000), name
            assert b'TextureImporter:' in meta, name
            if ref['fileID'] == 21300000:
                assert re.search(rb'(?m)^  spriteMode: 1\r?$', meta), name
        elif name.endswith('.wav'):
            assert ref['fileID'] == 8300000 and b'AudioImporter:' in meta, name
            assert raw[:4] == b'RIFF' and raw[8:12] == b'WAVE', name
        else:
            expected = 4800000 if name.endswith('.shader') else 4900000 if name.endswith(('.txt', '.bytes', '.json', '.xml')) else None
            assert ref['fileID'] == expected, name
        selected = None
        for proof in self.covered.get(name, []):
            if proof['manifest'] != self.source.version or proof['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            document, rows = self.owner(proof['receipt'])
            assert (name, proof['sha256'], self.source.version, proof['pointer'], proof.get('meta_sha256')) in rows
            if proof.get('meta_sha256'):
                assert sha(meta) == proof['meta_sha256']
            values = [at(document, proof['pointer'])]
            values.extend(r for r in document.get('sources', []) if isinstance(r, dict) and r.get('path') == name)
            if native is None or any(self.matches(v, document, native, apk, proof['receipt'], name) for v in values):
                selected = proof
                break
        assert selected, ('No complete current installed output', name)
        row = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected)
        if native is not None:
            row.update(source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
        self.dependencies[name] = row
        return name

    def verify(self):
        for name, digest in self.inputs.items():
            assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
