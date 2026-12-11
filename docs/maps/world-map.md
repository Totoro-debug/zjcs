# 世界地图

[总索引](../README.md)

状态：未完成

## 功能简介

维护所有地图共用的探索、实体、剧情、战斗、地图活动和本地进度约定；专属差异归对应地图页。

已接入的主线共享世界、客户端配置、地图配置及其原生序列化运行库采用当前 APK 与 `911_156995`，见[共享资源来源](../../assets/reference/official-map/current-shared-map-resources-source-manifest.json)。只更新已有载荷及其必要引用，保持资源身份；字段布局变化使用配套原生读取器，选表桥接不重复读取新版构造器已包含的字段。地图专属美术、界面及其他运行库分别维护来源。

共享可见性目录内已有地图的身体、放置与区域解锁数据按[当前可见性来源](../../assets/reference/official-map/current-mainline-grid-visibility-data-source-manifest.json)维护，沿用原生顺序与既有字段格式，并与各地图尺寸和放置关系对应。

已安装的格子迷雾子树按[当前完整原生图来源](../../assets/reference/official-map/current-mainline-fog-prefabs-source-manifest.json)维护；对象字节、完整层级和实际外部引用目标一致时，沿用已有父级脱离适配、预制体载荷和资源标识。共享素材与可见性执行规则分别维护来源。

山之国、泽之国与龙之国既有区域激活动画按[当前区域动画来源](../../assets/reference/official-map/current-map-region-active-clips-source-manifest.json)维护；完整官方包及已安装原生载荷一致时保留曲线、片段设置、脚本别名、GUID 和对象编号。环境层级、照明组件及脚本实现分别维护来源。

地图 10 至 14 的既有小地图区域目录按[当前目录来源](../../assets/reference/official-map/current-minimap-region-catalogs-source-manifest.json)维护，区域 ID、资源地址和预制体对象引用逐项对应当前输入，沿用原有目录内容及 GUID。

既有小地图标记的逻辑路径和预制体引用按[当前标记目录来源](../../assets/reference/official-map/current-minimap-marker-catalog-source-manifest.json)维护，保留已接入范围和资源身份。

小地图的既有筛选条目按[当前完整输入绑定](../../assets/reference/current-additional-identical-prefab-inputs-source-manifest.json)保留原生层级、载荷和 GUID；依赖素材与筛选规则分别维护来源。

[小地图面板既有索引](../../assets/reference/official-map/current-minimap-panel-data-source-manifest.json)沿当前完整官方表更新已有地图与标记行的可见范围和描述键，保留原行顺序、图标引用、缩放参数及资源身份。只维护已安装的索引行，不接入尚未使用的新行和图片；字段结构相同则直接替换，章节宿主与本地化服务分别维护。

通天塔入口与鲸背岛的现有玩家视图、相机描述按[当前公共预制体来源](../../assets/reference/official-map/current-map15-map16-player-views-source-manifest.json)维护；完整参数与当前输入一致，沿用原载荷与资源身份。

已使用的主线共享交互、区域配置、雕像属性和体力奖励按[当前来源](../../assets/reference/official-map/current-shared-mainline-interactions-source-manifest.json)维护；各地图专用交互数据分别绑定来源。

森之国、山之国与泽之国既有剧情实体标签、注册点和定位参数按[当前定位来源](../../assets/reference/official-map/current-mainline-story-spatial-source-manifest.json)维护，保留各地图原有实体范围及数据结构。

山之国、泽之国和龙之国的既有区域标签、网格、探索进度及显示配置按[当前区域数据来源](../../assets/reference/official-map/current-mainline-region-label-data-source-manifest.json)维护，沿用各地图已有区域及文本。

主线探索已有的令牌、实体组、限制、条件、随机奖励、物品和等级等表项及共享设置按[当前选表来源](../../assets/reference/official-map/current-world-exploration-table-projections-source-manifest.json)维护；其余探索依赖分别维护来源。

探索寻宝实际读取字段及已有数量倍率按[当前寻宝来源](../../assets/reference/official-map/current-exploration-gacha-projections-source-manifest.json)维护；其余奖励规则分别维护来源。

主线怪物奖励中未变化的关卡引用、怪物绑定、条件、倍率及完整奖励组按[当前奖励来源](../../assets/reference/official-map/current-monster-reward-projections-source-manifest.json)维护；发生变化的奖励组及其掉落依赖分别迁移。

按地图选择的既有奖励条目按[当前地图奖励来源](../../assets/reference/official-map/current-monster-map-reward-rows-source-manifest.json)维护，不引入尚未使用的地图条目。

既有主线怪物奖励和探索奖励的数量倍率使用[当前倍率来源](../../assets/reference/official-map/current-mainline-reward-multipliers-source-manifest.json)，包括已开放高阶对应的数值。

主线高阶怪物奖励采用[当前配置及资源](../../assets/reference/official-map/current-high-rank-monster-rewards-source-manifest.json)。用户确认单机按客户端预览的权重展开随机装备条目，生成装备实例并与结算随机状态同笔保存。

森之国已使用的共享宝箱网格按[当前原始资源](../../assets/reference/official-map/current-common-chest-geometry-source-manifest.json)绑定，并根据原生顶点通道格式还原颜色；骨骼动画及其他地图实体分别维护来源。

实体位移感知、浅水材质、变换锁定、显隐占地及 NPC 根标记复用[当前原始组件](../../assets/reference/official-map/current-entity-map-views-source-manifest.json)。坐标、地形掩码和占地覆盖直接调用所属原始世界的方法，根标记保持原组件与配置引用；显隐结束解除本次监听。组件迁移不代表所属实体预制体、服务与整图流程已完整接入。

实体条件状态与剧情交互复用[当前原始实现](../../assets/reference/official-map/current-entity-story-operations-source-manifest.json)。配置选择保留原有标签、条件与首个匹配顺序；行为表、条件、额外参数及剧情数据枢纽使用所属原始世界与玩家。剧情启动保留重复点击保护、输入钩子、角色聚焦、取消与结束操作顺序，所属地图须提供实际剧情播放服务；公共组件迁移不代表完整剧情调度已接入。

剧情比较节点按[当前原始比较实现](../../assets/reference/official-map/current-story-comparison-source-manifest.json)使用官方枚举身份、原始 `SerializableObj` 转换及比较运算，读取两侧连接或完整的序列化常量；首次与重复分支保留源图的次数边界。

地图实体的本地完成编号通过[当前完整标签表](../../assets/reference/official-map/current-map-logic-completion-source-manifest.json)解析为原始标签，仅在官方配置要求记录时写入同一个原始玩家的黑板；显式标签记录保留原身份。剧情与交互共用原始结束条件，运行中完成和冷启动恢复使用同一映射，不改写已有存档格式。

本地完成快照同步到原始共享世界时，已完成且不再活动的实体按原模板 `DestroyOnEnd` 决定是否移除。运行中通过原始移除消息释放实体与占地，冷启动恢复和区域切换保持同一选择；配置要求保留的实体及重新活动的刷新实体继续保留。

原生 NPC 的[平台绑定](../../assets/reference/official-map/current-native-map-npc-presentation-source-manifest.json)复用原始实体加载器、容器和显示池，按官方地址、实体索引与显示选择器加载。在原始启用回调前注入所属地图、可见性、外观和移动服务；实体状态、标签、占地与所有权读取同一个原始世界。嵌入对象池只使用所属地图的场景实例化入口，离场释放资源请求并恢复原有绑定。各地图负责其完整根对象、剧情和交互服务的正式接入。

地图怪物复用[当前原始模型加载器](../../assets/reference/official-map/current-map-monster-loader-source-manifest.json)，保持动画器、阴影、外观材质和骨骼跟随器的绑定顺序。卸载先通知消费者，再移除阴影精灵、清除跟随器，并依次归还模型与阴影；共用淡入淡出直接控制借出模型的实际骨骼颜色。怪物身份由原始关卡视图确定，所属场景提供原生预制体、槽位和对象池借还服务；各地图仍须把完整显示层级与这些场景服务接入正式入口。

原生怪物与 NPC 模型共用实例化入口，在组件启用前配置原始按需纹理加载，保留预制体变换及动画控制器。选择模型子树时一同保留其引用的原生预制体对象，关联对象使用本次场景实例并随模型释放。外观请求由所属 NPC 或地图池持有并释放。[初始岛怪物模型](../../assets/reference/official-map/current-island-monster-models-source-manifest.json)按当前摆放和关卡配置覆盖所需种类，再按 `MonsterInfo.TempEntityId` 选取原始资源；其材质沿用原生 URP 2D 管线与地图灯光。

相邻模型可以共用原始纹理加载器；单个模型销毁后，其资源绑定保持到实际请求全部归还，避免仍在显示的其他模型失去资源端点。生命周期适配及当前原始加载器的依据见[共用模型与剧情指引来源](../../assets/reference/official-map/story-camera-drag-runtime-source-manifest.json)。

[当前原始怪物池](../../assets/reference/official-map/current-map-monster-pooling-source-manifest.json)共用已有的原版 TTL 对象池，保留模型与阴影的 60 秒空闲回收、借出计数和低内存清理顺序；阴影使用[当前原生引用](../../assets/reference/official-map/current-map-monster-shadow-source-manifest.json)的预制体及骨骼跟随器。所属地图提供原版低内存策略与时钟调度，更新共用外观管理器，在实体加载器归还模型后释放地图池。完整实体、关卡视图及正式入口仍须接入。

[关卡怪物视图](../../assets/reference/official-map/current-stage-monster-views-source-manifest.json)复用已有的关卡行为基类，读取同一原始实体的关卡索引和怪物列表，并直接调用共享世界的主怪物公式。共享实体快照在显示和追踪模块启动前调用原始关卡解析器生成怪物数据；追踪模块只读取这份数据。原版动画器视图先创建父级控制器，再加载怪物；助战节点、奖励标志、显示延迟和卸载顺序保留原始配置。[完整怪物预制体](../../assets/reference/official-map/current-world-monster-view-5001-source-manifest.json)保留根对象、视图驱动、退场演出和雷达提示依赖，所属场景仍须接入完整实体生命周期与正式交互。

当前原生根对象复用[地图根视图](../../assets/reference/official-map/current-map-root-views-source-manifest.json)，保留输入挂钩、角色登记、解锁通知与暂停揭云顺序。启动前经[根对象平台绑定](../../assets/reference/official-map/current-native-map-root-presentation-source-manifest.json)向同一个原始根组件恢复所属地图已有的可见性快照，不另设探索初始规则；云层材质与临时渲染资源归当前地图实例。角色扩展的[原始提示条件](../../assets/reference/official-map/current-map-player-tip-nodes-source-manifest.json)保留装备、技能与血量判断，正式激活提示图前须绑定实际玩家、配置和事件服务。

原生世界角色复用[当前完整视图类](../../assets/reference/official-map/current-map-character-views-source-manifest.json)，保留本机登记、外观初始化、队伍与死亡状态、遮挡淡入、模型层次及方向提示的顺序。[角色状态绑定](../../assets/reference/official-map/current-native-map-character-presentation-source-manifest.json)读取同一个原始角色、网格、容器和队伍查询，结束时解除本次订阅；不可交互区域的解锁仍由所属地图提供实际操作服务。所属角色的完整预制体、图标、方向提示及正式入口须继续接入，不以接口替代原生界面或玩法。

[角色管理器与代理](../../assets/reference/official-map/current-map-character-registry-source-manifest.json)保留原始登记、重复拒绝、初始化状态、主角变更及移除通知顺序；代理切换地图管理器时解除旧订阅。场景绑定让角色视图、雷达和扩展服务读取同一个代理及实际角色对象，地图上下文由所属场景提供。

原生托管视图及其基类按[当前序列化来源](../../assets/reference/official-map/current-ec-view-serialization-source-manifest.json)保留可序列化声明，角色配置、浅水参数和共用动画状态配置通过预制体持久化字段及对象引用。

[本机角色完整原生预制体](../../assets/reference/official-map/current-island-player-prefab-source-manifest.json)保留原始组件、模型与界面层级、托管视图、嵌套演出处理器及对象引用；移动、死亡和进入演出随原生引用绑定。所属地图仍须注入完整服务、绑定实际角色状态并接入正式入口。

共享玩家在客户端初始化前按[存档外观绑定](../../assets/reference/official-map/current-shared-player-appearance-source-manifest.json)恢复衣橱，复用正式玩家界面的同一投影，将皮肤、装备外观、附加外观、染色、称号、穿戴时间和外观等级写入原始共享数据。恢复保留原生字典及包装器身份，不派发实时外观变更；角色显示仍由所属场景绑定原生资源。

世界角色的[移动与地形效果](../../assets/reference/official-map/current-map-character-effects-source-manifest.json)保留角色状态、移动类型、地形、方向与滑行区域的原始选择，以及显示恢复后的重播、覆盖对象归属和 GUID 请求缓存释放。浅水视图复用实际外观材质事件与共用浅水控制器；变换锁保留原始旋转和缩放通知。各地图仍须绑定完整效果配置、原生演出资源与实际滑行锁定服务。

角色的[扩展提示视图](../../assets/reference/official-map/current-map-character-extenders-source-manifest.json)按原始类型和 GUID 延迟加载、缓存并释放资源句柄。滑行箭头使用[原生层级及素材](../../assets/reference/official-map/current-map-character-extender-assets-source-manifest.json)，由实际主角网格、原始站立查询、移动通知和所属地图的滑行区域服务共同控制；保留订阅、取消订阅及方向判断顺序，完整主角构建仍须接入这些服务。

[角色动作提供视图](../../assets/reference/official-map/current-map-character-action-provider-source-manifest.json)从同一个原始动作代理及容器中读取当前动作，保留列表顺序、动作类的正负缓存、重复提供者分支和开始／结束通知。提供者及其更新订阅直接借用原始 Common 对象；卸载解除原始事件与数据订阅，不创建另一套动作状态。

[当前托管雷达视图](../../assets/reference/official-map/current-entity-radar-view-source-manifest.json)按实际主角身份登记，沿原始网格和容器事件刷新提示，保留非零曼哈顿范围、先离开后进入、提示复用与阶段状态订阅。取消登记先清空所属提示，再立即隐藏和回收，并清理范围集合及订阅。旧组件入口转接同一实现。

已有碾压提示的原生预制体、动画及怪物挂点按[当前来源](../../assets/reference/official-map/current-mainline-fast-kill-tip-source-manifest.json)绑定；保留现有资源身份和挂点目录格式，其他雷达依赖分别维护来源。

[既有秒杀、组合与费用提示资源](../../assets/reference/official-map/current-map-radar-prefabs-source-manifest.json)沿完整当前对象图、实际引用与历史载荷对应，费用提示复用的字体副本和淡出动画也关联当前来源。字体保留独立缓存及已核对当前字体配置的本地 TTF；内容与格式一致的资源保留现有载荷和加载身份，不转换未使用提示。

[角色动作等待图标](../../assets/reference/official-map/current-map-character-waiting-source-manifest.json)保留原始状态订阅、按需创建、动作缓存、共用图标回落及卸载释放顺序；原始配置解析器决定动作图片。[原生等待图标与图片](../../assets/reference/official-map/current-map-character-waiting-assets-source-manifest.json)按原始 GUID 和地址绑定，创建时保留预制体局部变换。状态由所属动作服务注入，单机社交范围沿用[离线访问约定](../common/offline-access.md)。

[称号提供视图及演出处理器](../../assets/reference/official-map/current-character-honor-playables-source-manifest.json)保留玩家外观查询、异步取消、资源到达、淡入淡出、普通／快速传送与释放分支。单机查询读取本机原始玩家的实际外观，不生成其他玩家资料。[原生称号配置与演出资源](../../assets/reference/official-map/current-character-honor-assets-source-manifest.json)按原始 GUID 绑定；共用演出工厂在激活前注入语言、字体及字体材质服务。完整主角构建仍须接入所属地图的服务与存档状态。

已使用的地图界面动画按[当前官方片段来源](../../assets/reference/official-map/current-map-ui-animation-inputs-source-manifest.json)核对完整原生数据及有序外部引用表及[历史包恢复后的补充绑定](../../assets/reference/official-map/current-map-ui-animation-recovered-inputs-source-manifest.json)；相同片段保留现有导入格式、消费者名称适配、GUID 和本地编号。其他界面资源及运行代码分别维护。

既有小地图入口的循环片段按[当前原生曲线来源](../../assets/reference/current-existing-ui-clip-weights-source-manifest.json)维护，保持原有轨道、事件及资源身份。

既有交物界面图片按[主线目录来源](../../assets/reference/official-map/current-mainline-handin-ui-images-source-manifest.json)及[龙之国目录来源](../../assets/reference/official-map/current-map14-handin-ui-images-source-manifest.json)维护实际原生引用，保持原有 PNG、资源身份和目录格式，同步图片哈希、Sprite 几何及采样参数。[运行时目录副本](../../assets/reference/official-map/current-handin-ui-image-catalogs-source-manifest.json)同步相同图片记录，其他界面字段继续按各自来源维护。

共用主线交物窗口的层级和组件按[当前原生来源](../../assets/reference/official-map/current-mainline-handin-ui-source-manifest.json)更新，保留既有资源标识和已接入图片、动画与音频。

原生镜头模块按[当前共享镜头来源](../../assets/reference/official-map/current-world-camera-source-manifest.json)保留完整 `WorldCamera` 层级、控制器、视野配置、后处理和音频监听器。地图持有其生命周期，并在启用前绑定实际角色、玩家镜头设置、剧情注册、窗口与场景通知及分区准备服务；跳变镜头须等待分区准备完成。全屏窗口遮挡查询当前实际显示状态，响应打开、关闭和全屏属性变更，避免以通知次数推断遮挡。正式入口的接入范围归所属地图页。

地图弹窗复用[当前完整共用实现](../../assets/reference/official-map/current-shared-popup-source-manifest.json)，全屏覆盖与父子依赖保持官方行为。共用[窗口管理器](../../assets/reference/official-map/current-window-manager-source-manifest.json)、[窗口容器](../../assets/reference/official-map/current-window-container-source-manifest.json)与[资源工厂](../../assets/reference/official-map/current-window-factory-source-manifest.json)保留原始上下文继承、遮罩准备、重复窗口处理、父子联动关闭、全屏暂停恢复、缓存与资源归还顺序。剧情等待及遮罩绑定同一管理器的实际操作状态、窗口成员及开关事件；打开请求完成与显示动画结束、移出列表与隐藏完成分别处理。地图入口负责提供实际资源、原生层级及场景服务，接入范围归所属地图页。

世界镜头输入复用[当前官方输入模块](../../assets/reference/home-camera-input-source-manifest.json)，共享拖拽阈值、UI 射线遮挡、对象物理射线和缩放识别；适配层只转换已有事件类型。输入模块由入口持有并统一更新，镜头离场解除自己的订阅，不停用共享输入。剧情控制器沿原规则禁用拖拽和缩放。

镜头角色绑定借用同一地图的原始玩家、实体及实际显示对象；显示对象就绪后才通知原生初始化器，移除或替换时沿原生命周期重绑。玩家模式读取原始属性与变更事件，队伍身份查询原始动作代理。[当前角色绑定凭据](../../assets/reference/official-map/shared-world-camera-subjects-source-manifest.json)只核对本次借用的接口与方法，不改变共用世界运行库其他内容的历史来源。

剧情镜头复用[原始环境参数与引用规则](../../assets/reference/official-map/story-camera-environment-source-manifest.json)，保留强制操作、节点引用与重置的区别；输入阻断按请求所有权解除。地图与战斗共用本地 Wwise 引擎，场景持有自己的监听器。战斗或演出接管地图输出时暂停世界控制器、拖拽与 Cinemachine 输出，交还后恢复原启用状态。复用同一台输出相机时保留其画面输出，只有独立战斗相机才能替代并关闭地图相机。

既有小地图标记与资源点预制体按[当前原生层级来源](../../assets/reference/official-map/current-minimap-marker-resource-graphs-source-manifest.json)维护完整对象、实际引用和托管字段布局；内容相同则保留原载荷。入口标记的官方状态条目按当前配置接入既有节点，保持注册表类型与字段格式。[根节点与管理器](../../assets/reference/official-map/current-minimap-root-manager-graphs-source-manifest.json)保留既有界面适配，按当前官方层级移除已删除的组件并同步粒子参数；[区域与依赖预制体](../../assets/reference/official-map/current-minimap-region-dependency-graphs-source-manifest.json)分别核对完整层级。[资源点配置](../../assets/reference/official-map/current-minimap-resource-configuration-source-manifest.json)沿已有管理器选择更新当前表数据，保持字段格式、图标选择和加载标识。依赖素材和运行代码分别维护来源。

已接入的[原生小地图瓦片](../../assets/reference/official-map/current-minimap-tiles-source-manifest.json)沿[当前设置](../../assets/reference/official-map/current-minimap-settings-source-manifest.json)的真实引用定位，保持颜色、矩阵、碰撞配置和内置脚本身份；精灵复用已替换的当前资源。设置只维护已安装的配置编号与地图选择，不扩展尚未使用的地图及瓦片依赖。

小地图已有地图的区域显示、区域与实体标签、传送目标按[当前配置](../../assets/reference/official-map/current-minimap-world-configuration-source-manifest.json)同步，保留既有资源身份与预制体依赖。未设置的区域标签保留官方字符串池的空值，读取器继续要求完整区域覆盖，并按实际地图放置核对传送目标。

已有地图的小地图标记查询按[当前配置来源](../../assets/reference/official-map/current-minimap-marker-configuration-source-manifest.json)维护完整显示记录与原生顺序，保留未设置图标的空值；沿用原版显示选择器、标记回退与既有预制体引用。

## 自定义实现

- 浏览其他已到访地图时显示曾探索到的实体及公开地区实体。原生小地图按本地最新状态处理隐藏、图标和标记坐标，并复用实体占格中心计算。白雾与女神像公开范围沿用已有记录。
- 每图固定一个本地分线，隐藏分线按钮，保留原公共／私人地区与玩法。
- 地图活动首次打开目录建立本地起点，内部阶段按原时长推进；共享地形不合并活动身份、进度或领奖记录。
- 主线普通怪物不消耗挑战资源；掉落按原概率、候选权重和数量结算，小数数量按概率进位。战力达标自动碾压发正常奖励，普通与快速胜利共用结算。

### 主线地图离线适配

所有国度商店经验按实际消耗的专属货币 1:1 累计；商品、库存、价格、等级阈值和刷新仍取所属地图配置。

既有国度商店配置按[当前官方来源](../../assets/reference/official-map/current-nation-shop-source-manifest.json)绑定，保留已使用的商品和商店身份。

### 主线地图公共模块

区域地图、区域等级、区域解锁条件、雕像、机关、矿石、采集物与命运探寻的共用入口及边界见[地图公共模块](common-modules.md)。

供两个及以上地图使用的功能只在公共模块实现；地图适配器提供官方配置、资源绑定和明确的地图差异。差异通过公共模板方法的扩展点接入，进图、交互、状态写入和离场沿用公共链路。

共用点击寻路按[当前官方实现与绑定](../../assets/reference/official-map/current-map-navigation-source-manifest.json)读取本机角色占地、通行掩码、实体交互范围及同一原始世界的可见性。共享世界启动前恢复地图已有的可见性快照；山之国与泽之国保留各自的箱子、水路占地适配。移动中更换目标先完成当前格段，再沿新路径前进；每段复查通行和目标状态，到达后复查交互范围。位置与机关状态一同保存，写入失败回到上一个已提交格子，取消及离场清除待执行交互。

官方方向提示、任务／物品／怪物追踪面板、就近传送择路与自动采集／战斗的共用约定见[追踪、寻路与托管](tracking-navigation.md)。

地图任务栏与宅邸任务行共用[当前条件描述规则](../../assets/reference/official-map/current-world-task-descriptions-source-manifest.json)，按条件类型保留参数顺序、次数显示上限、原始整数百分比与满足／未满足颜色。显示格式读取已有本地进度，不改写任务条件或领取状态；领取事务成功后先同步共享追踪任务，再刷新下一条任务的按钮状态。

地图、地区、位置、探索、公共／私人实体、剧情、机关、活动、货架、战斗和领取状态共同持久化，失败回滚；不推导未保存的服务器状态。存档读写使用公共模板，地图只扩展完成记录恢复与机关附加状态采集；写入成功后才向原版世界发布状态。服务器开放边界见[离线政策](../common/offline-access.md)，探寻见[命运探寻](../travel-notes/world-exploration.md)。

家园返回和直接进图共用地图配置中的解锁检查。森之国读取已领取的任务，山之国、泽之国和通天塔入口读取对应的解锁记录。龙之国直接入口可用，家园返回在存档记录解锁后才会选中龙之国。

地图内获得明确目标的切换共用进图检查和离场流程。切换时保存来源地图位置，运行器按目标地图自己的存档或默认入口进入。通天塔的准备条件归所属入口。

主线机关由公共模块读取规则、恢复实体、接收交互并提交存档。终端统一保存操作意图、核对扣费回执，再提交机关状态与地区进度。山之国的推箱、占格和复位站位，以及泽之国的水路寻路和终端水路变化，通过模板方法接入。跨图小地图与实景共用机关规则和存档恢复逻辑。跨图预览按同一顺序恢复基础机关和雕像，再由地图适配器恢复山之国的领奖状态或泽之国的水路状态。当前地图与跨图页签通过同一入口挂载几何并绑定离线数据，新几何加载失败时保留已打开的地图。正式界面与原生小地图共用地区坐标查询和已访问页签筛选。小地图标记共用筛选默认值、全选状态与缩放阈值计算。

正式 HUD 和原生全屏小地图通过同一个模板方法管理预览切换。先加载目标预览，再释放上一个预览并显示目标，加载失败时保留当前预览，关闭时恢复当前地图和 HUD。两种视图共用原版相机控制器、滚轮和拖动输入，切图时按目标地图的配置重置缩放与限制相机位置。标记、页签及筛选器的预制体节点接入原版状态切换器。实时标记和离线预览共用实例池，按预制体回收和复用。离线预览在每次打开时请求目标地图的存档快照，雾层和标记共用同一份结果。预览刷新或关闭时解除旧请求订阅。地区标签数据由共用地图配置生成。正式地图的离线预览和原版容器通过同一个存档读取模块取得已到访地图的状态。

玩家点击移动、剧情角色移动和剧情邻格查询共用导航请求。移动使用机关适配器提供的规则，生成剧情 NPC 时按地图会话的地形选取邻格。泽之国的地形与机关共用水路会话。

导航模块统一恢复进图坐标。启用官方入口的地图首次进入时读取原版默认入口，重新进入时读取存档坐标。女神传送优先落在女神所在格，无法站立时按距离、行、列的顺序选取可站立格，停止当前移动并保存落点。

原生地形共用相机与渲染管线绑定、环境和标签接入、地区状态刷新及揭开顺序。山之国、泽之国和龙之国的正式入口通过同一模块持有、更新和释放分区视图。各地图提供官方资源目录、环境和标签，并按需接入水体或路障。山之国和泽之国共用存档变动后的分区刷新和女神像揭开入口，龙之国按自身时序刷新共用分区和路障。分区地形通过同一模板在原生对象启用前创建环境与绑定标签，地图提供官方配置、标签适配器和附加组件。导出几何的实体、地形和小地图共用元数据、顶点及索引二进制读取，保持各目录自己的头部与资源校验。按配置表计算的段位压制、战力配色和标签文本数据共用一处。地区网格加载、坐标转换、区域查询和标签探索度计算共用一处，地形、剧情条件、视野和标签按各自的配置调用。原生地区标签共用初始化、启用与禁用流程、字体实例和状态刷新，战力标签共用位阶压制、战力着色和订阅生命周期，颜色应用按同一模板刷新 Graphic、TMP 代理与精灵，等级和限时标签共用限制切换，地图适配器提供原版通知顺序和时限规则。原生地区说明视图通过同一模板初始化地区、订阅玩家状态并更新地区名称、推荐战力和探索度，各地图适配其原生标签服务。限制状态由公共显示模块刷新，倒计时循环、启停和时钟订阅共用倒计时模块，各地图提供原生时钟和文本格式。动态字形缓存随地图释放。

正式地图的实体视图、小地图和原版容器同步共用机关阶段读取。地图存档写入成功后，公共模块从当前角色存档发布雕像激活，再同步地区进度与实体状态。同一条激活记录只发布一次。原生小地图实体适配器、雷达和路障通过原版容器查询实体摆放编号，地区切换后从当前映射读取。正式地图和离线小地图共用探索可见性的存档编解码；可见性配置与摆放校验沿公共模板执行，泽之国在扩展点提供地区网格查询，通过初始化回调在地形启动前恢复可见性，并兼容已有存档字段。泽之国和龙之国通过公共实体精灵库读取并校验资源包。同一官方包可由多个地图模块同时引用，最后一个模块退出时释放资源。

地形精灵共用转换器按纹理文件的导入方式绑定引用。保留的官方 PNG 图集使用 Unity 导入资源引用，原生纹理资产使用原生资源引用。

正式地图共用地形启动与释放流程。山之国在探索可见性初始化前挂载分区，泽之国恢复可见性后挂载分区，龙之国在原版地图容器启动后挂载分区和路障。配置式地形或原有地形预制体也沿同一流程接入。

配置式地表独立读取共用渲染管线、环境参数和字体，再绑定所属地图的原生层级、区域规则与标签。

各章共用地图进入、逐帧更新与离场流程。起始岛的引导、山之国的私有设施、泽之国的随行伙伴和龙之国的路障在各自的生命周期阶段接入。进图准备由公共模板按阶段通知一次，地图提供启动阶段及准备行为。依赖原版场景灯光的地图共用活动场景规则。

章节交互窗口接入公共返回键和地图点击处理。女神、魔女与英灵、命运探寻、快捷购买和上交窗口共用弹窗画布挂载，各窗口提供其原有层级和尺寸约定。返回键先关闭打开的助战窗口，再关闭所属石碑、秘境路线或路障窗口。章节交互窗口显示时暂停地图点击。

正式地图和离线预览从同一配置加载实体目录，共用地区公开查询、英灵阶段和已完成状态恢复。正式入口统一挂载实体视图并接入选取事件，实体状态、视野坐标及小地图标记沿公共刷新模板同步；山之国的石碑与领奖状态、泽之国的树木移除表现和龙之国的原版实体显示通过各自的扩展点接入。推箱与水上平台移动共用实体坐标发布。

实体交互通过公共流程依次处理机关、探索、雕像、锁定、奖励、对话和战斗。各地图在原有顺序接入专属行为。龙之国的路障和沙之国准备入口在通用交互前处理，山之国的石碑、宝箱和设施在锁定检查后处理，起始岛的初遇混沌剧情在机关检查后处理。

普通实体与山之国设施共用对话表查询、剧情图与原生对话分派。剧情的地图和地区条件共用位置检查，龙之国通过生命周期扩展点读取原版地区坐标。

地图战斗、山之国秘境和龙之国路障共用助战候选资格、剩余次数、队伍上限和存档更新。各入口提供官方候选来源、资源条件、排序和确认后的行为。

普通战斗、石碑、私有秘境和路障通过同一个原生助战窗口显示伙伴、头像、选择状态和名额。石碑保留自身名单与确认规则，路障继续显示对应属性。

主线助战通过共用目录读取当前官方中文名称和头像。私有秘境沿用其在旅行配置中指定的头像资源，并在共用目录中查找缺少的条目。[伙伴名称来源](../../assets/reference/official-map/current-mainline-assist-names-source-manifest.json)

主线实体战斗与快速结算共用结果记录、进度写入及离场流程。起始岛剧情、山之国设施与石碑、龙之国剧情战斗通过结算扩展点接入各自的结果规则。

主线战斗共用初始阵容、怪物属性和伙伴站位的构建流程。地图通过备战扩展点提供专属怪物等级、助战名单和表现资源。[现用怪物等级来源](../../assets/reference/official-map/current-mainline-monster-levels-source-manifest.json)
