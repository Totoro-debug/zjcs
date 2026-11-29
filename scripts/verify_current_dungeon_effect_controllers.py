"""Verify current effect controller bodies against the shared local runtime."""
from pathlib import Path
import re
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_unity_story_playable_runtime import logging_adapter


def normalized(text):
    text=re.sub(r'^\s*//IL_[^\n]*\n','\n',text,flags=re.M)
    return '\n'.join(line.strip()for line in text.strip().splitlines()if line.strip())


def verify():
    config=OfficialSource();base=config.prepared_path/'official-code';rows=[]
    for name,source,folder in (
        ('MyPlayableSound','client-source/MyPlayableSound.cs','StorySounds'),
        ('MyPlayableAttachToBone','client-source/MyPlayableAttachToBone.cs','StoryAttachment'),
        ('MyPlayableSequence','game-framework-source/GameFramework/MyPlayableSequence.cs','StoryPlayables'),
        ('ApplyEnableOnPlay','game-framework-source/GameFramework/ApplyEnableOnPlay.cs','StoryPlayables'),
        ('ApplyOnStopFadeOut','client-source/ApplyOnStopFadeOut.cs','StoryFollowBone'),
        ('SortingOrderSetter','client-source/SortingOrderSetter.cs','TeamUI'),
        ('MyPlayableApplyObj','game-framework-source/GameFramework/MyPlayableApplyObj.cs','StoryPlayables'),
    ):
        original=base/source;config.verify_code_files([original]);port=ROOT/'unity/Assets/Game/Runtime/Official'/folder/(name+'.cs')
        text=original.read_text('utf-8-sig');body=port.read_text('utf-8-sig');pattern=r'public\s+(?:(?:abstract|sealed)\s+)?class '+name
        text=text[re.search(pattern,text).start():].strip();body=body[re.search(pattern,body).start():].strip()
        if not body.endswith('}'):raise ValueError('Review shared effect namespace wrapper')
        body=body[:-1].strip()
        if name in ('MyPlayableSequence','ApplyEnableOnPlay','MyPlayableApplyObj'):text,_=logging_adapter(text)
        if name=='SortingOrderSetter':text=text.replace('PopupWindow','WorldPopupWindow')
        if name=='MyPlayableApplyObj':
            text=re.sub(r'^\s*\[Rename\([^\n]+\n','',text,flags=re.M)
            for kind in ('MainModule','EmissionModule','SubEmittersModule'):text=text.replace('ParticleSystem.'+kind,kind)
        if normalized(text)!=normalized(body):raise ValueError('Review changed current effect controller: '+name)
        rows.append(dict(original=identity(original),port=identity(port),operation='Complete current original class body matches the existing shared port after explicit type/namespace aliases, compiler metadata and diagnostic adapters. String literals are retained.'))
    return dict(generator=identity(Path(__file__).resolve()),diagnostics=identity(ROOT/'scripts/prepare_unity_story_playable_runtime.py'),controllers=rows)


if __name__=='__main__':
    print('Verified current effect controller bodies:',len(verify()['controllers']))
