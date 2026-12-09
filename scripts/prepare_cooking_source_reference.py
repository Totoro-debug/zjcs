"""Compile unchanged current cooking source generators for independent comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned cooking source workspace')
    source = OfficialSource(); code = source.prepared_path / 'official-code'; consumed = []
    def read(name):
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file(): path = code / 'common-source' / (name + '.cs')
        consumed.append(path); return path.read_text('utf-8-sig')
    pieces = ['using System; using System.Collections.Generic; using System.Linq; using Newtonsoft.Json.Linq;',
              'namespace CookingSourceOriginal {']
    for name in ('ItemSourceType', 'ItemType', 'EntityExtraDataType'):
        pieces.append(original_method(read(name), 'public enum ' + name))
    for name in ('IItemSourceAgent', 'ItemSourceData', 'ItemSourceQuickBuyAgent', 'ItemSourceConfigAgent',
                 'ItemSourceItemMergeAgent', 'ItemSourceCookingAgent', 'ItemSourceNationShopAgent',
                 'ItemSourceMapResourceAgent', 'ItemSourceTradingPostAgent'):
        text = re.sub(r'(?m)^using [^\n]+\n', '', read(name)).replace('namespace Common;', '')
        pieces.append(text)
    pieces.append('public class CookingInfo { public int Id; public Condition Condition; '
                  + original_method(read('CookingInfo'), 'public bool CanMake()') + ' }')
    merchant = re.sub(r'(?m)^using [^\n]+\n', '', read('NationShopItemSourceData')).replace('namespace Common;', '')
    pieces.append(merchant)
    extensions = read('PlayerShopExt')
    pieces.append('public static class PlayerShopExtensions {\n' + '\n'.join(original_method(extensions, signature) for signature in (
        'public static long GetShopGoodsTotalBuyCount(', 'public static bool IsShopGoodsSoldOut(')) + '\n}')
    pieces.append((ROOT / 'scripts/fixtures/cooking_source_reference_ports.cs').read_text('utf-8-sig'))
    raw = ('\n'.join(pieces) + '\n}\n').encode()
    (work / 'OriginalCookingItemSources.cs').write_bytes(raw)
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT / 'scripts/fixtures/cooking_source_reference_ports.cs', work / 'cooking-source-reference.json'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (work / 'original-source-inputs.json').write_text(json.dumps(dict(inputs=inputs, sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
