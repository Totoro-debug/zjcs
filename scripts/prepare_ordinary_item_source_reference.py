"""Compile unchanged original ordinary-source methods against storage/query-only test boundaries."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_ordinary_item_source_rules import KINDS
from prepare_treasure_properties import logs


def prepare(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation directory')
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source/Common'
    consumed = []
    parts = ['using System; using System.Collections.Generic; using System.Linq;',
             'using Backend=Zjcs.Validation.OrdinarySources.Backend;', 'namespace OrdinarySourceRuleOriginal {']
    for name in ('ItemSourceType', 'ItemSourceLimitCode', 'FunctionType', 'MaterialDungeonType', 'MapRegionStatus',
                 'ConditionDataType', 'ItemSourceData', 'ItemSourceHandler') + tuple('ItemSource' + kind + 'Handler' for kind in KINDS):
        path = code / (name + '.cs')
        consumed.append(path)
        text = re.sub(r'(?m)^using [^\n]+\n', '', path.read_text('utf-8-sig')).replace('namespace Common;', '')
        temporary = bool(re.search(r'\benabled\s*=|return enabled;', text))
        if temporary:
            text = text.replace('bool enabled;', 'bool sourceResult;')
        text = logs(text, 'Diagnostics')
        if temporary:
            text = re.sub(r'\benabled\b', 'sourceResult', text)
        parts.append(text)
    ports = ROOT / 'scripts/fixtures/ordinary_item_source_reference_ports.cs'
    parts.extend((ports.read_text('utf-8-sig'), '}'))
    raw = ('\n'.join(parts) + '\n').encode()
    (work / 'OriginalOrdinaryItemSourceRules.cs').write_bytes(raw)
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ports, ROOT / 'scripts/prepare_treasure_properties.py'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work / 'ordinary-source-reference.json').write_text(json.dumps(dict(inputs=inputs,
        output_sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
