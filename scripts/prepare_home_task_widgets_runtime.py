"""Port native task titles/list types and reuse the partner friendship widget."""
import argparse
import hashlib
import json
import re
from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated
from prepare_home_task_panel_runtime import PREFIX, diagnostics
from prepare_home_auto_increase_runtime import method

RECEIPT = ROOT / 'assets/reference/home-task-widgets-runtime-source-manifest.json'
TASK = 'unity/Assets/Game/Runtime/Official/HomeTaskUI/'
PARTNER = 'unity/Assets/Game/Runtime/Official/PartnersUI/Roster/'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        if apk.version != '911_156995':
            raise ValueError('Review native task widgets before changing the selected source')
        code = apk.source.prepared_path / 'official-code'
        names = ('TaskListTitleItem', 'TaskPartialListForUsually', 'NpcFriendshipLevelShowGroup', 'FriendshipShowStyle')
        sources = [code / 'client-source' / (name + '.cs') for name in names]
        sources += [code / 'client-source/UnityEngine.UI/DelegateTaskScrollRect.cs', code / 'common-source/Common/LanguageUtils.cs']
        inputs = apk.source.verify_code_files(sources)
        language = sources[-1].read_text('utf-8-sig')
        enum_key = method(language, 'public static string GetEnumKey(object obj)')
        if 'return $"{obj.GetType().Name}.{obj}";' not in enum_key:
            raise ValueError('Review the original enum language key')
        outputs = {}
        for name in names:
            text = (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig')
            text = re.sub(r'^using (?:Common|Framework.Logging(?:.InterpolatedStringHandler)?);\n', '', text, flags=re.M)
            text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
            text = re.sub(r'\bObject\b', 'UnityEngine.Object', text)
            text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
            if name == 'TaskListTitleItem':
                text = text.replace('LanguageUtils.GetEnumKey(taskType)', '(typeof(TaskType).Name + "." + taskType)')
            if name == 'NpcFriendshipLevelShowGroup':
                text = diagnostics(text)
            if name in ('FriendshipShowStyle', 'NpcFriendshipLevelShowGroup'):
                prefix = ('// Migrated fixed-source task dependency; reuse the existing partner friendship display.\n'
                          'using Zjcs.Official.ProfessionUI;\nusing Zjcs.Official.WorldUI;\n'
                          'namespace Zjcs.Official.PartnersUI\n{\n')
                path = PARTNER + name + '.cs'
            else:
                prefix = PREFIX
                path = TASK + name + '.cs'
            if re.search(r'\b(?:LanguageUtils|GLogger\w*|Log|Parsers|MeManager)\b', text):
                raise ValueError('An original task widget dependency remains unbound: ' + name)
            outputs[path] = (prefix + text + '}\n').encode('utf-8')
        text = (code / 'client-source/UnityEngine.UI/DelegateTaskScrollRect.cs').read_text('utf-8-sig')
        outputs[TASK + 'DelegateTaskScrollRect.cs'] = ('// Original native task scroll subtype.\nusing Zjcs.Official.WorldUI;\n'
            + text.replace('namespace UnityEngine.UI;', 'namespace UnityEngine.UI\n{') + '}\n').encode('utf-8')
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-widgets-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_task_widgets_runtime.py', 'scripts/prepare_home_task_panel_runtime.py',
                     'scripts/prepare_home_auto_increase_runtime.py', 'scripts/official_source.py',
                     PARTNER + 'NpcFriendshipLevelShow.cs', PARTNER + 'PartnerRosterUiServices.cs',
                     TASK + 'TaskPartialList.cs', TASK + 'TaskListLiteItemForUsually.cs'):
            inputs[name] = sha((ROOT / name).read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original task category title colors/language keys, standard list type, delegate scroll subtype and normal/StarGod friendship group using the existing formal partner widget. Native prefab and delegate-specific row remain separate work.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The native task widget differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The task widget provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_WIDGETS_RUNTIME_VERIFIED')
