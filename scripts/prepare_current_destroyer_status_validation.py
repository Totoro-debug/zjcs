"""Stage current Destroyer status graphs, including all flame-soul stack displays."""
import hashlib
import json
import os
from pathlib import Path

from prepare_current_status_graph_batch_validation import prepare_batch


def prepare_destroyer(work):
    project = prepare_batch(work, ['flame-soul-current-graphs', 'battlecry-current-graphs',
                                   'protective-runes-current-graphs'])
    cases_path = work / 'status-batch-cases.json'
    cases = json.loads(cases_path.read_bytes())
    case = next(row for row in cases if row['graph']['id'] == 24386)
    fixture = project / 'Assets/Editor' / (case['class_name'] + '.cs')
    source = fixture.read_text('utf-8-sig')
    replacements = {
        'public int StackedCount => 1;': 'public int StackedCount { get; private set; } = 1;\n'
            '        public void SetStack(int value) { int old=StackedCount; StackedCount=value; '
            'OnStatusStackUpdate?.Invoke(this,old,value); }',
        'public bool CanStackCount => false;': 'public bool CanStackCount => true;',
        'int started=0;scope.NativePlayableStarted+=(source,value)=>started++;':
            'int started=0;var startedPrefabs=new HashSet<GameObject>();\n'
            '                scope.NativePlayableStarted+=(source,value)=>{started++;startedPrefabs.Add(source);};',
        'int visible=0;': '''// Cross every original layer boundary, including the shared 6/7/8 graph.
                const string stackPrefix="Combat/FlameSoulGraphs/Prefabs/EcEntity/Fight/FightSkill/24386/playable24386_";
                if(!startedPrefabs.Contains(Resources.Load<GameObject>(stackPrefix+"1")))
                    throw new Exception("Initial flame-soul stack display did not start");
                foreach(int layer in new[]{2,3,4,5,6,7,8,5,1})
                {
                    startedPrefabs.Clear();data.State.SetStack(layer);
                    for(int frame=0;frame<3;frame++){scope.Tick(.02f);scope.LateTick();yield return null;}
                    var expected=Resources.Load<GameObject>(stackPrefix+Math.Min(layer,6));
                    if(!expected||!startedPrefabs.Contains(expected))
                        throw new Exception("Current flame-soul stack graph mismatch at layer "+layer);
                }
                int visible=0;''',
    }
    for old, new in replacements.items():
        if old not in source:
            raise ValueError('Review changed shared status fixture: ' + old)
        source = source.replace(old, new)
    fixture.write_text(source, encoding='utf-8')
    case['fixture_sha256'] = hashlib.sha256(fixture.read_bytes()).hexdigest()
    case['stack_layers'] = [1, 2, 3, 4, 5, 6, 7, 8, 5, 1]
    cases_path.write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    return project


if __name__ == '__main__':
    print(prepare_destroyer(Path(os.environ['ZJCS_VALIDATION_DIR']).resolve()))
