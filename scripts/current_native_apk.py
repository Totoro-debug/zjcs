"""Read the verified current conversion union, including retained latest-APK bundles."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_bundle_directory import cab_names
from official_bundle_reader import verify_payload
from official_manifest import read_manifest


class CurrentNativeApk(Apk):
    def __init__(self, cache, manifest):
        super().__init__(manifest)
        self.native_cache = Path(cache).resolve()
        self.retained_inputs = {}
        try:
            path = self.native_cache / 'source-manifest.json'
            raw = path.read_bytes()
            inputs = json.loads(raw)
            if inputs['manifest'] != self.version or inputs['apk_sha256'] != self.source.apk_sha256:
                raise ValueError('Native input union belongs to a different selected source')
            self.native_union_identity = dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(raw).hexdigest())
            entry = f'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_{self.source.apk_version}.v3.bytes'
            raw_manifest = self.archive.read(entry)
            expected = inputs['catalogs']['DefaultPackage']['apk_manifest_sha256']
            if hashlib.sha256(raw_manifest).hexdigest() != expected:
                raise ValueError('Native input union and latest APK manifest differ')
            original = {row['name']: row for row in read_manifest(raw_manifest)['bundles']}
            self.retained = {}
            for row in inputs['inputs']:
                if row.get('package') != 'DefaultPackage' or row['name'] in self.index:
                    continue
                if row['source_manifest'] != self.source.apk_version or row['source'].get('origin') != 'apk_zip':
                    raise ValueError('Only bundles retained in the selected latest APK may extend the native union')
                record = original[row['name']]
                if any(record[key] != row[key] for key in ('name', 'hash', 'file', 'size')):
                    raise ValueError('Retained bundle differs from its APK manifest')
                self.retained[row['name']] = row
                self.index[row['name']] = row['hash']
                self.bundle_records[row['name']] = dict(record)
                candidate = (self.native_cache / row['output']).resolve()
                if not candidate.is_relative_to(self.native_cache):
                    raise ValueError('Retained input escapes its native conversion cache')
                # Header discovery is only an index; load still checks the APK
                # payload, pinned bundle MD5/size and both native cache hashes.
                with candidate.open('rb') as stream:
                    for cab in cab_names(stream):
                        self.cabs.setdefault(cab.lower(), dict(bundle=row['name'], hash=row['hash']))
        except BaseException:
            self.close()
            raise

    def load(self, name):
        if not name.endswith('.bundle'):
            name = f'defaultpackage_assets_{name}.bundle'
        if name not in self.retained or name in self.loaded:
            return super().load(name)
        row = self.retained[name]
        entry = f'assets/yoo/DefaultPackage/{row["file"]}'
        raw = self.archive.read(entry)
        digest = verify_payload(raw, row, identity=name)
        decoded = self.decode(raw)
        cached = (self.native_cache / row['output']).read_bytes()
        if digest != row['raw_sha256'] or hashlib.sha256(decoded).hexdigest() != row['decoded_sha256'] or cached != decoded:
            raise ValueError('Retained native input differs from the selected APK: ' + name)
        bundle = self.env.load_file(decoded, name=name)
        self.loaded[name] = bundle
        source = dict(origin='apk_zip', apk_entry=entry, manifest=self.source.apk_version,
            source_manifest=self.version, apk_manifest=self.source.apk_version,
            apk_sha256=self.source.apk_sha256, raw_size=len(raw), raw_sha256=digest)
        for file in bundle.files.values():
            if hasattr(file, 'objects'):
                self.cabs[file.name.lower()] = dict(bundle=name, hash=row['hash'], **source)
        self.retained_inputs[name] = dict(input=row['output'], decoded_sha256=row['decoded_sha256'], **source)
        return bundle
