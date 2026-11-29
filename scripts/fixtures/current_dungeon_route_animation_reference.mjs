// Independent Spine JS decoder: exact payload consumption and duration oracle.
import fs from 'node:fs';
import path from 'node:path';
import * as S from '../../.tools/character-art-node/node_modules/@esotericsoftware/spine-core/dist/index.js';
import {BinaryInput} from '../../.tools/character-art-node/node_modules/@esotericsoftware/spine-core/dist/SkeletonBinary.js';
const folder=path.resolve(process.argv[2]);
const proof=JSON.parse(fs.readFileSync(path.join(folder,'animations-source-manifest.json'),'utf8'));
const base=path.join(folder,'resources-staged/AppearanceAssets/Npc/npc_middle_model');
const reader=new S.SkeletonBinary(new S.AtlasAttachmentLoader(new S.TextureAtlas(fs.readFileSync(path.join(base,'npc_middle_model.atlas.txt'),'utf8'))));
const readSkin=reader.readSkin.bind(reader);let strings;
reader.readSkin=(input,...args)=>{strings=input.strings;return readSkin(input,...args);};
const data=reader.readSkeletonData(new Uint8Array(fs.readFileSync(path.join(base,'npc_middle_model.skel.bytes'))));
if(JSON.stringify(strings)!==JSON.stringify(proof.string_pool))throw Error('Original skeleton string pool differs from split metadata');
const clips=[];
for(const row of proof.outputs){
 const raw=fs.readFileSync(row.payload.path),input=new BinaryInput(new Uint8Array(raw),strings);
 const name=input.readString();if(name!==row.name)throw Error('Original split name mismatch: '+row.name);
 const animation=reader.readAnimation(input,name,data);
 if(input.index!==raw.length)throw Error('Unconsumed original split bytes: '+name);
 clips.push({name,duration:animation.duration});
}
fs.writeFileSync(process.argv[3],JSON.stringify({baseAnimations:data.animations.map(a=>a.name),clips}));
console.log('Independent current animation decoder passed:',clips.length,'complete payloads');
