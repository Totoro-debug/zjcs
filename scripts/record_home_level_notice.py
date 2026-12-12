"""Verify selected official level-notice code and Chinese language keys."""
from official_source import current_version
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_home_mainline_task_data import read_texts


def build():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected furniture notice source')
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in (
        'ConditionNotice', 'ConditionNoticeFactory', 'HomeNotice')])
    keys = {'home_notice_Level_ui', 'home_notice_Level_tip'}
    texts, language = {}, {}
    with Apk.current() as apk:
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
                     'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance),
                payload_sha256=hashlib.sha256(verified.data).hexdigest())
    if texts.keys() != keys or not all(texts.values()):
        raise ValueError('Selected level notice text is incomplete')
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    target = ROOT / 'assets/reference/home-level-notice-source-manifest.json'
    target.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, language=language, texts=texts,
        scope='Shared level notice keys and target formatting only; composite notice selection remains separate.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_LEVEL_NOTICE_SOURCE_VERIFIED', flush=True)


if __name__ == '__main__':
    build()
