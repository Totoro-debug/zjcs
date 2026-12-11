# NPC邀请、站位与战前准备

[总索引](../README.md)

状态：未完成

## 功能简介

维护原 NPC 邀请资格、队伍、站位及战前准备。

战前换位范围、拖拽参数、Sprite、材质、动画与预制体按当前官方输入同步；运行载荷不绑定来源版本，迁移依据见[战斗准备当前来源清单](../../assets/reference/battle-rules/preparation-source-manifest.json)。Unity Editor 已检查原生绑定与动画，并在隔离场景将现有准备区 Sprite 渲染到 RenderTexture 核验。

## 原始官方实现

邀请窗口沿用原生 prefab、虚拟列表及安全区域适配。来源凭据见 [邀请界面来源清单](../../assets/reference/npc-assistance/team-ui-source-manifest.json)。

组队下拉框的既有控制器和空闲片段按[当前下拉控件来源](../../assets/reference/npc-assistance/current-team-dropdown-controller-source-manifest.json)维护；完整状态机与当前共用控制器一致，三个动作分别对应现有当前片段，保留原目录、GUID、对象编号及导入设置。窗口层级及交互字段分别维护来源。

组队页签的既有动画覆盖控制器按[当前覆盖来源](../../assets/reference/current-tab-override-controllers-source-manifest.json)维护，片段键的对象身份沿[素材共用约定](../asset-management.md#目录与版本管理)。

组队血条既有闪烁片段按[当前完整导出来源](../../assets/reference/current-remaining-ui-clip-projections-source-manifest.json)同步原生曲线及实际 UI Image 脚本引用，保留 Animation 播放模式、片段格式、GUID 和加载路径。

现有 NPC 属性计算采用当前 APK 与 `911_156995` 的原生运行库和既有 Luban 表，见[属性运行库来源](../../assets/reference/current-partner-npc-runtime-source-manifest.json)。保留已有隔离程序集身份、路径及 GUID，与地图运行库共存；共用属性二进制引用[地图共享资源](../../assets/reference/official-map/current-shared-map-resources-source-manifest.json)，不另存旧版本副本。

既有助战条件、伙伴、等级、职业、邀请及技能规则按[当前规则来源](../../assets/reference/current-npc-assistance-rules-source-manifest.json)同步，保留原 JSON 格式和既有条目。

既有邀请界面与伙伴名字文本按[当前中文来源](../../assets/reference/current-npc-assistance-texts-source-manifest.json)维护，保留原有条目和资源身份。

既有 NPC 战斗回退模型使用当前 APK 与 `911_156995` 的官方骨骼、拆分动画、皮肤、图集和贴图，见[当前模型来源](../../assets/reference/current-npc-fighter-resources-source-manifest.json)。沿用 Spine 4.2.28 和既有 PNG 通道格式，同步图集页尺寸、材质顺序及模型目录；仅补齐现有模型实际引用的必要依赖。Windows 材质与离线烘焙加载适配继续复用，原生延迟加载组件不直接写入回退加载器。

既有伙伴原生模型保存的[贴图加载器记录](../../assets/reference/battle-animation/current-partner-loader-records-source-manifest.json)与[动画控制器记录](../../assets/reference/battle-animation/current-partner-controller-records-source-manifest.json)按当前官方完整字段及实际 Animator 引用维护；内容和格式相同则保留原 JSON、GUID 与加载路径。纹理、图集、骨骼和动画片段分别维护来源。

已有伙伴的应用动画控制器及其 Animator 引用按[当前绑定来源](../../assets/reference/battle-animation/current-partner-application-animation-bindings-source-manifest.json)维护，保留原有伙伴范围和绑定格式。

[既有伙伴动画器目录](../../assets/reference/battle-animation/current-appearance-animation-catalogs-source-manifest.json)逐项关联当前完整控制器凭据及实际原生地址，保留历史适配编号、通用模型共用关系和目录顺序；不能按文件名推定另一套伙伴编号映射。目录内容与格式保持原样，不新增控制器。

伙伴既有挂点层级按[当前挂点来源](../../assets/reference/battle-animation/current-partner-attachments-source-manifest.json)维护，状态容器使用原生排序组及其配置。

[材质与纹理记录](../../assets/reference/battle-animation/current-partner-material-records-source-manifest.json)沿当前真实引用维护。既有 PNG 以[完整像素来源](../../assets/reference/battle-animation/current-partner-texture-pixels-source-manifest.json)核对，格式和像素相同则保留载荷及导入设置。旧共用图片在新版分离时，仅为已有材质补齐各自必需的图片绑定，保留其他消费者仍需的旧文件；尺寸变化按当前原始像素及采样参数检查 Unity 导入和实际 GPU 渲染。

## 完整还原部分

邀请文本读取不以官方来源版本决定加载。安全区域恢复官方的矩形尺寸变化触发，窗口挂接完成后会重新适配，避免列表沿用初始化尺寸而偏出视口；不修改官方布局参数。当前静音 Play Mode 已核对实际画面、模拟选择与取消选择、确认与关闭、列表增减及释放；完整邀请玩法和 Windows Player 仍未完成本项验证。

## 自定义实现

- 通用多人战斗队伍为本地主角加所选伙伴，不生成其他玩家；伙伴同步玩家等级与存档阶位，保留原候选资格、排序、人数和次数。剧情显式指定等级／阶位时沿剧情配置。
- 龙之国道路属性门达标后直接开放道路并记本次邀请，不启动战斗或额外发奖；助战使用与道路完成通过可去重回执保持一致。
- 伙伴通话固定 UTC+8，助战次数采用电脑本地时区 06:00 重置，见[刷新约定](../common/refresh-time.md)。
- 羁绊及旅行分别见[羁绊冒险](../travel-notes/bond-adventure.md)、[伙伴旅行](../travel-notes/partner-travel.md)，未确认的探索首领等入口不擅自扩展。

既有伙伴外观选择按[当前目录来源](../../assets/reference/battle-animation/current-partner-appearance-catalog-source-manifest.json)逐个对应实际原生实体预制体，核对根材质属性、目标渲染器、全部既有身体与附属部件路径、启用状态、骨骼、图集和低清加载器。材质与相关资源须具有完整当前输出凭据；保留历史 NPC／实体适配编号、目录顺序与资源身份，不扩展未接入伙伴。
