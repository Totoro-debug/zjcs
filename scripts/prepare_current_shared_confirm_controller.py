"""Generate/verify the full current ConfirmDialog with its existing local APIs."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity

PORT=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldConfirmDialog.cs'


def expected():
    config=OfficialSource();original=config.prepared_path/'official-code/client-source/ConfirmDialog.cs'
    config.verify_code_files([original]);text=original.read_text('utf-8-sig')
    text=text.replace('using Common;','using Object = UnityEngine.Object;\nusing MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;\nusing AutoAlignForSingleMultiLineText = Zjcs.Official.WorldUI.WorldAutoAlignForSingleMultiLineText;\nusing PopupWindow = Zjcs.Official.WorldUI.WorldPopupWindow;\nusing LockMaskWithTime = Zjcs.Official.WorldUI.WorldLockMaskWithTime;')
    text=text.replace('[UIWindow("ConfirmDialog/ConfirmDialog")]\n','').replace('public class ConfirmDialog :','public class WorldConfirmDialog :')
    text=text.replace('LanguageUtils.TextKeyArgWrap','WorldConfirmTextArgs')
    text=text.replace('public HyperLinkClickListener HyperLinkClickListener;','public MonoBehaviour HyperLinkClickListener;')
    text=text.replace('ContentText.OnTextRefresh.AddListener(OnContentTextRefresh);','ContentText.OnTextRefresh += OnContentTextRefresh;')
    before='''\t\tif (WindowManager.Instance != null)
\t\t{
\t\t\tWindowManager.Instance.Close(((Component)this).gameObject);
\t\t}'''
    if text.count(before)!=1:raise ValueError('Review the changed original window close boundary')
    text=text.replace(before,'\t\tif (CloseWindow != null) CloseWindow();\n\t\telse PopupWindow.Hide(null);')
    start=text.index('public class WorldConfirmDialog')
    text=text[:start]+'namespace Zjcs.Official.WorldUI\n{\n'+text[start:]
    # Preserve the existing callers' overloads; all delegate into the original
    # argument-wrapper implementation, including its init/reset ordering.
    extension='''
\t[NonSerialized] public Action CloseWindow;
\tprivate void OnDestroy() => ContentText.OnTextRefresh -= OnContentTextRefresh;
\tpublic void Init(string key, object[] args, Action confirm, Action cancel = null)
\t\t=> Init(new WorldConfirmTextArgs(key,args),confirm,cancel);
\tpublic void SetTitleText(string key, params object[] args)
\t\t=> SetTitleText(new WorldConfirmTextArgs(key,args));
\tpublic void SetHintTextKey(string key, params object[] args)
\t\t=> SetHintTextKey(new WorldConfirmTextArgs(key,args));
'''
    end=text.rfind('}');text=text[:end]+extension+text[end:].rstrip()+'\n}\n'
    return text,original


def verify():
    text,original=expected()
    if PORT.read_text('utf-8-sig')!=text:raise ValueError('The full current confirmation controller differs')
    return dict(original=identity(original),port=identity(PORT),arguments=identity(PORT.parent/'WorldConfirmTextArgs.cs'),
        adapters='Full original controller with namespace/type aliases, preserved native fields, existing overloads delegating to original argument-wrapper methods, explicit local close provider, event subscription syntax and existing destroy cleanup. Hyperlink component binding remains serialized through MonoBehaviour to avoid the existing UI assembly dependency cycle.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    if args.write:
        relative=PORT.relative_to(ROOT).as_posix()
        if subprocess.check_output(['git','diff','HEAD','--',relative],cwd=ROOT):raise ValueError('Preserve independently modified shared confirmation source')
        text,_=expected();PORT.write_bytes(text.encode())
    print(json.dumps(verify(),ensure_ascii=False,indent=2))
