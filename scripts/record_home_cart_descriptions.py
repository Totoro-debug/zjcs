"""Record selected original Cart item and native rule-window descriptions."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_home_mainline_task_data import read_texts


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    rules = {"rule_tip_CartRule_" + str(index) for index in range(6)}
    required = rules | {"item_unrepair_desc_Cart"}
    keys = required | {"item_4011_desc"}
    texts, language = {}, {}
    with Apk.current() as apk:
        if apk.version != source.version:
            raise ValueError("Cart descriptions differ from the selected source")
        for name in ("wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile",
                     "wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile"):
            verified = apk.reader.read("WwiseBnk", name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance), payload_sha256=sha_bytes(verified.data))
    if not required.issubset(texts) or not all(texts[key] for key in required):
        raise ValueError("Selected original Cart rules are incomplete")
    inputs = (Path(__file__), ROOT / "official-source.json", ROOT / "scripts/official_apk.py",
              ROOT / "scripts/official_bundle_reader.py", ROOT / "scripts/official_source.py",
              ROOT / "scripts/prepare_home_mainline_task_data.py")
    target = ROOT / "assets/reference/home-cart-descriptions-source-manifest.json"
    target.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        language=language, inputs={path.relative_to(ROOT).as_posix(): sha(path) for path in inputs},
        texts=texts, absent_keys=sorted(keys - texts.keys())), ensure_ascii=False, indent=2) + "\n",
        encoding="utf8", newline="\n")
    print("HOME_CART_DESCRIPTIONS_VERIFIED", flush=True)


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


if __name__ == "__main__":
    build()
