"""Record the selected official bed item and native repair-window descriptions."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import sha
from prepare_home_mainline_task_data import read_texts


def build():
    source = OfficialSource()
    keys = {'item_4000_desc', 'item_unrepair_desc_Bed'}
    texts, language = {}, {}
    with Apk.current() as apk:
        if apk.version != source.version:
            raise ValueError('Bed description source differs from the selected official source')
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
                     'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance), payload_sha256=hashlib.sha256(verified.data).hexdigest())
    if texts.keys() != keys or not all(texts.values()):
        raise ValueError('The selected official bed descriptions are incomplete')
    paths = (Path(__file__), ROOT / 'official-source.json', ROOT / 'scripts/official_apk.py',
             ROOT / 'scripts/official_bundle_reader.py', ROOT / 'scripts/official_source.py',
             ROOT / 'scripts/prepare_home_mainline_task_data.py', ROOT / 'scripts/prepare_home_auto_increase_runtime.py')
    target = ROOT / 'assets/reference/home-bed-descriptions-source-manifest.json'
    target.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        language=language, inputs={path.relative_to(ROOT).as_posix(): sha(path) for path in paths},
        texts=texts), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_BED_DESCRIPTIONS_VERIFIED: item and native repair-window originals', flush=True)


if __name__ == '__main__':
    build()
