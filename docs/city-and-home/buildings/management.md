# 建筑修复、解锁、升级与装潢

[主城与建筑索引](../city-and-home.md) · [总索引](../../README.md)

状态：部分完成

## 功能简介

维护各建筑共用的未修复、可修复、已修复状态，产出项解锁与升级，以及家具、主题和环境装潢。床、小推车、果树等设施的专属行为见[建筑导航](../city-and-home.md#建筑)。

套装、逐件获取条件与迁移状态见[家具装潢索引](../decoration/README.md)。

## 当前完成详情

- 建筑状态以官方资格和本地所有权计算，修复和升级执行费用检查。产出解锁、等级与装潢选择按角色保存。[配置来源](../../../assets/reference/home-rules-current-source-manifest.json) · [条件来源](../../../assets/reference/home-condition-source-manifest.json)
- **条件预告公共模块：已完成迁移与隔离 Unity 验证。** 建筑与小推车共用官方选择器，保留复合条件的展开、去重、排序与刷新顺序，原生文字和点击反馈使用官方中文及参数。已核验当前建筑条件、原生提示渲染、资格变化与订阅释放；提示复用正式主城的区域字体和原材质，运行字形缓存按实例隔离。各建筑连续流程与 Windows Player 仍按所属页单独核验，不由此标记建筑整体完成。[预告来源](../../../assets/reference/home-condition-notices-source-manifest.json)
- 原生修复窗口及特效沿预制体时序切换模型，保留剧情上下文。存档变化刷新条件、收益和外观，切换家园使用对应通知。
- 既有修复窗口家具图标采用[当前原生来源](../../../assets/reference/current-home-furniture-icon-prefabs-source-manifest.json)，保留原对象引用、脚本绑定及是否需要的状态切换配置；纹理、材质和骨骼复用已绑定的当前资源，不扩展未使用家具。
- 修复窗口、成功提示及其收益行采用[当前窗口原生来源](../../../assets/reference/current-home-repair-window-prefabs-source-manifest.json)，按新版组件列表移除旧泛光组件，保留已有音效适配、原生动画及关闭交互；文案读取器的版本检查与固定来源一致。
- 自动解锁的所有权与待确认提示同笔保存，已有窗口关闭后再播放原生成功提示。关闭提示时保存确认；中断或写入失败后可恢复重试。资格变化会刷新隐藏的原生修复提示，已拥有建筑不因该通知重启修复演出。
- 建筑与伙伴沿原图处理动态红点，点击音效保留碰撞体过滤与原发声对象。可勾选确认的免提示记录由所属玩法保存。[共用界面](../../common/shared-ui.md#本地窗口与滚动池)
- 部分设施修复后仍显示入口提示，专属剧情、原生交互与装潢恢复按设施核验。

## 关联范围

各设施的原始功能、完成概要与单机差异由[建筑导航](../city-and-home.md#建筑)中的独立页面维护。共用收益结算见[离线产出](../functions/offline-income.md)。

既有家具解锁剧情的数据采用[当前剧情来源](../../../assets/reference/current-home-furniture-stories-source-manifest.json)，保持原有剧情选择及资源标识。语音采用[当前音频来源](../../../assets/reference/current-furniture-story-audio-source-manifest.json)，保留原 PCM 格式、GUID 和资源路径；界面另行维护来源。

既有家具固定分层演出音效按[当前完整音频库来源](../../../assets/reference/current-native-layered-audio-source-manifest.json)保留各层、延迟与增益，不以单条媒体替代完整混合音效。

## 原始描述与完成口径

各建筑页分别记录官方物品说明与修复界面说明；两处相同时共用一段原文。缺失的物品说明明确记为未提供，文案与设施作用不符时保留原文并解释，不自行补造。说明、配置、条件引用闭包、控制器与中文表均已按固定来源核验，凭据见[建筑原始功能来源](../../../assets/reference/home-buildings/source-manifest.json)，可通过提取工具重新核验；该参考数据不替换已迁移的运行规则。

“部分完成”只说明已有实现；“已完成”须完成原生场景和界面、个人资格与解锁剧情、专属交互与动画、本地状态与冷读恢复，以及实际 Windows Player 验证。独立功能验证完成后可单独标记，不能由资源已接入推导建筑已完成。共享规则和已确认方案只在所属公共或功能页维护，各建筑引用同一所有者。
