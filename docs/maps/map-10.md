# 地图10：初始岛

[地图索引](README.md) · [总索引](../README.md)

状态：未完成

共用地图迁移及活动保存规则见[世界地图](world-map.md)，开放范围见[离线政策](../common/offline-access.md)。

既有背景音乐、对白与演出音效按[当前音频来源](../../assets/reference/official-map/current-map10-audio-source-manifest.json)接入 `911_156995`，保留各文件现有 WAV 或 Ogg 格式、GUID 与路径，只处理已使用的音频范围。

## 自定义实现

公共状态及单机规则见[世界地图](world-map.md)。缺少可移植官方 shader 时按原纹理与材质参数恢复 Windows 表现，须实际核验，不将近似效果视为官方完全还原。

## 区域详情

字段、完成口径及来源见[主线分章详情](mainline.md#字段口径)；本章单机差异见本页约定及[地图公共规则](world-map.md)。

### 区域 0：初始岛一

- 区域 ID：`10:0`。
- 区域类型：Main（主线）。
- 区域名称：初始岛一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[0]；区域等级 1，SubRank=1；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 1：初始岛二

- 区域 ID：`10:1`。
- 区域类型：Main（主线）。
- 区域名称：初始岛二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[1]；区域等级 3，SubRank=1；进入条件 `1201 {"MapClassId":10,"Region":0,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 2：初始岛三

- 区域 ID：`10:2`。
- 区域类型：Main（主线）。
- 区域名称：初始岛三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[2]；区域等级 5，SubRank=1；进入条件 `1202 {"MapClassId":10,"Region":1,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 3：初始岛四

- 区域 ID：`10:3`。
- 区域类型：Main（主线）。
- 区域名称：初始岛四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[3]；区域等级 7，SubRank=1；进入条件 `1203 {"MapClassId":10,"Region":2,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 4：初始岛五

- 区域 ID：`10:4`。
- 区域类型：Main（主线）。
- 区域名称：初始岛五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[4,5]；区域等级 10，SubRank=1；进入条件 `1204 {"MapClassId":10,"Region":3,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

## 主线剧情详情

### Map10Story/BasicGuide


#### FirstStory

- 剧情 ID：`FirstStory`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：薇兰（840100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=0；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayEnterGameTransitionNode`。

#### RepaireFurniture2

- 剧情 ID：`RepaireFurniture2`。
- 剧情触发条件：直接入口 #16：允许<br>等待入口 #17：允许；条件链：#21 PlayerOnSceneCondition(SceneType=2) → #28 AllNoTipWinClosedCondition() → #19 FinishStoryCondition()；ConditionSatisfied=非(IsStoryState(StoryName="RepaireFurniture2",Status=2))<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=1；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### InitialWeapon

- 剧情 ID：`InitialWeapon`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="InitialWeapon",Status=2))；条件链：#34 PlayerOnSceneCondition(SceneType=2) → #42 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=2；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### FirstWearEquip

- 剧情 ID：`FirstWearEquip`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstWearEquip",Status=2))；条件链：#12 PlayerOnSceneCondition(SceneType=2) → #13 AllNoTipWinClosedCondition() → #20 EquipPosCanWearCondition(EquipPos=[10],OnlyEmptyPos=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=3；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitWindowOpenedNode`。

#### FirstEquipSkill

- 剧情 ID：`FirstEquipSkill`。
- 剧情触发条件：直接入口 #10：And(；Input=HasEmptySkillSlot(SkillType=100,SkillPlanIndex=0)、HasNoWearSkill(SkillType=100,SkillPlanIndex=0))<br>等待入口 #11：非(IsStoryState(StoryName="FirstEquipSkill",Status=2))；条件链：#25 PlayerOnSceneCondition(SceneType=2) → #27 AllNoTipWinClosedCondition() → #36 HasNoWearSkillCondition(SkillTypes=[100,101],SkillPlanIndex=0,OnlySlotEmpty=1) → #13 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=4；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### FirstEnterMap

- 剧情 ID：`FirstEnterMap`。
- 剧情触发条件：直接入口 #5：允许<br>等待入口 #6：非(IsStoryState(StoryName="FirstEnterMap",Status=2))；条件链：#12 PlayerOnSceneCondition(SceneType=2) → #23 AllNoTipWinClosedCondition() → #26 StoryCount{"StoryKey":"FirstEquipSkill","Count":1,"Op":">="} → #8 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=5；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### FirstBattle

- 剧情 ID：`FirstBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstBattle",Status=2))；条件链：#14 PlayerOnMapCondition(MapClassId=10,RegionId=0,mAllowMetSplashHiding=0) → #26 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=6；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitEnterGameNode`、`WaitGameResultNode`。

#### DragCameraGuide

- 剧情 ID：`DragCameraGuide`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="DragCameraGuide",Status=2))；条件链：#14 PlayerOnMapCondition(MapClassId=10,RegionId=0,mAllowMetSplashHiding=0) → #42 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #26 AllNoTipWinClosedCondition() → #47 StoryCount{"StoryKey":"WorldDieConfirm","Count":0,"Op":"<="} → #48 WaitNotInBattleCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=7；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitNotInBattleConditionNode`。

#### FirstGetTaskReward

- 剧情 ID：`FirstGetTaskReward`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstGetTaskReward",Status=2))；条件链：#7 PlayerOnMapCondition(MapClassId=10,RegionId=-1,mAllowMetSplashHiding=0) → #9 TaskStateCondition(ClassId=1000,State=1) → #10 NodeRegisterCondition(Key="TaskListItem.Itself",Register=1) → #12 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=8；不可跳过；禁止战斗中运行；禁止队友运行。

#### EmptySlotWearSkill

- 剧情 ID：`EmptySlotWearSkill`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="EmptySlotWearSkill",Status=2))；条件链：#75 PlayerOnMapCondition(MapClassId=10,RegionId=-1,mAllowMetSplashHiding=0) → #18 HasNoWearSkillCondition(SkillTypes=[100,101],SkillPlanIndex=0,OnlySlotEmpty=1) → #91 HoldSkill{SkillTypes:['ActiveSkill'],Count:1} → #94 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=9；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### EmptySlotWearEquip

- 剧情 ID：`EmptySlotWearEquip`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="EmptySlotWearEquip",Status=2))；条件链：#33 PlayerOnMapCondition(MapClassId=10,RegionId=-1,mAllowMetSplashHiding=0) → #7 EquipPosCanWearCondition(EquipPos=[10,11,12,13],OnlyEmptyPos=1) → #44 HoldEquip{Count:1} → #45 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### MapTrack

- 剧情 ID：`MapTrack`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="MapTrack",Status=2))；条件链：#14 PlayerOnMapCondition(MapClassId=10,RegionId=0,mAllowMetSplashHiding=0) → #26 AllNoTipWinClosedCondition() → #43 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #42 WorldMapProgress{MapClassId: 10,Region:0,Progress:7500} → #47 NodeRegisterCondition(Key="TaskListItem.TraceBtn",Register=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=11；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### GoHomeUnlockHeap

- 剧情 ID：`GoHomeUnlockHeap`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="GoHomeUnlockHeap",Status=2))；条件链：#54 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #57 Level{'Level':3} → #75 WaitHangUpUnlockMetCondition(Furniture=10) → #7 PlayerOnSceneCondition(SceneType=2) → #55 AllNoTipWinClosedCondition() → #56 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=16；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### RepaireBed

- 剧情 ID：`RepaireBed`。
- 剧情触发条件：直接入口 #16：允许<br>等待入口 #17：允许；条件链：#105 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #108 Level{'Level':3} → #117 非 HasItem{'ClassId':4000,'Count':1} → #104 PlayerOnSceneCondition(SceneType=2) → #106 AllNoTipWinClosedCondition() → #107 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #19 FinishStoryCondition()；ConditionSatisfied=非(IsStoryState(StoryName="RepaireBedSpeedUp",Status=2))<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=17；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### BedSpeedUp

- 剧情 ID：`BedSpeedUp`。
- 剧情触发条件：直接入口 #16：允许<br>等待入口 #17：允许；条件链：#105 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #108 Level{'Level':3} → #104 PlayerOnSceneCondition(SceneType=2) → #106 AllNoTipWinClosedCondition() → #107 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #19 FinishStoryCondition()；ConditionSatisfied=非(IsStoryState(StoryName="RepaireBedSpeedUp",Status=2))<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=18；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFurnitureHangUpAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### TemperedEquip

- 剧情 ID：`TemperedEquip`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="TemperedEquip",Status=2))；条件链：#8 PlayerOnSceneCondition(SceneType=2) → #24 PublicBottomBarActiveCondition() → #28 HoldEquip{Count:1} → #42 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=19；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### UpgradeSkill

- 剧情 ID：`UpgradeSkill`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="UpgradeSkill",Status=2))；条件链：#7 PlayerOnSceneCondition(SceneType=2) → #21 EquipSkillCanUpgradeCondition(SkillPlanIndex=0,SkillType=[100,101]) → #54 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=20；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`QueryWindowStateNode`、`WaitAllNoTipWindowClosedNode`。

#### RepaireBaGuaLu

- 剧情 ID：`RepaireBaGuaLu`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#9 PlayerOnSceneCondition(SceneType=2) → #5 CanRepaireFurnitureCondition(Furniture=3) → #13 AllNoTipWinClosedCondition() → #14 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=29；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### FirstMergeItem

- 剧情 ID：`FirstMergeItem`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#7 PlayerOnSceneCondition(SceneType=2) → #21 AllNoTipWinClosedCondition() → #20 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #31 StoryCount{"StoryKey":"RepaireBaGuaLu","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=30；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### FirstPay

- 剧情 ID：`FirstPay`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(Or(；Input=IsStoryState(StoryName="FirstPay",Status=2)、QueryPlayerCondition(Type="HasItem",Param="{'ClassId':35602,'Count':1}",IsMet=0)、QueryPlayerCondition(Type="HasItem",Param="{'ClassId':35603,'Count':1}",IsMet=0)))；条件链：#13 FunctionLimitCondition(Type=49,Arg0=0,Arg1=0,IsLimit=0) → #32 非 HasItem{'ClassId':35602,'Count':1} → #33 非 HasItem{'ClassId':35603,'Count':1} → #29 WaitStoryInStateCondition(StoryName="FindGoddessTip",Status=2) → #26 PlayerOnSceneCondition(SceneType=2) → #10 AllNoTipWinClosedCondition() → #11 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=37；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`OpenWindowNode`、`WaitAllNoTipWindowClosedNode`。

#### RepaireGoddess

- 剧情 ID：`RepaireGoddess`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="RepaireGoddess",Status=2))；条件链：#11 PlayerOnSceneCondition(SceneType=2) → #7 CanRepaireFurnitureCondition(Furniture=5) → #25 AllNoTipWinClosedCondition() → #26 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=38；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowClosedNode`、`WaitWindowOpenedNode`。

#### WorldDieConfirm

- 剧情 ID：`WorldDieConfirm`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#24 PlayerOnMapCondition(MapClassId=10,RegionId=2,mAllowMetSplashHiding=0) → #25 StoryCount{"StoryKey":"PromotedZB","Count":0,"Op":"<="} → #6 HpPercent{'Percent':0.001,'Op':'<='} → #34 WaitWindowOpenCondition(WindowPrefab={"mWindowPath":"ConfirmDialog/WorldCharacterDyingConfirmDialog","mPrefabGUID":"f637275e4700002448f16469b38bb021"}) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitWindowOpenConditionNode`。

#### CureGuide

- 剧情 ID：`CureGuide`。
- 剧情触发条件：直接入口 #1：CanGetFixedReward(FixedRewardId=6)<br>等待入口 #2：允许；条件链：#18 PlayerOnMapCondition(MapClassId=10,RegionId=-1,mAllowMetSplashHiding=0) → #19 HasItem{"ClassId":7500,"Count":1,"Op":">="} → #13 HpPercent{'Percent':0.5,'Op':'<'} → #15 HpPercent{'Percent':0.00001,'Op':'>'} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

### Map10Story/ChickChaos


#### FirstMeetChaos

- 剧情 ID：`FirstMeetChaos`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=12；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitGameResultNode`。

#### FirstMeetChaos2

- 剧情 ID：`FirstMeetChaos2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#37 MapLogicEntityEndByTag{Tag: "混沌使魔_初始二"} → #34 PlayerOnSceneCondition(SceneType=3) → #35 WaitStoryInStateCondition(StoryName="FirstMeetChaos",Status=2) → #36 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=13；不可跳过；禁止战斗中运行；禁止队友运行。

#### SavingChick

- 剧情 ID：`SavingChick`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":34.0,"y":37.0},"UnlockRadius":-1,"SetOnSkip":1,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=14；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### ChickYell

- 剧情 ID：`ChickYell`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=21；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickFly

- 剧情 ID：`ChickFly`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#58 MapLogicEntityEndByTag{Tag: "混沌怪物_初始三"} → #56 PlayerOnSceneCondition(SceneType=3) → #57 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=22；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickYell2

- 剧情 ID：`ChickYell2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=23；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickFly2

- 剧情 ID：`ChickFly2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#58 MapLogicEntityEndByTag{Tag: "混沌怪物_初始四"} → #56 PlayerOnSceneCondition(SceneType=3) → #57 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=24；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickChat

- 剧情 ID：`ChickChat`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=25；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickChat2

- 剧情 ID：`ChickChat2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=26；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### PromotedZB

- 剧情 ID：`PromotedZB`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#7 PlayerOnSceneCondition(SceneType=3) → #31 EnterMapRegionCondition(MapClassId=10,RegionId=4,mAllowMetSplashHiding=0,RegionStatus=0,OnlyCheckMove=0) → #24 非 SubRank{'SubRank':2} → #25 Level{'Level':10} → #26 HpPercent{'Percent':0.001,'Op':'<='} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=27；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CloseAllWindowNode`、`SetStoryStateNode`。

#### PlayerUpgrade

- 剧情 ID：`PlayerUpgrade`。
- 剧情触发条件：直接入口 #1：QueryPlayerCondition(Type="SubRank",Param="{'SubRank':'Norank','Op':'='}",IsMet=0)<br>等待入口 #2：非(IsStoryState(StoryName="PlayerUpgrade",Status=2))；条件链：#15 PlayerOnSceneCondition(SceneType=2) → #17 SubRank{'SubRank':'Norank','Op':'='} → #18 Level{'Level':10,'Op':'>='} → #21 AllNoTipWinClosedCondition() → #23 PublicBottomBarActiveCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=28；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### DefeatStoneStatue

- 剧情 ID：`DefeatStoneStatue`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#41 MapLogicEntityEndByTag{Tag: "守护者_初始五"} → #38 PlayerOnSceneCondition(SceneType=3) → #40 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=32；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`EntityPlayableSupporterViewNode`。

#### UnlockFangBei

- 剧情 ID：`UnlockFangBei`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=35；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`、`WaitAllNoTipWindowClosedNode`。

#### ClickFangBei

- 剧情 ID：`ClickFangBei`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#109 WaitMapEntityInStateCondition(LoEntityId=501,Tag="方尖碑_初始",State=0) → #114 PlayerOnMapCondition(MapClassId=10,RegionId=4,mAllowMetSplashHiding=0) → #110 WaitStoryInStateCondition(StoryName="UnlockFangBei",Status=2) → #113 WorldMapProgress{MapClassId: 10,Region:4,Progress:8300} → #111 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=36；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### UnlockMonument

- 剧情 ID：`UnlockMonument`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="UnlockMonument",Status=2))；条件链：#25 EnterMapRegionCondition(MapClassId=10,RegionId=4,mAllowMetSplashHiding=0,RegionStatus=0,OnlyCheckMove=0) → #31 WaitMapEntityInStateCondition(LoEntityId=-1,Tag="方尖碑_初始",State=1) → #26 WorldMapProgress{MapClassId: 10,Region:4,Progress:10000} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=36；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

### Map10Story/ChickChaos/Entity


#### EntityVineLock

- 剧情 ID：`EntityVineLock`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=33；不可跳过；禁止战斗中运行；禁止队友运行。
