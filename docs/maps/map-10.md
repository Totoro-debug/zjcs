# 地图10：初始岛

[地图索引](README.md) · [总索引](../README.md)

状态：未完成

入岛初始化失败时，共用小地图清理允许原生 HUD 尚未创建，避免清理异常覆盖原始失败原因。隔离游玩入口保留首个错误文本与堆栈后退出；区域操作及存档恢复仍须分别通过完整流程验证。

本图运行目录、战斗、剧情空间与对白立绘按当前载荷的地图身份、结构和对象引用校验；来源认证与运行时加载边界遵循[资源管理约定](../asset-management.md)。

离线小地图恢复同样按剧情载荷的地图身份及逻辑标签结构读取，不从地图配置传入或比较来源版本；来源版本保留在数据及来源凭据中。

共用地图迁移及活动保存规则见[世界地图](world-map.md)，开放范围见[离线政策](../common/offline-access.md)。

区域地表与等级、推荐战力、探寻标签按[当前原生来源](../../assets/reference/official-map/current-island-ground-source-manifest.json)绑定，复用共用原生地表及区域标签模块。保留官方格子、变换、材质、水体、灯光、粒子和完整骨骼动画，地表动画使用原生 Spine SDK；区域配置与既有玩法所用的完整区域条目核对一致。区域交互及逐条剧情仍须分别完成迁移与游玩验证。

既有宝箱网格复用[当前官方共享资源](../../assets/reference/official-map/current-map10-shared-chest-geometry-source-manifest.json)，保持原有网格格式、贴图引用和资源身份。 既有建筑、NPC 与怪物等放置实体网格和所用贴图按[当前原生来源](../../assets/reference/official-map/current-map10-map11-placed-geometry-source-manifest.json)绑定。

背景音乐与岛内对白按[当前原生音频来源](../../assets/reference/official-map/map10-native-audio-source-manifest.json)接入正式地图共用的 Windows Wwise 引擎及原始音乐栈，保留官方音频包中的事件、淡入淡出、总线、DSP、RTPC 与媒体。对白切换先执行原始停止事件，地图退出释放所属播放句柄；战斗使用同一音乐栈。既有解码素材按[当前音频来源](../../assets/reference/official-map/current-map10-audio-source-manifest.json)保留；演出音效的原生事件与依赖已提取，NPC／Playable 的实际时序绑定仍须继续接入并验证。

地图主界面与对白窗口使用[当前原生界面来源](../../assets/reference/official-map/current-map10-native-ui-source-manifest.json)恢复的层级、精灵及组件绑定，复用正式地图的共用导入器与 HUD 模块。剧情空间查询读取[当前原生实体标签、注册键与空间设置](../../assets/reference/official-map/current-map10-story-spatial-source-manifest.json)，遮罩提示文本复用[初始剧情约定](../character/character-creation.md)。完整控件服务、剧情窗口等待与逐条剧情游玩仍须继续联合验证。

岛内剧情及配套引导的原始图、对白、选项、固定奖励和客户端导出的服务端节点记录按[当前剧情来源](../../assets/reference/official-map/current-map10-story-source-manifest.json)核对。岛内运行目录、人物身份、名称及完整表情布局按[当前运行目录来源](../../assets/reference/official-map/current-map10-story-catalog-source-manifest.json)绑定，共用正式地图调度器与原生 Wwise 对白事件。来源数据与运行适配分开保存；取得完整输入不代表各条剧情的触发、引导与演出已经完成。`ChickChat2` 的原始对白节点 27（对白 0）在当前对白表中没有对应记录。已确认的单机处理：该空对白节点直接继续原始后续节点，保留原图，不补写对白或单独记录剧情完成；其他缺失对白仍报错。

`FirstEnterMap` 在家园场景触发并引导进入地图，所属引导负责自己的完成记录；初始岛入口不重播或代为完成它。岛内首战按 `FirstBattle` 的地图 10、区域 0 条件衔接，完整运行图与入口边界见[当前运行数据来源](../../assets/reference/official-map/current-island-story-runtime-source-manifest.json)。

首战入口启动当前 `FirstBattle` 剧情图，按原始 `CanStart` 输入判断是否运行；首组对话后的状态提前写入也由原始节点执行。旧自动移动和阶段 1001 的手写后置对话分支已移除。运行中的剧情负责自己的入战与准备引导，入战前不插入额外助战选择弹窗；开战按钮接入[共用战斗界面](../combat/battle-execution.md)的原始剧情注册。战斗结果等待复用[当前官方节点来源](../../assets/reference/official-map/story-battle-result-wait-source-manifest.json)核实的公共适配器，在实际战斗销毁后衔接战后对白，再引导点击区域 0 的探寻点；只有原始结束节点记录完成次数。弹窗等待、完整 NPC 演出和战斗场景表现仍须继续还原。

混沌使魔的地图交互按当前官方 5002／5006 实体视图条件和节点图执行：初遇对话结束后不追加来源中不存在的第二场战斗，实体的普通点击按原条件进入关卡；剧情图中的跳过阶段操作直接启动真实关卡，胜利后再满足“混沌怪物_初始二”后续剧情条件。隔离运行已验证原始对白、NPC、实际战斗及战败出口；当前验证角色缺少官方升阶材料，胜利后续篇与冷启动胜利状态仍未验证。

`FirstBattle` 的运行图与对白随[当前运行目录](../../assets/reference/official-map/current-map10-story-catalog-source-manifest.json)加载；原先单独接入首战的[来源凭据](../../assets/reference/official-map/current-island-story-runtime-source-manifest.json)保留供历史核对。完整节点参数、端口连接、剧情表记录、对白顺序及角色身份沿同一调度器执行，数据接入不代表整岛弹窗等待、NPC 演出和逐条剧情已经完成还原。

非提示弹窗等待按[当前等待来源](../../assets/reference/official-map/story-window-waits-source-manifest.json)保留原始异步帧阶段、遮罩切换及取消清理；共用条件实现保留同步通知与显式退订。[当前窗口队列](../../assets/reference/official-map/current-window-queue-source-manifest.json)保留普通队列、通知优先队列、当前排队窗口身份、回调顺序与原始配置。初始岛的窗口类型、遮罩、关闭策略、动画引用、剧情注册及容器顺序按[原生窗口绑定来源](../../assets/reference/official-map/map10-native-window-bindings-source-manifest.json)恢复。

岛内对白和剧情图窗口入口复用应用级原生窗口管理器及地图容器；关闭后释放所属对白界面引用，重新打开由原始工厂创建。现有界面组件的关闭、状态和暂停调用转交同一原生窗口对象，全屏状态接入正式地图相机。功能菜单同样由原始工厂与容器管理，保留普通遮罩、点击遮罩关闭和缓存复用；关闭时清理所属视图引用，复用时重新绑定功能按钮。窗口等待读取实际原生队列和容器成员，区域交互等其余弹窗仍须统一接入并联合验证，不能以固定满足条件代替。

对白节点按[当前初始化来源](../../assets/reference/official-map/story-dialogue-initialization-source-manifest.json)在实际窗口打开后重置剧情遮罩，再等待对白输入。选项窗口每次初始化均在实际实例上清空原选项条目，保留原始选择阶段的显示顺序；销毁后重新创建沿同一初始化边界执行。

完整小地图使用同一原生窗口容器，打开时只隐藏地图 HUD，保留容器所在画布；缩放、图例筛选和已访问地图切换复用正式地图模块。窗口关闭或关闭全部窗口时恢复当前地图几何与 HUD，并释放所属相机和视图引用。小地图自身的按钮分别绑定所属操作，不能由通用入口规则重复绑定为打开小地图。

剧情主界面显隐使用原生 `WorldUIRoot` 指定的 `MainCanvasGroup`，保留强制显隐锁和各节点的隐藏引用；其他界面显隐独立调用原生位置的 `WorldPanel`。隐藏 HUD 不停用世界画布或弹窗容器。对白与选项按各自节点的隐藏配置持有和释放引用，结束或取消剧情时清理所属环境状态；场景根对象先销毁时，清理只释放引用，不再访问已销毁的画布与面板。这项共用接入不代表其余剧情整图已经完成游玩验证。

剧情页签与宅邸底栏查询按[当前查询来源](../../assets/reference/official-map/story-ui-queries-source-manifest.json)读取剧情注册对象的原生选中状态及共享底栏的实际显隐。查询不以可见性替代选中状态，未注册的页签不满足任一目标状态；条件输入保留原图连接。完整条件通知、跨场景调度及所属宅邸引导仍须继续接入与游玩验证。

地图实体模板、放置组件及剧情生成 NPC 的依赖按[当前实体规则来源](../../assets/reference/official-map/current-map10-entity-rules-source-manifest.json)独立恢复，运行时模板查询共用这份当前配置。剧情图的替换不再决定实体规则是否存在；完整人物演出与逐条剧情游玩仍须继续验证。

救助莓莓中的剧情专属实体按[当前移动与实体来源](../../assets/reference/official-map/current-island-story-movement-source-manifest.json)复用官方创建、启动、移动和移除处理器，挂载完整当前根预制体。寻路使用该实体的原始占地及共享地面，移动使用同一共享时钟；原生跑动演出在到达后停止并恢复参数、朝向，中断时回滚到起点并释放监听。地图放置实体及其他剧情人物的完整原生根接入仍须继续完成。

`ChickFly` 与 `ChickFly2` 分别按所属混沌怪物结束条件自动衔接，复用同一原生莓莓根。普通客户端实体与专属实体使用各自官方身份及创建、移除处理器；`ChickFly` 按当前迷雾可达范围寻路并播放原始跑动演出，`ChickFly2` 保留原图固定路径，不附加未配置演出。两段原始图均无对白；结束条件与存档编号的共用映射见[世界地图](world-map.md)。

已接入的绯乐周边创建节点按[当前站位与退场来源](../../assets/reference/official-map/current-island-story-spawning-source-manifest.json)使用原始地面候选、临时实体排除、朝向搜索和回退顺序，加载完整当前根对象及原生显示。出场、退场使用原始注册演出，退场等待官方移除完成回调并按原顺序卸载；演出声音绑定同一地图的原生 Windows 音频入口。绯乐与莓莓分别持有所属外观目录，所属地图在两者实际请求均释放后归还共用材质管理器。其他剧情人物与尚未接入的创建形式仍须继续迁移。

初始岛没有解谜终端、推箱或重叠检测实体，剧情目录省略的解谜规则按空集合加载；区域解锁、藤蔓阻挡和剧情实体状态仍由各自的原始配置处理，不以空解谜集合跳过这些条件。

`PromotedZB` 与 `UnlockMonument` 的自动触发链复用[当前进入区域条件](../../assets/reference/official-map/story-region-entry-source-manifest.json)，按原顺序核对地图、上次位置、任意区域、移动、目标区域及公开／私人状态。入图注册重置移动标记；同区移动不算再次进入，位置保存失败时同步回滚条件状态。该条件接入不代表两条剧情的完整演出和后续玩法已经完成。

相关引导的血量、装备数量和技能数量条件按[当前人物条件来源](../../assets/reference/official-map/island-player-conditions-source-manifest.json)读取同一人物状态。装备数量只计已穿戴的非零物品身份；技能数量取各方案中指定类型已装备数量的最大值，不读取背包持有总数。血量比较保留官方浮点比较，原始零数量阈值不被抬高。

地图装备穿戴引导的[当前执行顺序](../../assets/reference/official-map/story-equipment-wear-guide-source-manifest.json)已独立迁移：逐个检查原配置装备位、空槽及可穿戴物品，等待真实列表、首件物品、比较窗及关闭通知，结束或取消时释放监听、滚动限制与遮罩。原生 `PlayerDetailInfoPanel` 与宅邸 `CharacterPanel` 是不同窗口；地图详情窗口、原遮罩配置及该执行模块尚待联合接入，`EmptySlotWearEquip` 仍未完成。

地图技能换位引导的[当前拖动条件与回调顺序](../../assets/reference/official-map/story-skill-drag-guide-source-manifest.json)按原空内容／无可交换双槽分支处理，只在正式换位成功事件后继续；拖动开始停止提示，换位失败重播提示。该执行模块与当前 `CharacterSkillPanel` 的原生拖动提示、地图技能窗口尚待接线，`EmptySlotWearSkill` 仍未完成。

首战后的自动剧情沿[当前共享调度接入](../../assets/reference/official-map/island-story-dispatch-source-manifest.json)检查原图入口、次数和等待条件；优先级相同时保留配置顺序。界面条件查询实际注册对象及其自身激活状态，装备与技能条件复用各自公共服务；家园专属操作仍由家园场景承接，不因条件接通而视为完整引导已经完成。

`ClickFangBei` 与 `UnlockMonument` 的物件状态条件按[当前标签解析来源](../../assets/reference/official-map/story-entity-state-condition-source-manifest.json)核对标签所属地图与当前实体，再读取共用关卡状态存档。无效标签或旧实体 ID 保留官方地图零的行为，不回退匹配当前地图中的同号实体。完整剧情演出与事件调度仍须联合验证。

治愈引导中的地图前台等待按[当前节点来源](../../assets/reference/official-map/story-map-front-wait-source-manifest.json)保留遮罩重置、输入阻断、地图前台与加载结束的联合条件及十秒游戏时间超时，不额外等待一帧。本地入口没有独立加载动画，加载结束读取共享世界与原生镜头的实际就绪状态；治愈窗口及完整引导仍须联合验证。

首战入战及移动等待按[当前等待节点来源](../../assets/reference/official-map/story-state-waits-source-manifest.json)接入共用等待模块；入战读取正式战斗控制器的初始化状态，移动读取共用导航的实际移动状态。其他动作类型须接入原始动作代理后使用，不默认满足条件。

地图位置点击按[当前点击节点来源](../../assets/reference/official-map/story-map-click-source-manifest.json)使用原生矩形遮罩及临时定位对象，等待共用导航成功接受移动后继续，不自动代点或等待到达；完成与取消均解除订阅并释放定位对象。首战由剧情图进入该点击节点，再按原始移动等待节点衔接下一组对白。

最近实体查询按[当前查询节点来源](../../assets/reference/official-map/story-nearest-entity-source-manifest.json)读取共用原始容器中已挂载显示对象的关卡类型、网格位置和区域，按曼哈顿距离选择，同距离保留容器顺序。原始节点没有使用 `EntityRegionStatus` 字段筛选，不额外增加该限制。

实体点击按[当前实体点击节点来源](../../assets/reference/official-map/story-entity-click-source-manifest.json)聚焦实际显示对象，以原始网格占地和节点偏移／缩放打开原生遮罩，等待导航的实体点击成功通知。需要检查交互范围时调用引导目标的原始关卡组件；仅走入范围不会继续剧情。原始回调不校验通知中的被点击实体身份；成功后转为不可见遮罩，结束或取消释放监听和临时对象。

镜头目标计算按[当前镜头节点来源](../../assets/reference/official-map/story-world-camera-motion-source-manifest.json)保留原始曲线键、切线、权重、沿移动方向旋转的路径和绝对／相对视野公式。原生预制体、控制器和 Cinemachine 复用[共用镜头模块](world-map.md)。正式入口挂载完整镜头，等待同一地图的原始玩家与显示对象就绪后启动剧情，离场释放本次镜头并恢复入口原相机与监听器。剧情整图及原生界面的完整迁移仍未完成。

剧情镜头按[当前环境来源](../../assets/reference/official-map/story-camera-environment-source-manifest.json)保留节点引用、强制进入／退出和重置规则；输入阻断仅释放本次持有的请求。救小鸡的镜头揭雾节点保留目标格截断、曲线、等待与云层揭开顺序，解锁结果进入共用格子可见性存档。其他剧情环境与完整调度顺序仍待迁移。

拖镜头引导按[当前代码来源](../../assets/reference/official-map/story-camera-drag-runtime-source-manifest.json)和[原生面板来源](../../assets/reference/official-map/story-camera-drag-assets-source-manifest.json)显示官方手势提示，按首战实际完成次数自然触发，等待实际拖动结束后检查原始屏幕距离阈值。方向只决定提示起止点，不增加方向限制；未达到距离时恢复提示，结束或取消时关闭面板并解除本次监听及输入阻断，完成次数仍由剧情原始结束节点记录。

人物视图复用正式地图的挂载模块，其模型偏移、缩放和原生排序按[当前人物挂载来源](../../assets/reference/official-map/current-opening-island-player-view-source-manifest.json)与当前 3001 预制体核对；其他外观与视图组件继续维护各自来源。

初始岛原始导航与生成器均选择 3001 号玩家模板，地图角色状态与生命周期复用[共用角色模块](world-map.md)。完整玩家层级、图标、外观、原生扩展及正式入口的联合接入仍待完成。

玩家的 `22021_slide_playable`、`22021_run_playable`、`22021_die_playable` 和 `player_enter_playable` 已按官方 CAB 和当前资源转换结果恢复，资源身份及引用见[玩家演出来源](../../assets/reference/official-map/current-island-player-playables-source-manifest.json)。完整 3001 层级复用[共用角色原生预制体](world-map.md)，所属地图的服务、状态及正式入口仍须联合接入。

主角登场按[当前完整处理器来源](../../assets/reference/official-map/current-character-appear-handler-source-manifest.json)保留自身身份与共享阻止器判断、每次初始化只播放一次的标记、加载画面结束前隐藏及原始帧阶段等待；恢复显示时不派发淡入淡出事件，并将同一角色传给原生演出。不可见或卸载时取消等待并释放令牌，取消不会清除已播放标记。加载状态和完整玩家层级仍须由所属场景接入。

玩家装备代理及部件按[当前完整类来源](../../assets/reference/official-map/current-map-character-equipment-source-manifest.json)迁移，保留原始字段、生命周期、装备槽遍历、同一物品部件保留、图标路径、资源句柄与网格合并顺序。[装备数据绑定](../../assets/reference/official-map/current-map-equipment-bindings-source-manifest.json)读取原实体的共享装备组件及物品，复用当前官方完整装备表、原始解析器和穿戴判断。资源服务及正式玩家装配仍须接入。

武器跟随与骨骼淡入淡出按[当前完整类来源](../../assets/reference/official-map/current-map-player-weapon-views-source-manifest.json)保留原始位移端点、时长、方向动画、骨骼翻转、透明度与监听释放，复用经当前源码核对的共用武器及动画播放实现。场景武器绑定真实 Spine 骨骼、皮肤与动画轨道，位移翻转作用于原骨骼组件；贴图复用原始按需加载器与共用资源绑定。完整 3001 玩家骨骼及入口的联合接入仍待完成。图标、气泡及地图视图管理器须迁移完整原始实现后才能注册到 3001，不以空组件占位。

悬浮位移使用[当前完整视图来源](../../assets/reference/official-map/current-map-uniform-float-source-manifest.json)，通过原生驱动器查找托管视图，保持原始插值、宠物身份判断及卸载恢复顺序；实体结束状态读取同一共享角色。实际宠物管理器、通知服务与完整玩家层级仍须联合接入。

玩家点击与拦截复用[当前输入来源](../../assets/reference/official-map/current-world-player-input-source-manifest.json)核实的公共实现，读取同一共享角色身份和当前战斗。原生图标、详情服务与地图分发的联合接入仍须完成。

其他角色图标复用[当前完整类来源](../../assets/reference/official-map/current-player-icon-other-source-manifest.json)恢复的共用实现，保留战斗方案引用、详情请求与回调参数、九秒游戏时间刷新、关系监听及取消后的原始回调行为。总图标与自身图标按[当前完整类来源](../../assets/reference/official-map/current-player-icon-self-source-manifest.json)共用自身／他人分支、方案转交与重置逻辑；自身详情在打开窗口前构造资料并固定技能组和方案索引，场景字段仍在回调时读取。显式方案详情、玩家目标构造、状态组件及完整原生界面的联合接入仍待完成。

图标状态与精灵血条按[当前状态组件来源](../../assets/reference/official-map/current-player-icon-status-source-manifest.json)保留原始显隐、在线标记、状态转交、协程及订阅释放行为，复用已核对的共用友情控件。生命值直接读取原始共享状态对象及其时间管理器，不另建恢复公式；状态订阅服务及完整玩家层级仍待联合接入。

地图血条效果按[当前完整类来源](../../assets/reference/official-map/current-map-hp-slider-effect-source-manifest.json)复用经当前源码完整比对的战斗血条基类，保留地图前台与加载遮罩等待、连续更新取消、回血跟随及显隐动画参数顺序。自身生命值订阅按[当前完整类来源](../../assets/reference/official-map/current-map-player-hp-subscription-source-manifest.json)复用共用玩家界面初始化与启停生命周期，保留显式血量初始化及事件更新。

低生命值显隐按[当前完整类来源](../../assets/reference/official-map/current-map-player-low-hp-source-manifest.json)复用共用地图角色初始化，直接读取原始共享角色身份，保留自身身份筛选、生命值订阅、严格小于官方阈值及原始状态切换顺序。实际地图／加载状态与玩家服务、完整 3001 层级仍须联合接入。

玩家气泡的[公共基类与优先级控制器](../../assets/reference/official-map/current-player-bubble-core-source-manifest.json)保留原始抢占、排队、暂停和停止回调顺序，包括重复入队行为；池回调复用共用界面资源池接口。[世界到 UI 跟随模块](../../assets/reference/official-map/current-world-to-ui-followers-source-manifest.json)保留原始投影、画布缩放、视口裁剪、同目标附件合用及交换索引回收，复用已按当前源码完整比对的共用资源池基类。

状态气泡按[当前完整类来源](../../assets/reference/official-map/current-player-bubble-behaviour-source-manifest.json)保留显示／隐藏动画、触发与持久状态分支、游戏时间协程、资源缓存及释放顺序，读取同一原始共享状态对象。动画序列复用经当前源码完整比对的公共控制器，并绑定真实 Spine 轨道；[原生气泡资源](../../assets/reference/official-map/current-player-bubble-behaviour-assets-source-manifest.json)保留原始层级、状态图及依赖，显隐动画的空根路径按官方旧式片段字段恢复。食物图标复用当前烹饪目录的 123 个成品条目和原始 Sprite 渲染键，完整演出保留两段游戏时间延时、换图缓存、暂停及中断清理。[气泡管理器与公共分类型对象池](../../assets/reference/official-map/current-player-bubble-manager-source-manifest.json)保留原始单例归属、按键延迟建池、借还回调及释放顺序。

[状态处理器](../../assets/reference/official-map/current-player-bubble-handlers-source-manifest.json)保留场景／机器人／回放门控、先增后删的状态差分、监听列表及频道过滤，复用原始触发与频道配置解析器。本地订阅读取同一共享玩家字典，首次回调由宿主排程，后续接原始新增／移除事件；机器人状态、频道成员查询和同频道判断均调用共享对象。聊天处理器、场景端口及完整玩家层级仍须联合接入。

聊天提示的[公共动画生命周期](../../assets/reference/official-map/current-ui-tips-source-manifest.json)保留原始动画速度选择、完成协程、关闭回调及附着偏移，停用时清除关闭回调；已激活且播放结束的提示不会因再次 `Show` 自动重播。原生 `ChatMsgTip` 动画保持其 `Content` 显隐曲线，附着组件复用经当前源码完整核对的公共实现。

聊天[表情组件](../../assets/reference/official-map/current-chat-emoji-source-manifest.json)保留原始初始化、重新初始化、锁定遮罩、语言布局及停用清理。四种渲染器使用[原生资源绑定](../../assets/reference/official-map/current-chat-emoji-assets-source-manifest.json)，中文复用正式字体服务，TMP 精灵由场景资源加载器接入；未解析的联动地址保留在来源清单中，开放范围遵循共用离线约定。

聊天提示与玩家聊天气泡按[完整类来源](../../assets/reference/official-map/current-chat-tips-source-manifest.json)读取同一共享消息，保留四种内容策略、系统规则分支、文字／表情显隐、跟随偏移、完成回调及暂停／停止顺序；[原生层级](../../assets/reference/official-map/current-chat-tip-assets-source-manifest.json)保留背景、文字、表情插槽、链接监听和动画。具体链接与系统详情业务由场景端口承担并遵守离线范围。公共文本刷新保留原始安全回调的去重和快照派发。

原始[地图聊天处理器](../../assets/reference/official-map/current-player-bubble-chat-handlers-source-manifest.json)保留发送者、频道、机器人、格子距离与系统规则的筛选顺序，通过同一共享玩家的接收回调驱动提示；场景停用、提示完成和实体移除沿用原始停止、回收与退订顺序。主角控制器及共享格子由所属场景提供，完整玩家挂载仍待接入。

NPC 登场、退场演出按[当前原生演出来源](../../assets/reference/official-map/current-island-npc-playables-source-manifest.json)读取官方注册表，保留对应预制体、粒子、材质和声音事件，复用经当前代码核对的公共演出类。退场按[当前删除处理器来源](../../assets/reference/official-map/current-story-npc-removal-source-manifest.json)并行等待各实体的演出停止，保留超时及跳过时直接删除的分支。原始 NPC 视图、容器与正式剧情调度的完整接入仍待完成。

莓莓跑动使用[当前原生跑动序列](../../assets/reference/official-map/map10-chick-run-playable-source-manifest.json)的完整层级、定时引用和来源绑定，保留无限持续及停止时恢复原有 `run` 参数的配置；播放与回收复用公共原生 Playable 管理器。该序列仍须接入原图移动节点，整段救助的完整原生演出仍待联合验证。

莓莓的[当前原生根与视图](../../assets/reference/official-map/current-island-chick-views-source-manifest.json)直接内嵌显示层级，保留原始组件、管理视图、完整骨骼动画及外观依赖。[模型绑定](../../assets/reference/official-map/current-island-chick-model-source-manifest.json)引用该根中的真实显示子对象，沿绯乐的公共原生实例化入口挂载 `Model`，替换既有静态网格和逐帧展示。淡变保留原始绑定与共用状态机，公共颜色边界支持原生骨骼；完整根服务与剧情移动仍须继续接入。

绯乐根对象与完整视图按[当前原生来源](../../assets/reference/official-map/current-island-npc-views-source-manifest.json)保留层级、组件、状态配置和资源依赖，模型复用正式 NPC 的完整动画载荷及公共外观加载模块。实体生命周期与显示加载使用[共用平台绑定](world-map.md)。[气泡控制器](../../assets/reference/official-map/current-npc-bubble-tips-source-manifest.json)保留原始队列、打字、循环与停止分支，所属地图须注入实际台词及语言服务。

首战绯乐按[当前模型绑定](../../assets/reference/official-map/current-island-npc-model-source-manifest.json)挂载原生 `Model` 子树，保留阴影、骨骼、外观与动画控制器，替换旧静态预览网格和逐帧 Spine 载荷。该模型接入不代表完整原生 NPC 根对象、视图驱动与剧情调度已经接入。

初始岛[当前原生地图根](../../assets/reference/official-map/current-island-map-root-source-manifest.json)按容器配置与实体索引选择，保留地图、地面、区域、可见性、点击层与云层层级，以及角色扩展中的灯光和提示图依赖，复用公共根视图。正式入口的完整共享实体、玩家视图与剧情调度仍待接入；根对象与 NPC 的独立运行不代表整岛流程完成。

`DefeatStoneStatue` 的播放器操作节点按[当前节点来源](../../assets/reference/official-map/story-entity-playable-operation-source-manifest.json)读取原始实体列表及动态输入端口，调用共用关卡演出处理器；刷新严格先停止再启动，保留列表顺序和重复引用。实体实际显示对象须挂载原生视图驱动及播放器，不能以节点直接跳过代替；守护者完整显示及整条剧情仍待联合验证。

## 自定义实现

公共状态及单机规则见[世界地图](world-map.md)。缺少可移植官方 shader 时按原纹理与材质参数恢复 Windows 表现，须实际核验，不将近似效果视为官方完全还原。

## 地图专属采集物

按本地图实际采集产物记录；分类及区域记录范围见[字段口径](mainline.md#字段口径)。

| 类别 | 采集物 |
| --- | --- |
| 粮食 | 青禾 |
| 突破材料 | 无（本图未配置对应采集点） |

青禾按官方实体名称记录；当前官方采集奖励条件未匹配初始岛。已确认的单机特例：初始岛青禾使用森之国青禾奖励规则，产出青禾（8101），复用[地图公共采集模块](common-modules.md#采集物)。

## 区域详情

字段、完成口径及来源见[主线分章详情](mainline.md#字段口径)；本章单机差异见本页约定及[地图公共规则](world-map.md)。

### 区域 0：初始岛一

- 区域 ID：`10:0`。
- 区域等级：1 级（无位阶；SubRank=1）。
- 解锁条件：无额外个人区域条件。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：粮食（青禾）。
- 区域类型：Main（主线）。
- 区域名称：初始岛一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：是（本栏八项公共地图功能；区域内逐条剧情单独记录）。
- 实现要点：所属地块 Areas=[0]。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 1：初始岛二

- 区域 ID：`10:1`。
- 区域等级：3 级（无位阶；SubRank=1）。
- 解锁条件：条件 `1201`：初始岛一（10:0）探索度 ≥ 100%。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：初始岛二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：是（本栏八项公共地图功能；区域内逐条剧情单独记录）。
- 实现要点：所属地块 Areas=[1]。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 2：初始岛三

- 区域 ID：`10:2`。
- 区域等级：5 级（无位阶；SubRank=1）。
- 解锁条件：条件 `1202`：初始岛二（10:1）探索度 ≥ 100%。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：粮食（青禾）。
- 区域类型：Main（主线）。
- 区域名称：初始岛三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：是（本栏八项公共地图功能；区域内逐条剧情单独记录）。
- 实现要点：所属地块 Areas=[2]。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 3：初始岛四

- 区域 ID：`10:3`。
- 区域等级：7 级（无位阶；SubRank=1）。
- 解锁条件：条件 `1203`：初始岛三（10:2）探索度 ≥ 100%。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：粮食（青禾）。
- 区域类型：Main（主线）。
- 区域名称：初始岛四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：是（本栏八项公共地图功能；区域内逐条剧情单独记录）。
- 实现要点：所属地块 Areas=[3]。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 4：初始岛五

- 区域 ID：`10:4`。
- 区域等级：10 级（无位阶；SubRank=1）。
- 解锁条件：条件 `1204`：初始岛四（10:3）探索度 ≥ 100%。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：初始岛五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：是（本栏八项公共地图功能；区域内逐条剧情单独记录）。
- 实现要点：所属地块 Areas=[4,5]。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

## 主线剧情详情

### Map10Story/BasicGuide


进入初始岛之前的开场、捏脸命名、家园苏醒、修复、武器与战技准备及出发引导，统一归[初始剧情、角色创建与初始岛入口](../character/character-creation.md)。本页从进入初始岛后的 `FirstBattle` 开始管理岛内剧情。

#### FirstBattle

- 剧情 ID：`FirstBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstBattle",Status=2))；条件链：#14 PlayerOnMapCondition(MapClassId=10,RegionId=0,mAllowMetSplashHiding=0) → #26 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是。完整原图已通过首次进入、对话、地图引导点击、实际战斗结算、返回对话与冷启动恢复。
- 实现要点：原顺序 Order=6；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitEnterGameNode`、`WaitGameResultNode`。

#### DragCameraGuide

- 剧情 ID：`DragCameraGuide`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="DragCameraGuide",Status=2))；条件链：#14 PlayerOnMapCondition(MapClassId=10,RegionId=0,mAllowMetSplashHiding=0) → #42 StoryCount{"StoryKey":"FirstBattle","Count":1,"Op":">="} → #26 AllNoTipWinClosedCondition() → #47 StoryCount{"StoryKey":"WorldDieConfirm","Count":0,"Op":"<="} → #48 WaitNotInBattleCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是。首战结束后按原条件自动触发，原生拖动引导接受实际镜头拖动，完整对话、结束、取消释放及冷启动恢复均已接通。
- 实现要点：原顺序 Order=7；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitNotInBattleConditionNode`。

#### FirstGetTaskReward

- 剧情 ID：`FirstGetTaskReward`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstGetTaskReward",Status=2))；条件链：#7 PlayerOnMapCondition(MapClassId=10,RegionId=-1,mAllowMetSplashHiding=0) → #9 TaskStateCondition(ClassId=1000,State=1) → #10 NodeRegisterCondition(Key="TaskListItem.Itself",Register=1) → #12 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是。任务 1000 达到原完成条件后自动触发，原生任务栏实际领奖，完成次数及奖励随存档恢复。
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
- 是否完成：是。初始岛一达到原 75% 阈值后按条件触发，完整对白及原生追踪按钮建立地图目标；原注册生命周期、完成次数及存档恢复已接通。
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
- 是否完成：是（放置交互触发、完整原图对白与人物、揭雾、原生跑动及退场、冷启动恢复；前置战斗按所属剧情独立验证）。
- 实现要点：原顺序 Order=14；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### ChickYell

- 剧情 ID：`ChickYell`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是（原摆放交互、首次及重复分支、原生人物与对白选项、退场和存档恢复）。
- 实现要点：原顺序 Order=21；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickFly

- 剧情 ID：`ChickFly`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#58 MapLogicEntityEndByTag{Tag: "混沌怪物_初始三"} → #56 PlayerOnSceneCondition(SceneType=3) → #57 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（本条原图演出、自动触发和存档恢复已接入，前置怪物的完整玩法仍待区域连续验证）。
- 实现要点：原顺序 Order=22；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickYell2

- 剧情 ID：`ChickYell2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是（原摆放交互、首次及重复分支、原生人物与对白选项、退场和存档恢复）。
- 实现要点：原顺序 Order=23；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickFly2

- 剧情 ID：`ChickFly2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#58 MapLogicEntityEndByTag{Tag: "混沌怪物_初始四"} → #56 PlayerOnSceneCondition(SceneType=3) → #57 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（本条原图演出、自动触发和存档恢复已接入，前置怪物的完整玩法仍待区域连续验证）。
- 实现要点：原顺序 Order=24；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChickChat

- 剧情 ID：`ChickChat`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、粉色小鸟（841700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：是（原摆放交互、首次及重复分支、原生人物与完整对白、退场和存档恢复）。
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
