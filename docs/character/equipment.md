# 装备、强化、继承与星石

[总索引](../README.md) · [装备索引](../equipment/README.md) · [属性与词条](../equipment/affixes.md) · [套装加成](../equipment/sets.md) · [获取来源与合成碎片](../equipment/acquisition.md)

状态：未完成

## 功能简介

人物装备页和行囊装备分类提供五槽穿戴、候选、详情、强化、继承、星石镶嵌与拆卸。

Unity 已接入装备实例、属性来源和本地存档事务。初始准备流程的候选列表、图标、比较详情与穿戴接入固定来源原生预制体和控制器，复用正式装备规则、滚动回收、剧情注册及窗口生命周期；来源见[原生列表清单](../../assets/reference/character-ui/equipment-list-native-source-manifest.json)和[图标代码来源](../../assets/reference/character-ui/equipment-icons-runtime-source-manifest.json)。原生服务当前承接初始装备范围，进阶装备的来源代理、净化、升级和其他窗口继续由本页管理，不据此认定完整装备模块已还原。

原生装备图标、星石缩略图与附件配置的[完整资源目录](../../assets/reference/character-ui/equipment-icons-native-source-manifest.json)已接入主城共用装备窗口，补齐目录类型及其原生引用。已通过隔离 Unity 的真实领奖、候选列表点击、比较与确认穿戴、角色存档冷读，并核对列表、比较和穿戴后的实际渲染；该完成范围限于初始装备链路，进阶装备、完整人物页布局和 Windows Player 仍按下文继续核验。

## 原始官方实现

装备实例、主副属性、随机词条、品质、套装、祝福、强化、继承与星石遵循官方 `EquipInfo`、`EquipAttributeInfoParser`、`PlayerEquipDataExt` 及对应配置。词条互斥、属性计算和战斗被动效果沿用官方规则。

角色初始化与星石合成共用经来源校验的锻造规则；当前配置须能直接用于服务初始化，历史输入的保留规则见[官方来源约定](../../assets/reference/SOURCES.md)。

详情与正式属性来源共用主属性、副属性及普通词条的数值函数，保留官方整数截断顺序，分别计算原始赐福增量与当前位面实际生效的增量。

新获得标记按装备实例索引保留在当前玩家会话，查看装备时移除，退出玩家会话后清空，不写入永久存档。初始剑、杖的详情获取入口按官方来源代理和奖励展开结果处理；剧情发奖本身不额外创建获取来源。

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
