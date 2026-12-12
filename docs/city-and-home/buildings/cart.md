# 小推车

[主城与建筑索引](../city-and-home.md) · [总索引](../../README.md)

状态：部分完成

## 原始功能描述

官方小推车（`EFurniture.Cart = 10`、`4011`）为无解锁条件、无修复成本的户外默认挂机建筑，位于主城户外挂机位 `(-8.92, -4.51, 0)`，随昼夜与天气皮肤联动切换外观。所选官方中文表未提供该家具的物品描述，不补写替代文案。

官方修复界面原文：“能够装载各种物品的小推车，挂机获取的资源都装在这里了。”

官方规则窗口原文（[固定来源核验](../../../assets/reference/home-cart-descriptions-source-manifest.json)）：

- “家园中的小推车，能够挂机产出各种资源。”
- “每种挂机资源的产出可以分别进行升级。”
- “升级挂机资源，可以提升产出效率和储量上限。”
- “支线探索、月卡等途径可提供挂机资源产出加成。”
- “小推车的挂机收益时长上限为36小时。”

小推车管理 8 项挂机资源产出（`HangUpId` `2~9`）：`3/4/5`（Lv1 解锁）、`6/8`（Lv3 解锁）、`2`（Lv15 解锁）、`7`（Lv24 解锁）、`9`（Lv45 解锁），解锁即赠送 `initialExtraRewardSeconds` 初始挂机时长。窗口提供各产出项解锁、单次升级与 `Map 12` 解锁后的多级提升（`Function 175` 一次最多 10 级，上限受赐福等级 `FurnitureLevelUpLimit` 限制）、产量与加成详情（`HangUpCartItemDetailDialog`、`PopTipOutputAddition`）、赐福等级超链接规则（`<link=1000>`）、小推车规则与装备掉率预览（`CartRule`、`rewardRules 11100`）、批量一键领取（`AwardPanel`）及 30 级开启的场景一键收取开关（`Function 164`）。

## 完成概要

已接入官方小推车场景、皮肤与天气组合、原生管理、详情、升级、规则及领奖界面，以及红点和音效资源。[场景来源](../../../assets/reference/home-cart-native-source-manifest.json) · [窗口来源](../../../assets/reference/home-cart-windows-native-source-manifest.json)

已安装外观的完整官方输入与当前来源一致，沿[当前绑定](../../../assets/reference/current-additional-identical-prefab-inputs-source-manifest.json)保留原预制体、格式和资源标识；引用素材分别维护来源。

窗口既有文案、规则提示及皮肤／天气字段沿[当前配置来源](../../../assets/reference/current-home-cart-ui-configuration-source-manifest.json)替换，加载器按固定来源检查版本；仅保留已有文本键和配置结构，缺失的可选物品描述继续沿用原有空值适配。

修复按钮提交所有权、场景修复特效自然结束、原生解锁通知及关闭后进入功能状态已通过隔离 Unity 实际交互和画面验证。家具图标的实例化变换复用[共用官方规则](../../common/shared-ui.md#本地窗口与滚动池)，修复界面与解锁通知保留正确的图标位置。

领奖控制器复用[固定来源的共用奖励接口](../../common/shared-ui.md#本地窗口与滚动池)，保留原生显示与关闭时序；奖励合并复用已迁移的官方合并排序模块，保持原有数量、附加状态与处理顺序。

场景定位、皮肤与天气切换、正式装潢页选用、原生窗口交互、单级与十级升级扣料、地图门禁、领取及存档恢复已通过隔离 Unity 检查。八项产出均已通过原生按钮解锁、初始挂机时长与冷读恢复检查，详情定位已核对实际渲染。

验证入口共用编辑器与 Windows Player 的同一套流程，装潢交互复用主城公共模拟点击与滚动模块。有效活动的原生入口、分组加成、倒计时、点外关闭及音效事件与实际播放状态已通过隔离编辑器检查，并核对实际渲染。领奖面板已接入已核实无来源的普通道具原生详情，共用主城弹窗层级；装备奖励盒已核实全部普通来源分支，并补齐官方白色品质背景；白、蓝、紫、橙品质的实际点击、原文与图标、点外关闭、无重复发放及经验／库存冷读恢复已完成隔离编辑器验证。石块与木材在委托解锁等级前后均保留完整来源门禁，原生委托窗口接通前不以占位页开放详情。其余领奖道具的来源生成与导航、当前 Windows 构建产物的完整链路仍待补验，因此建筑保留“部分完成”。

## 单机适配实现

**解锁—交互—功能验收回执：已接入公共建筑模块。** 小推车的原生修复动画完成后写入 `unlock-animation`，场景点击打开挂机窗口后依次写入 `interaction` 与 `function`；三个阶段沿主城存档幂等保存，并由主城验收覆盖场景指针、原生关闭和冷读回执。

- **指针位置**：详情与加成提示复用同一输入快照；自动验证向独立测试宿主注入模拟点击位置，并检查详情背景位于实际渲染视口内。
- **运行时扩展注册**：保持只读 `StreamingAssets/Home/rules.json` 与表格载荷不变，在 `HomeFeatureRuntime.Cart` 启动时通过 `OfficialHomeRules.Cart` 动态注册 `4266` 女仆咖啡皮肤及道具记录，并由 `HomeSceneView` 让户外 `EFurniture.Cart` 始终保持原生表现。
- **共用挂机与红点底座**：扩展 `OfflineHomeProgression`（`initialExtraRewardSeconds` 解锁种子与最多 10 级批量升级）、`OfflineHomeBedServices`/`OfflineHomeBedAwards`（条件轮询、`HomeConditionNode` 求值、装备盒默认图标与统一领奖流）、`OfflineHomeHangUpTipSource`（支持默认解锁家具判定）及 `WorldMultiLanguageText`（`<midsize>` 富文本标签转换）。
- **独立窗口栈与音频宿主**：`OfflineHomeCartServices`/`OfflineHomeCartWindows` 接入 `HomeHudView` 栈式弹窗与返回关闭，切换窗口时安全接管并还原 `OfficialWwiseEvent.Host`（含 `IProfessionSoundObjectHost`）；共用产出与装潢机制分别维护在[离线产出](../functions/offline-income.md)与[建筑管理](management.md)。
