# 装备、强化、继承与星石

[总索引](../README.md) · [装备索引](../equipment/README.md) · [属性与词条](../equipment/affixes.md) · [套装加成](../equipment/sets.md) · [获取来源与合成碎片](../equipment/acquisition.md)

状态：未完成

## 功能简介

人物装备页和行囊装备分类提供五槽穿戴、候选、详情、强化、继承、星石镶嵌与拆卸。

Unity 已接入装备实例、属性来源、本地存档事务和部分页面交互。当前面板由人物页节点工厂组合，尚未恢复完整官方装备界面。候选列表与滚动行正迁入固定来源原生预制体和控制器，复用共用滚动回收、剧情节点及窗口生命周期；来源见[原生列表清单](../../assets/reference/character-ui/equipment-list-native-source-manifest.json)。正式人物页仍需绑定原始装备图标与对比详情服务后切换入口。装备图标、迷你星石与锁定组件按固定来源完整迁移，保留强化显示、职业限制、已穿戴标记、星石刷新及锁定回调顺序；玩家状态、配置及资源句柄由正式装备模块的服务提供，见[图标代码来源](../../assets/reference/character-ui/equipment-icons-runtime-source-manifest.json)。图标原生预制体和有装备列表分支仍在接入。

## 原始官方实现

装备实例、主副属性、随机词条、品质、套装、祝福、强化、继承与星石遵循官方 `EquipInfo`、`EquipAttributeInfoParser`、`PlayerEquipDataExt` 及对应配置。词条互斥、属性计算和战斗被动效果沿用官方规则。

详情与正式属性来源共用主属性、副属性及普通词条的数值函数，保留官方整数截断顺序，分别计算原始赐福增量与当前位面实际生效的增量。

装备比较、详情及其属性、套装和星石行使用固定来源的原生层级、控件状态与外部模板；见[原生详情来源](../../assets/reference/character-ui/equipment-detail-native-source-manifest.json)。原生控制器通过正式装备服务读取实例、计算属性并执行穿戴；初始剧情仅等待实际窗口、按钮和穿戴事件，不另建详情页或在选中候选时自动穿戴。

## 完整还原部分

- `OfflineEquipmentProfile` 保存装备实例、部位关系、词条、星石及强化状态；装备操作通过角色存档事务提交。
- 原始待净化属性与现有词条分开保存，保留字典键；缺字段旧档恢复为空，重复键及无效词条拒绝加载。其事务、磁盘重开和[行囊资格查询](inventory.md)已完成独立 Unity 验证，净化操作与完整原生界面仍待完成。
- `OfficialEquipmentGenerator` 按官方装备配置和随机权重生成装备；装备等级、祝福、品质、词条互斥与套装参与属性计算。
- 角色页已接入装备槽、候选、详情、比较、强化、继承及星石操作。装备规则载荷与局部界面资源入口见[Unity装备界面来源清单](../../unity/Assets/Official/Equipment/UI/source-manifest.json)。
- 装备生成、属性和等级限制的规则载荷按项目固定来源完整解码规则表和等级属性，输入及运行载荷见[装备运行来源清单](../../assets/reference/equipment-runtime-source-manifest.json)。Unity 通过显式绑定、载荷大小、SHA256、输入清单和必需表核验资源；来源版本保存在清单中。官方方法对照也读取同一固定来源。
- 共鸣属性按原 `PlayerData.ActivedEquipResonanceLevel` 读取独立的已激活记录，复用原 `EquipResonanceInfoParser.PostParse`／`CalcEquipResonanceProps` 累计各档 `Effect`，不按当前穿戴数量自动激活或仅保留最高档。家园去赐福投影仍沿其来源清单独立迁移。新档与缺字段旧档均为原默认 0。手动激活事务与原生界面仍缺。共鸣记录来源见[共鸣记录接线清单](../../assets/reference/home-resonance-profile-source-manifest.json)。

## 自定义实现

服务端星石返还参数未在客户端提供。单机拆卸时返还原有星石，不增加费用或额外奖励。

## 尚未实现

- 共鸣手动激活、条件核对、原生按钮与动画，及其他属性消费者的统一。
- 官方装备各面板的完整坐标、锚点、字体、层级、动画、音效、升级粒子与继承奖励表现。
- `IsApplyInBattle=false` 的类型 4 被动词条战外属性转换尚未接入人物属性来源；继承成功后的逐项结果页仍缺失。
- 完整装备操作、存档冷读与 Windows Player 流程尚未完成 Unity Play Mode 验证和发布。

## 来源与相关实现

[OfflineEquipmentProfile.cs](../../unity/Assets/Game/Runtime/Offline/Equipment/OfflineEquipmentProfile.cs)、[OfflineEquipmentOperations.cs](../../unity/Assets/Game/Runtime/Offline/Progression/OfflineEquipmentOperations.cs)、[OfficialEquipmentGenerator.cs](../../unity/Assets/Game/Runtime/Offline/Equipment/OfficialEquipmentGenerator.cs)、[OfflineEquipmentPropSource.cs](../../unity/Assets/Game/Runtime/Offline/Progression/OfflineEquipmentPropSource.cs)。

装备词条筛选与替换参数的来源及适配入口见[战斗规则来源](../../assets/reference/battle-rules/equipment-selection-source-manifest.json)和[词条替换来源](../../assets/reference/battle-rules/equipment-term-source-manifest.json)。
