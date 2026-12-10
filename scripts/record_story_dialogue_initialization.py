"""Record the original dialog-open/reset and live option-reset boundaries."""
import hashlib
import json
from pathlib import Path
from official_source import OfficialSource, ROOT


def main():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in
        ('DialogNode', 'OptionDialogNode', 'OptionTalkDialogPanel', 'OptionSlot')])
    for name in ('DialogNode', 'OptionDialogNode'):
        text = (code / (name + '.cs')).read_text('utf-8-sig')
        if '.MaskManager.Reset();' not in text or '.mDialogProxy.OpenDialog(' not in text:
            raise ValueError('Review changed original dialog initialization: ' + name)
    if 'OptionSlot.Reset();' not in (code / 'OptionTalkDialogPanel.cs').read_text('utf-8-sig'):
        raise ValueError('Review changed original option initialization')
    path = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Dialogue.cs'
    text = (ROOT / path).read_text('utf8')
    begin, end = '        private bool graphDialogueMaskResetPending;', '\n        private void RequestDialogueAdvance()'
    fragment = text[text.index(begin):text.index(end)]
    receipt = dict(manifest=source.version, verified_code=inputs,
        tools={Path(__file__).relative_to(ROOT).as_posix(): hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        adapter_fragments=[dict(path=path, begin=begin, end=end, normalized_sha256=hashlib.sha256(fragment.encode()).hexdigest())],
        operation='DialogNode and OptionDialogNode reset the story mask after the real dialog opens and before awaiting dialogue input. '
            'Each live OptionTalkDialog instance clears all authored option items before its choice phase, including after destruction/recreation.')
    (ROOT / 'assets/reference/official-map/story-dialogue-initialization-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    main()
