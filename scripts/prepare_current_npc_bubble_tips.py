"""Port the current native NPC bubble controller without changing its timing."""
import hashlib
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_story_playable_runtime import logging_adapter
from prepare_mainline_shared_world_data import meta

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/EntityBubbleTips'
RECEIPT = ROOT / 'assets/reference/official-map/current-npc-bubble-tips-source-manifest.json'


def build():
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    original = code / 'client-source/BubbleTipUI.cs'
    inputs = source.verify_code_files([original, code / 'common-source/Common/LanguageUtils.cs'])
    body, _ = logging_adapter(original.read_text('utf-8-sig'))
    body = re.sub(r'(?m)^using (?:Common|Framework(?:\.[\w.]+)?);\n', '', body)
    body = body.replace('Parsers.Instance.BubbleDialogInfoParser.GetDialogInfosById', 'Services.GetDialogInfosById')
    body = body.replace('LanguageManager.Instance.GetText(LanguageUtils.GetBubbleDialogTextKey(info.Id, info.Order))',
        'Services.GetText($"bubble_dialog_{info.Id}_{info.Order}")')
    body = body.replace('private MultiLanguageText ', 'private WorldMultiLanguageText ')
    body = body.replace('public class BubbleTipUI : MonoBehaviour\n{',
        'public class BubbleTipUI : MonoBehaviour\n{\n\tpublic IBubbleTipUIService Services { get; set; }')
    first = body.index('public class BubbleTipUI')
    body = ('// Current original controller; see current-npc-bubble-tips source receipt.\n'
        'using Object = UnityEngine.Object;\nusing Zjcs.Official.StoryBubbles;\nusing Zjcs.Official.WorldUI;\n'
        + body[:first] + '\nnamespace Zjcs.Official.EntityBubbleTips\n{\n' + body[first:] + '\n}\n')
    contracts = '''using System.Collections.Generic;
namespace Zjcs.Official.EntityBubbleTips
{
    public sealed class BubbleDialogInfo { public int Id, Order; }
    public interface IBubbleTipUIService
    {
        List<BubbleDialogInfo> GetDialogInfosById(int id);
        string GetText(string key);
    }
}
'''
    definition = dict(name='Zjcs.Official.EntityBubbleTips', autoReferenced=False,
        references=['Zjcs.Official.StoryBubbles', 'Zjcs.Official.WorldUI'])
    files = {'BubbleTipUI.cs': body.encode(), 'BubbleTipUIBindings.cs': contracts.encode(),
        'Zjcs.Official.EntityBubbleTips.asmdef': (json.dumps(definition, indent=2) + '\n').encode()}
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    DEST.mkdir(exist_ok=True)
    for name, raw in files.items():
        path = DEST / name
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve modified bubble controller: ' + str(path))
        path.write_bytes(raw); meta(path)
    meta(DEST)
    outputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
        for path in [Path(str(DEST) + '.meta'), *sorted(DEST.iterdir())] if path.is_file()}
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, outputs=outputs,
        adaptations=['Explicit original dialogue-table and language service; typed Id/Order projection',
            'Existing shared original typewriter and language-text bindings; logger and namespace adaptation'],
        scope='Original bubble timing, authored replay-count branches, cancellation and enable lifecycle. '
            'Owning native NPC loader must inject the actual dialogue/language service before initialization.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Ported current original NPC bubble controller', flush=True)


if __name__ == '__main__': build()
