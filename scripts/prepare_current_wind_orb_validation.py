"""Stage current wind-orb shared-stack displays and companion profession statuses."""
import hashlib
import json
import os
from pathlib import Path

from prepare_current_status_graph_batch_validation import prepare_batch


def prepare_wind_orbs(work):
    project = prepare_batch(work, ['wind-orb-current-graphs', 'profession-current-graphs'])
    cases_path = work / 'status-batch-cases.json'
    cases = json.loads(cases_path.read_bytes())
    case = next(row for row in cases if row['graph']['id'] == 24385)
    fixture = project / 'Assets/Editor' / (case['class_name'] + '.cs')
    source = fixture.read_text('utf-8-sig')
    replacements = {
        'public int StackedCount => 1;': 'public int StackedCount { get; private set; } = 1;\n'
            '        public void SetStack(int value) { int old=StackedCount; StackedCount=value; '
            'OnStatusStackUpdate?.Invoke(this,old,value); }',
        'public bool CanStackCount => false;': 'public bool CanStackCount => true;',
        'public int? ShareId => null;': 'public int? ShareId => 24069;',
        'int started=0;scope.NativePlayableStarted+=(source,value)=>started++;':
            'int started=0;var startedPrefabs=new HashSet<GameObject>();\n'
            '                scope.NativePlayableStarted+=(source,value)=>{started++;startedPrefabs.Add(source);};',
        'shell.OnStart(true);((IECView)view).Load(data,false);':
            'agent.StatusToShareStack[24069]=1;\n'
            '                shell.OnStart(true);((IECView)view).Load(data,false);',
        'int visible=0;': '''// The authoritative total is supplied at the shared-state boundary.
                const string stackPrefix="Combat/WindOrbGraphs/Prefabs/EcEntity/Fight/FightSkill/24385/playable24385_";
                if(!startedPrefabs.Contains(Resources.Load<GameObject>(stackPrefix+"1")))
                    throw new Exception("Initial wind-orb stack did not start its original graph");
                foreach(int layer in new[]{2,3,4,5,6,7,8,9,10,5,1})
                {
                    startedPrefabs.Clear();agent.StatusToShareStack[24069]=layer;data.State.SetStack(layer);
                    for(int frame=0;frame<3;frame++){scope.Tick(.02f);scope.LateTick();yield return null;}
                    if(!startedPrefabs.Contains(Resources.Load<GameObject>(stackPrefix+layer)))
                        throw new Exception("Current wind-orb graph mismatch at layer "+layer);
                }
                // A second actual native entity must replace the shared display.
                var peer=UnityEngine.Object.Instantiate(prefab,host.transform);
                var peerDriver=peer.GetComponentInChildren<ECViewDriver>(true);
                var peerView=peerDriver.GetView<ECFightStatusPlayableView>();
                var peerData=new Data();peerData.State.SetStack(2);
                peer.GetComponent<MyEntity>().Entity=peerData;
                var peerShell=peer.GetComponent<MyFightStatus>();
                peerShell.Bind(new Context {State=peerData.State,Owner=unit,Agent=agent,CurrentPlayableView=peerView},scope);
                peerView.MyPlayableManager=scope;
                ((IECView)peerView).Init(new Bridge {GameObject=peerDriver.gameObject,Driver=peerDriver});
                startedPrefabs.Clear();agent.StatusToShareStack[24069]=5;
                peerShell.OnStart(true);((IECView)peerView).Load(peerData,false);
                for(int frame=0;frame<3;frame++){scope.Tick(.02f);scope.LateTick();yield return null;}
                if(agent.MyDisplayFightStatusEachShareStatus[24069]!=peerShell||
                    !startedPrefabs.Contains(Resources.Load<GameObject>(stackPrefix+"5")))
                    throw new Exception("Native shared wind-orb display did not replace its previous owner");
                ((IECView)peerView).Unload();peerShell.OnEnd();UnityEngine.Object.Destroy(peer);
                agent.StatusToShareStack[24069]=0;data.State.SetStack(0);
                if(agent.MyDisplayFightStatusEachShareStatus.ContainsKey(24069))
                    throw new Exception("Zero shared stacks kept the wind-orb display owner");
                agent.StatusToShareStack[24069]=10;data.State.SetStack(1);
                for(int frame=0;frame<3;frame++){scope.Tick(.02f);scope.LateTick();yield return null;}
                if(agent.MyDisplayFightStatusEachShareStatus[24069]!=shell)
                    throw new Exception("Original wind-orb owner did not recover its shared display");
                int visible=0;''',
    }
    for old, new in replacements.items():
        if old not in source:
            raise ValueError('Review changed shared wind-orb fixture: ' + old)
        source = source.replace(old, new)
    fixture.write_text(source, encoding='utf-8')
    case['fixture_sha256'] = hashlib.sha256(fixture.read_bytes()).hexdigest()
    case['stack_layers'] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 5, 1, 0]
    case['shared_display'] = ['native peer replacement', 'zero clears display',
                              'restored owner uses shared total 10 while personal count is 1']
    cases_path.write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_wind_orbs(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
