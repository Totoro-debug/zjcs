"""Preserve distinct object references into one external native prefab.

An exported prefab's root and components share its GUID and have different local
file IDs. Treating the GUID as the object identity silently aliases those targets.
The original PPtr and recovered object map establish the exact component target.
"""
from UnityPy.classes.PPtr import PPtr
from prepare_current_partner_native import identity


class NativePrefabReferenceBinding:
    def learn(self,source,native,owner):
        if (isinstance(source,dict) and source.get('m_PathID') and 'm_FileID' in source
                and isinstance(native,dict) and native.get('guid') and native.get('fileID')):
            obj=PPtr(**source,assetsfile=owner.assets_file).deref()
            key=(native['guid'],native['fileID'])
            if not hasattr(self,'prefab_reference_objects'):self.prefab_reference_objects={}
            previous=self.prefab_reference_objects.get(key)
            if previous is not None and identity(previous)!=identity(obj):self.verify_duplicate(previous,obj)
            self.prefab_reference_objects[key]=obj
            if obj.type.name!='MonoBehaviour':self.objects[native['guid']]=obj
            return
        return super().learn(source,native,owner)

    def replace(self,value):
        if isinstance(value,dict) and value.get('guid') and value.get('fileID'):
            obj=getattr(self,'prefab_reference_objects',{}).get((value['guid'],value['fileID']))
            if obj is not None:return self.original_asset(obj)
        return super().replace(value)

    def original_asset(self,obj):
        if obj.type.name=='MonoScript':
            script=obj.read(check_read=False)
            name='.'.join(filter(None,(script.m_Namespace,script.m_ClassName)))
            if name not in self.scripts:raise ValueError('Bind the actual original animation script: '+name)
            return self.scripts[name]
        if obj.type.name=='MonoBehaviour':
            fields=self.recovery.fields(obj)
            owner=fields.get('m_GameObject')
            if owner and owner.get('m_PathID'):
                root=PPtr(**owner,assetsfile=obj.assets_file).deref()
                while True:
                    transform=root.read().m_Component[0].component.read()
                    if not transform.m_Father.path_id:break
                    root=transform.m_Father.read().m_GameObject.deref()
                pointer=super().original_asset(root)
                selected=self.prefab_selections[identity(root)]['selection']
                local_id=selected['objects'].get(identity(obj))
                if local_id is None:raise ValueError('External prefab component is absent from its recovered original object map: '+identity(obj))
                result=dict(pointer,fileID=local_id)
                if not hasattr(self,'prefab_component_references'):self.prefab_component_references={}
                self.prefab_component_references[identity(obj)]=dict(source=self.recovery.apk.provenance(obj),root=identity(root),pointer=result)
                return result
        return super().original_asset(obj)
