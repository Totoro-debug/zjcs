"""Install the isolated, process-local initial Home play validation fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from prepare_current_battle_hud import work_directory


def prepare(work):
    work = work_directory(work)
    source = ROOT / 'scripts/fixtures/initial_home'
    target = ROOT / 'unity/Assets/Game/Validation/InitialMainline'
    receipt = work / 'initial-home-fixture.json'
    prior = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    files = list(source.glob('*.cs')) + list(source.glob('*.asmdef'))
    plan = []
    for path in files:
        output = target / path.name
        payload = path.read_bytes()
        if output.is_file() and output.read_bytes() != payload:
            # The first adoption is allowed only for the same fixture owner;
            # later changes to generated sources must not clobber another run.
            current = hashlib.sha256(output.read_bytes()).hexdigest()
            if prior.get(output.name) != current:
                raise ValueError('Preserve changed initial Home fixture: ' + str(output))
        plan.append((output, payload))
    target.mkdir(parents=True, exist_ok=True)
    for output, payload in plan:
        if not output.is_file() or output.read_bytes() != payload:
            output.write_bytes(payload)
        meta = Path(str(output) + '.meta')
        if not meta.is_file():
            guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:initial-home-validation:' + output.name).hex
            importer = 'AssemblyDefinitionImporter' if output.suffix == '.asmdef' else 'MonoImporter'
            meta.write_text('fileFormatVersion: 2\nguid: ' + guid + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8')
    receipt.write_text(json.dumps({path.name: hashlib.sha256(raw).hexdigest() for path, raw in plan}, indent=2) + '\n', 'utf8')
    print('Prepared isolated initial Home play validation fixture.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
