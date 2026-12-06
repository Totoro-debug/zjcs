"""Stage a selected official building without modifying installed runtime assets."""
import hashlib
import json
from pathlib import Path

from home_native_furniture_builder import HomeNativeFurnitureBinding, PartnerNativeRecovery
from official_apk import ROOT
from official_source import OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage_furniture(work, *, cache_name, bundle, prefabs, destination, previous_receipt,
                    guid_prefix, receipt_name, generator, binding_factory=HomeNativeFurnitureBinding,
                    binding_inputs=(), prepare_cache=False):
    work = work.absolute()
    root = (ROOT / 'output/validation').resolve()
    if work.parent != root or work.is_symlink() or work.is_junction():
        raise ValueError('Use an owned repository validation workspace')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if marker.get('format') != 1 or Path(marker.get('repository', '')).resolve() != ROOT:
        raise ValueError('Validation workspace belongs to another repository')
    if Path(receipt_name).name != receipt_name:
        raise ValueError('Staged receipt must stay in the validation workspace')
    source = OfficialSource()
    cache = source.prepared_path / cache_name
    if prepare_cache and not (cache / 'native-export-source-manifest.json').exists():
        from home_native_furniture_builder import prepare_native_cache
        prepare_native_cache(cache, [bundle])
    exported = json.loads((cache / 'native-export-source-manifest.json').read_bytes())
    if exported['manifest'] != source.version or not exported['completed']:
        raise ValueError('Complete the selected building native conversion first')
    previous_raw = previous_receipt.read_bytes() if previous_receipt is not None else None
    previous = json.loads(previous_raw) if previous_raw is not None else None
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=bundle)
    try:
        binding = binding_factory(work, recovery=recovery, guid_prefix=guid_prefix)
        outputs, folder, rows, selections = binding.build_furniture_prefabs(bundle, prefabs, destination)
        for relative, expected in outputs.items():
            if sha((folder / relative).read_bytes()) != expected:
                raise ValueError('A staged native building output changed: ' + relative)
        for path in (Path(__file__), generator, *binding_inputs):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
            generator_sha256=sha(generator.read_bytes()),
            previous_receipt=(dict(path=previous_receipt.relative_to(ROOT).as_posix(),
                sha256=sha(previous_raw), manifest=previous['manifest']) if previous is not None else None),
            inputs=binding.inputs, recovery=recovery.proof, native_scripts=binding.script_sources,
            resources=binding.proof, audio=getattr(binding, 'audio_proof', {}),
            staged_folder=folder.relative_to(ROOT).as_posix(), outputs=outputs,
            prefabs=rows, selections=selections)
        (work / receipt_name).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
            'utf8', newline='\n')
        print('Staged selected native building:', len(rows), 'complete skins;', len(outputs),
            'resource files;', len(binding.proof), 'original objects', flush=True)
        return result
    finally:
        recovery.apk.close()
