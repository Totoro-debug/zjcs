# 主线任务进度

[总索引](../README.md)

状态：未完成

## 功能简介

维护主线、委托、日常／每周和活动任务进度。

主线地图内的方向提示、追踪与取消，以及怪物任务的自动战斗确认与循环，共用[追踪、寻路与托管](tracking-navigation.md)。任务交付与领取仍由各自任务模块处理。

既有主线界面使用[当前任务配置与文案](../../assets/reference/current-home-mainline-task-ui-configuration-source-manifest.json)，完整读取已支持任务及奖励物品的原生字段、共用任务设置和既有中文键，保持任务集合、顺序及与本地结算目录的字段兼容；配置和校验值同步维护，不生成任务实例。

既有主线任务与好感等级结算目录按[当前官方来源](../../assets/reference/current-mainline-task-data-source-manifest.json)绑定，保留原有数据格式及任务身份；主城界面的目录哈希按[绑定凭据](../../assets/reference/current-home-mainline-task-transaction-binding-source-manifest.json)同步。

委托的[定义／规则原文](../../assets/reference/home-delegate-task-data-source-manifest.json)、资格与[材料来源](../../assets/reference/home-delegate-task-sources-source-manifest.json)、每日刷新、实例奖励快照及共用存档刷新事务已完成；奖励与随机状态随实例同笔提交，已核实升级后不重抽、冷读恢复与写入失败重试。实例进度读取、排序与奖励预览已接入，库存就绪不代替交付进度。[原生分页](../../assets/reference/home-task-panel-runtime-source-manifest.json)、[循环列表](../../assets/reference/home-task-list-runtime-source-manifest.json)、[共用任务行](../../assets/reference/home-task-row-runtime-source-manifest.json)、[分类／好感度控件](../../assets/reference/home-task-widgets-runtime-source-manifest.json)、[委托行](../../assets/reference/home-delegate-task-row-runtime-source-manifest.json)及[委托列表](../../assets/reference/home-delegate-task-list-runtime-source-manifest.json)已迁移并通过播放模式交互检查；[存档到原生任务模型](../../assets/reference/home-delegate-task-player-source-manifest.json)已验证同类实例独立恢复，以及提交后刷新时的增删改事件。当前入口仍为占位实现，正式入口、导航、进度累计、实际交付和领取尚未完成。

委托的[原始描述与条件文字读取](../../assets/reference/home-delegate-task-descriptions-source-manifest.json)已完成，并通过隔离真实存档的原生显示及冷读恢复检查。列表和详情共用实例模型：材料数量按实际库存封顶显示，是否交付仍读取各实例保存的进度；怪物数量按保存进度封顶显示，不改写原始计数。读取文字不生成奖励、不写存档，实际交付与领奖仍待完成。

实例奖励读取复用原始 `GetTotalReward` 的同物品累加规则，普通图标按原始筛选排除已保存的概率奖励，详情保留完整奖励；不以当前等级的规则预览替代实例保存值。重复任务各自读取奖励，返回独立只读数量快照。列表和详情的奖励排序、数量显示、关闭／重开及冷读恢复已通过隔离真实存档运行检查，正式入口和实际结算仍待接入。

目标材料和奖励物品的[当前来源目录](../../assets/reference/home-delegate-task-item-assets-source-manifest.json)与[共用原生图标池](../../assets/reference/home-task-item-runtime-source-manifest.json)已接入，按原始配置选择默认／通用物品碎片预制件，并保留原始精灵、品质背景、附加标记和字体。各物品已通过实际渲染、指针分派、对象池复用和释放检查；碎片数量变化刷新原始进度与合成提示，原有主线图标同步回归。图标点击的物品详情端口仍受控，完整原生物品详情与来源导航不据此标记完成。

奖励附件的语言分组和既有概率文案采用[当前配置来源](../../assets/reference/current-home-task-attachment-language-source-manifest.json)，完整保留原生配置字段及语言分组顺序，不扩展未使用附件。

任务导航采用[当前入口配置](../../assets/reference/current-home-task-map-entry-configuration-source-manifest.json)，保留已接入地图、表记录及字段选择，入口列表和周期交互映射读取对应地图的当前原始数据。任务目标区域和战力颜色采用[当前区域配置](../../assets/reference/current-home-task-map-configuration-source-manifest.json)，保留既有区域、阶位范围和完整原生颜色配置；两份配置与各自校验值同步维护。

[完整任务窗口与资源](../../assets/reference/home-task-window-native-source-manifest.json)已按固定来源恢复原生层级、分页和任务行引用、动态特效、字体材质及界面原文，并通过 Unity 导入、组件与对象身份核验。任务功能仍需接入真实任务数据和存档事务后运行验证。

完整窗口的[共用宿主](../../assets/reference/home-delegate-task-detail-runtime-source-manifest.json)已完成原生分页、空记录状态、委托次数／卷轴顶栏、嵌套规则弹窗和返回按钮的运行检查；循环列表通过窗口所属工厂，在激活任务行前注入各分页的服务。活动挂槽按原行为预加载特效，分页点击使用原始音效；窗口关闭后释放顶栏绑定、资源句柄和事件订阅，重复打开不累积状态。此处使用受控空记录，正式入口、真实任务行的操作、存档事务和 Windows Player 验证仍未完成，不据此标记任务功能完成。

委托行的[原始图片与地图来源查询](../../assets/reference/home-delegate-task-row-assets-source-manifest.json)已接入，发布者身份、头像、怪物图标和地图背景均读取固定来源；怪物来源按原始地图 ID 倒序查找，并读取实际区域可见性。隔离真实存档的怪物实例已通过完整原生列表的标题／进度显示、未结识发布者、详情打开／返回、重复打开、资源释放及冷读恢复检查。动态任务行保留所属窗口的语言服务和原始字体，星神材质使用匹配的字形图集。导航请求和结算仍使用受控验证端口，正式地图导航、交付领奖及 Windows Player 验证未完成。

完整任务窗口所需的[活动挂槽与飞星计数表现](../../assets/reference/home-task-activity-runtime-source-manifest.json)已按固定来源迁移并通过 Unity 导入与编译；视图读取实际活动记录，不生成活动、分数或奖励。实际活动记录与来源导航仍待接入核验。

[称号任务列表与任务行](../../assets/reference/home-task-honor-runtime-source-manifest.json)已迁移并通过 Unity 导入与编译，保留原排序、左右锚点、状态、期限／进度显示及详情／领取请求，并复用原生称号表现；实际任务数据与目标窗口仍待接入，不补造称号任务。

[委托完成费用控件](../../assets/reference/home-task-cost-runtime-source-manifest.json)已按固定来源迁移并通过 Unity 导入与编译，保留免费次数、委托卷轴足够／不足三个分支及库存事件生命周期，费用显示复用原生通用控件。实际每日次数、库存及提交事务仍由任务宿主接入，不能据此标记委托功能完成。

[委托详情控制器](../../assets/reference/home-delegate-task-detail-runtime-source-manifest.json)及[原生层级与静态资源](../../assets/reference/home-delegate-task-detail-native-source-manifest.json)已按固定来源迁移，并通过 Unity 导入、对象身份和组件引用核验，保留状态判定顺序、好感度预览、奖励展示及提交成功后关闭的回调，复用正式任务目标和同伴好感度控件。

详情窗口的共用弹窗接入与未结识发布者分支交互已完成 Unity 运行验证，包含五种原生状态、按钮点击、成功回调后关闭、遮罩返回与重复打开。NPC 模型复用正式同伴的加载、原始缩放和初始动画实现，先保留资源句柄再实例化；背景图资源限定在所属窗口，关闭后释放模型、图标、资源句柄及事件订阅。上述状态与请求使用受控测试数据，真实任务交付、好感结算、正式入口及 Windows Player 验证仍未完成，不能据此标记委托功能完成。

## 委托任务规则原文

固定来源的 `CommissionTaskRule` 标题为“委托任务规则”，正文按原顺序保留：

1. 每日{DailyResetTime}{TimeZone}刷新10个委托任务.
2. 每日可以完成4个委托任务，使用委托卷轴可以额外进行提交。
3. 与同伴完成结识后，可以接收到该同伴发布的委托任务。
4. 完成同伴发布的委托任务，可以获得对应奖励，并提升该同伴的好感度。
5. 刷新委托任务时，有概率刷新出重金悬赏，完成后可以获得更多奖励。
6. 未结识同伴也有概率发布重金悬赏。

规则标题、正文和时间参数由原始语言表与国服区域设置驱动；[原生规则弹窗](../../assets/reference/home-task-rule-native-source-manifest.json)已接入共用窗口服务，并通过播放模式的显示、遮罩关闭、重复打开和返回宿主交互检查。时间显示采用[共用刷新约定](../common/refresh-time.md)。正式任务入口与 Windows Player 验证仍待完成。

## 自定义实现

- 只接受本地明确支持的官方条件，不将未知条件判为满足。委托按原组权重抽组，再从满足条件的组内等概率取任务；重要委托占普通名额，不启用未确认保底。
- 任务、刷新、随机、奖励和领取同笔保存；已移除的真人玩法不生成可领目标。
- 委托在刷新生成任务实例时，按当时角色等级与阶位生成并保存实际奖励；之后升级、重开窗口和读取存档不重算、不重抽。奖励、实例与随机状态随刷新同笔提交，领取只使用实例保存的奖励，不以规则预览替代。
- 委托跨日时替换未完成旧任务，只保留当天刷新的 10 个；这是用户确认的单机方案，不能从原文推定旧任务累积。
- 长期玩法永久累计，活动与新纪录从首次打开对应活动建立起点，不补造历史；签到只在实际领取时每日记一次，同日多个主题不重复，登录不计数。
- 小游戏保留真实个人参与和分数任务，停用对手和名次目标；分类统计不同活动，完整提交才计参与，退出、重复或保存失败不计。
- 三消和拼图只推进已接取实例，不追补接取前行为；具体整局及练习规则见[活动小游戏](../settings/activity-minigames.md)。
