"""Reuse the canonical native graph converter's explicit script registrations."""
import prepare_battle_skill_graph_assets as canonical


def shared_bindings():
    bindings = canonical.native_script_bindings()
    bindings['source_scripts'][-1651665251] = dict(name='ApplyOnStopClearTrail', namespace='',
        target_namespace='Zjcs.Official.BattleSkillPlayables', source='ApplyOnStopClearTrail.cs',
        runtime='unity/Assets/Game/Runtime/Official/BattleSkillPlayables/ApplyOnStopClearTrail.cs')
    return bindings
