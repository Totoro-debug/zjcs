# 官方来源约定

[返回文档索引](../../docs/README.md)

主城既有入口红点地址参见[当前选择器绑定](current-home-entry-tip-addresses-source-manifest.json)；小推车窗口的既有文案和规则／皮肤字段参见[当前配置来源](current-home-cart-ui-configuration-source-manifest.json)。两者沿用已有资源格式及加载身份，不扩展未使用资源。

主线既有迷雾子树参见[当前完整原生图绑定](official-map/current-mainline-fog-prefabs-source-manifest.json)。历史与当前完整对象字节、层级及实际引用目标一致时保留本地载荷；共享素材和执行规则分别维护来源。

固定来源按[项目协作约定](../../AGENTS.md#官方还原原则)执行。固定来源的 APK 和配套在线资源缓存使用通用目录，不使用版本名或 `pinned` 目录；当前官方资源包内容直接位于 `.tools/source-packages/current/`，来源版本只作为配置和清单身份，不额外分层为目录。读取入口以[仓库来源配置](../../official-source.json)为准，调用方不得硬编码 APK 输入路径。来源配置名来自在线资源清单，APK 内置清单版本以 `apk.manifest` 为准。原始包、工具及缓存留在 `.tools/`，运行资源必须随游戏本地交付。

已安装地下城 UI、旅行笔记及其 shader 的稳定运行路径和 911_156995 当前来源凭据见[dungeon-ui 当前运行资源布局](dungeon-ui/current-runtime-resource-layout-source-manifest.json)；该项只移动已有载荷并保留 Unity GUID 与格式。

来源、输入输出哈希、对象依赖及转换凭据由本目录机器可核验的清单和原始下载记录维护；不在说明文档重复资源清单、代码位置、实现过程、统计或历史验证。

按字节哈希的载荷须在 Git 对象中保留清单登记的原始换行字节，不能只依赖检出时的换行转换。

缓存搬迁不改写原收据；可逆路径替换须能重建其完整摘要，程序集、输入与导出载荷仍按原摘要核验。

涉及官方输入的更新以固定来源复核相关配置、资源及依赖，并同步当前来源凭据。转换使用的 C# 按所选输入的逐文件反编译清单核验，并关联已解密程序集；不以退役版本的代码副本代替当前来源校验。资源替换先清理指定退役版本的记录和旧载荷，再从当前输入接入原有资源范围，详见[素材管理中的模块替换约定](../../docs/asset-management.md#目录与版本管理)。旧记录及原始内容通过 Git 查询，不在工作区另存旧素材备份；游戏运行时依据资源结构、对象引用及数据身份加载。

召唤物的属性来源核验覆盖固定属性、主人继承、品质系数及完整培养曲线；本地规则包哈希不能代替与官方输入的逐项比对。

补齐固定来源的本地输入时按来源配置校验 APK 和缓存。官方下载文件名复用时按内容哈希识别 APK。用户明确指定切换来源时，先核验并保留当前 APK 快照及其来源配置。程序集解密方式以所选来源的 `Launch.HCC.A` 为准，解密后只作静态反编译，不执行官方程序集。

提取顺序与缺口处理见[官方还原原则](../../AGENTS.md#官方还原原则)。当前输入和派生资源沿[素材管理](../../docs/asset-management.md)维护实际来源，退役版本记录及载荷从工作区清理。

## 必要来源凭据

[武器与伙伴的外观管理配置](current-appearance-manager-configs-source-manifest.json)在染色着色器和默认骨骼材质均具备当前来源凭据后同步来源；保留既有配置字段、GUID 和对象编号，不扩展外观选择，运行代码及其他外观资源分别维护来源。

[伙伴通话、对话入口及星神列表子树](current-partner-detail-subtrees-source-manifest.json)按完整原生字段和实际引用目标关联当前来源，保留相同格式的既有载荷与父级脱离适配。[通话和对话入口加载目录](current-partner-detail-adapters-source-manifest.json)关联当前子树及文案，沿用字段和加载身份；属性、赠礼及其他结构变化的子树单独迁移。

[伙伴详情属性面板](current-partner-property-prefab-source-manifest.json)按当前原生结构移除已取消的泛光组件，保留其余完整字段、引用和资源标识；格式变化经原生属性显示、古遗物增量、收藏与隔离存档恢复、按钮路由及生命周期验证。完整详情窗口和其他子树分别维护来源。

[伙伴详情送礼面板](current-partner-gift-prefab-source-manifest.json)按当前完整子树移除已取消的遮罩子对象，保留其他字段、引用及加载身份；格式变化经原生选择、赠礼、隔离存档提交与恢复、失败回滚、等级限制及溢出确认验证。外部弹窗内容和完整详情窗口另行维护来源。

[伙伴档案独立面板](current-partner-profile-prefab-source-manifest.json)沿当前完整原生子树移除已取消的泛光组件，保留其余字段、引用及加载身份；格式变化经章节切换与滚动、锁定和解锁显示、奖励提交、防重复领取、写盘失败回滚与重试及隔离存档恢复验证。父窗口与独立面板分别维护来源。

[档案独立面板的加载目录](current-partner-profile-adapter-source-manifest.json)逐项关联当前子树、奖励图标、图片、文案与共用配置；内容及格式一致时沿用原有字段、载荷和资源身份。

[伙伴成就独立面板](current-partner-achievement-prefab-source-manifest.json)按当前完整原生子树同步泛光组件、字体、字号与领取文字，保留本地对象和资源身份。格式变化经五行排序、进度与状态颜色、实际奖励点击、写盘失败回滚和重试、隔离读档及普通／星神奖励独立性验证；状态配置中的图形引用须保持 Unity 内联对象格式。

[成就独立面板的加载目录](current-partner-achievement-adapter-source-manifest.json)沿当前子树、奖励图标、文案、图片与共用配置维护；字段和内容相同时保留原载荷和资源身份。

[完整伙伴详情窗口](current-partner-detail-window-prefab-source-manifest.json)按完整原生对象图同步组件、字体与材质引用、文字及布局，沿用本地对象身份和窗口适配；动画包位置变化沿当前独立动画凭据解析。格式变化经实际页签、立绘与高清纹理、赠礼及档案／成就奖励保存、全屏查看和关闭重开验证。新增品质组件保留官方空目标配置及其诊断分支。

[完整详情窗口的加载目录](current-partner-detail-window-adapter-source-manifest.json)关联当前已替换的窗口与官方简中文案，保留既有文本键、顺序、字段和原生根引用；内容及格式一致时沿用原载荷。

[伙伴赠礼和详情属性的加载目录](current-partner-property-gift-adapters-source-manifest.json)关联已替换的当前子树及各自文案、图片、字体和物品配置；依赖按顺序核对，保留原目录字段、GUID 和对象编号。目录内容及格式相同时直接沿用。

[既有数量按钮与伙伴名册子树](current-reindexed-control-subtrees-source-manifest.json)按完整原生字段、浮点位值及实际引用目标对应当前来源；引用编号重排时保留原载荷、GUID 和父级适配。[伙伴名册适配目录](current-partner-roster-adapter-source-manifest.json)关联当前子树与规则、文案，保留既有字段和加载身份。数量滑条及其他结构变化的子树独立迁移，不由此凭据覆盖。


[完整原生对象未变化的独立资源](current-unchanged-native-objects-source-manifest.json)逐字节比较历史与当前对象，并核对有序外部引用表及实际安装输出；一致时保留原载荷、GUID 和本地编号。外部素材内容、运行代码及含嵌入对象的载体分别维护来源。

[战斗、主城和伙伴的既有预制体](current-884-additional-ui-prefabs-source-manifest.json)对比固定来源与历史完整原生对象图，并核对变化的外部引用是否被对象使用；对象一致时保留原载荷和 GUID，引用素材分别维护来源。

[玩家信息的父级布局](current-home-player-parent-context-source-manifest.json)核对原生父级链的完整对象及布局字段；当前对象一致时保留既有投影中的本地编号和资源标识。

[伙伴好感预览窗口](current-partner-friendship-window-prefab-source-manifest.json)及[面板副本](current-partner-friendship-dialog-prefab-source-manifest.json)按当前组件结构更新既有原生面板，保留各自动画引用与资源标识；格式变化经显示、滚动和关闭流程核验。

[伙伴通话窗口](current-partner-dialogue-panel-prefab-source-manifest.json)按当前组件结构更新既有原生面板，保留动画引用与资源标识；格式变化经选项输入、失败回滚及隔离存档恢复核验。

[货币兑换窗口](current-currency-exchange-prefab-source-manifest.json)按当前组件和数量格式更新；原生数量选择、兑换、关闭及隔离存档恢复经运行核验。

[战斗主题角色](current-theme-npc-prefab-source-manifest.json)按当前组件结构更新；原生骨骼、文本、出场与循环动画经隔离运行核验。

[竞技场结算窗口](current-arena-result-panel-prefab-source-manifest.json)按当前组件结构更新；胜负、快速胜利、角色外观和按钮经隔离运行核验。

[魔王结算主窗口](current-demon-result-panel-prefab-source-manifest.json)和[道具详情窗口](current-demon-result-item-detail-prefab-source-manifest.json)按当前组件结构更新；原生奖励、按钮、道具、图标和遮罩关闭经隔离运行核验。

[战报玩家标签](battle-hud/current-result-report-player-tab-source-manifest.json)的完整原生对象与当前来源一致，沿用既有载荷和资源标识。

[战场状态窗口](battle-hud/current-stage-status-dialog-prefab-source-manifest.json)按当前组件结构更新，配置版本检查同步当前文本；原生列表、滚动与遮罩关闭经隔离运行核验。

[功能菜单窗口](current-home-function-menu-window-prefab-source-manifest.json)同步更新原始及 SafeArea 绑定副本，保留各自的资源标识；格式变化经菜单宿主交互和生命周期核验。

[升级提示窗口](current-home-level-up-notification-prefab-source-manifest.json)按当前组件结构更新；属性变化展示、动画和资源释放经原生窗口核验。

[伙伴冒险条件提示窗](current-partner-adventure-tip-prefab-source-manifest.json)按当前原生组件列表移除已退役的泛光组件，保留既有层级、资源标识和绑定；格式变化经原生交互及实际渲染核验。

[床铺收益窗口](current-home-bed-window-prefab-source-manifest.json)及[赐福等级规则窗口](current-home-blessing-rule-window-prefab-source-manifest.json)按当前组件结构更新，保留原生资源标识与绑定；格式变化分别经领取、展开、确认和生命周期，以及等级列表、条目回收和遮罩关闭核验。

[快速挂机窗口](current-home-fast-hangup-window-prefab-source-manifest.json)、[数量条目](current-home-fast-hangup-item-prefab-source-manifest.json)及[进度窗口](current-home-fast-hangup-progress-prefab-source-manifest.json)按当前原生组件和字段更新既有层级，保留资源标识及绑定；格式变化经数量、预览、确认及男女角色演出核验。

[当前导出载荷完全相同的既有资源](current-identical-native-payloads-source-manifest.json)按完整文件字节关联当前已认证导出；Unity YAML 仅允许换行差异，保留已有 GUID 和导入设置。此类相同格式载荷直接复用，外部依赖与所属模块的其他内容分别维护来源。

[既有图片与预制体加载目录](current-image-resource-catalogs-source-manifest.json)逐项关联当前官方路径或地址及独立载荷凭据；沿用本地 GUID 和原生对象名称别名，不将本地加载键误记为官方 GUID。相同内容和格式保留原载荷与有序引用。

[货币和任务奖励图片目录](current-home-reward-currency-image-catalogs-source-manifest.json)沿当前官方路径、地址关联已安装图片及附件，保留原条目和加载身份；不扩展未使用资源。

[仅含本地对象引用的既有目录](current-reference-only-catalogs-source-manifest.json)在全部直接依赖具备当前来源凭据后关联固定来源，保留原字段、GUID 和对象编号。历史清单与已提交安装快照分别保留摘要，不将历史调整回写成原始输出。

[既有纯文本目录](current-existing-pure-texts-source-manifest.json)仅同步已经安装的键及当前官方简中条目，保留原有 JSON 结构；没有版本字段的目录不额外添加字段，来源由对应凭据维护。包含其他配置的文件与缺少官方条目或原生占位符依据的目录分别处理。

[既有 Wwise 引用资源](current-wwise-reference-assets-source-manifest.json)按官方内在 GUID 定位当前事件、开关及分组，核对完整字段、实际分组指针与本地脚本类型；字段一致时保留原文件。DLL 脚本通过静态类型、继承字段及 Unity 对象编号核对，声音包、媒体、代码和 DLL 内容另行维护来源。

[既有 TTF 字体](current-existing-ttf-fonts-source-manifest.json)按当前字体配置的原始路径、长度和 MD5 核对完整原生 Font 数据；保留既有容器格式、元数据及加载 GUID。SDF 字体、动态图集和本地字形缓存分别维护来源，不因原始字体相同而自动认定其完成替换。

[战报与技能界面的字体副本](current-additional-ttf-fonts-source-manifest.json)分别关联当前字体配置及完整原生字体字节；同格式且内容相同时沿用各副本文件及加载身份，不扩展字体选择，也不认证对应 SDF 或界面的其他资源。

[既有 SDF 字体及图集](current-existing-sdf-fonts-source-manifest.json)迁移当前完整初始字段、字形表和图集像素，保留字体版本、序列化布局、纹理格式及字体／材质的本地图集实例关系。已有 TTF 引用须与当前配置及完整字体字节一致后沿用；格式变化与正在修改的资源另行处理。

[既有原生纹理的补充绑定](current-existing-native-textures-source-manifest.json)沿历史安装映射解析固定来源中的 Texture2D，关联当前完整 mip 转换载荷；优先当前在线对象，保留本地 GUID、对象编号及相同序列化格式。字形派生图集和身份尚未恢复的纹理按各自来源继续处理。

[战斗等目录的补充纹理](current-additional-native-textures-source-manifest.json)通过历史转换载荷哈希与实际安装输出关联原生对象，再接入固定来源的完整 mip 载荷；相同名字须同时匹配对象编号与来源，保留各目录独立的加载身份。

[恢复历史对象身份的纹理替换](current-recovered-native-textures-source-manifest.json)从历史嵌套来源和安装输出恢复原生包、对象编号及名称，迁移当前完整字段与 mip 数据；保持既有序列化格式、纹理格式、元数据和加载标识。安装内容已偏离历史凭据的文件须先恢复后续变更关系。

[角色纹理的安装映射](current-actor-native-textures-source-manifest.json)沿历史原生 GUID 与模块隔离映射恢复安装对象，再关联当前纹理及完整 mip 载荷；资源移动到加载目录后，仍保留各模块的既有 GUID 和路径。

[既有地图音频的当前绑定](official-map/current-existing-map-audio-source-manifest.json)保留历史转换凭据，并与固定来源的完整原始音频包逐字节关联。原始包内容一致时沿用已有转换文件及导入设置，仅同步音频配置版本；不重编码、不扩展音频选择范围，也不据此改写剧情、路由或代码的历史来源。

[地图 10 既有音频](official-map/current-map10-audio-source-manifest.json)按现有事件目录解析当前官方动作、声音对象与完整媒体，保留各文件既有 WAV 或 Vorbis 格式、GUID 和路径；目录只同步音频来源版本，演出与混音规则分别维护来源。

[既有原生界面音效的当前绑定](current-existing-native-audio-source-manifest.json)按历史转换及实际安装映射关联固定来源的事件音频库与完整媒体字节，保留模块隔离后的 GUID 和导入设置。音频库变化时，从当前播放图恢复媒体选择与增益，再关联实际解码结果；解码字节一致时沿用既有文件。清单仅覆盖音效载荷，不改写所属界面的层级、脚本或其他资源来源。

[家具解锁剧情语音](current-furniture-story-audio-source-manifest.json)按固定来源的完整音频包关联历史 PCM 转换，音频目录配置同步版本标识；范围保持为已安装语音，不扩展剧情选择。

[既有家具解锁剧情](current-home-furniture-stories-source-manifest.json)按固定来源提取已有剧情图、对话和选项；格式变化后核验原生对话界面与剧情分支，语音和界面资源分别维护来源。

[羁绊冒险既有关卡](npc-adventure/current-battle-stages-source-manifest.json)从固定来源重建已确认范围内的战斗、怪物、场景及奖励配置，保留既有结构和关卡选择。

[周常挑战既有关卡](weekly-challenges/current-battle-stages-source-manifest.json)按固定来源重建并核对现有关卡、怪物、场景和阵型，保留原有数据格式与选择范围。

[既有独立界面音效](current-standalone-ui-audio-source-manifest.json)按当前原生播放图及增益恢复解码载荷，保持已有音效选择、GUID 和导入设置；不将音频库内的子曲目序号视为跨版本稳定身份。

[既有战斗 PCM 音频](battle-animation/current-existing-battle-audio-source-manifest.json)按当前事件、动作、声音对象与媒体编号关联原始 WEM；完整媒体字节一致时沿用历史未归一化 PCM 转换并同步音频配置版本。音频载荷绑定不替代玩法演出图或混音规则的独立来源。

[交物界面共享 Ogg 音效](official-map/current-handin-shared-audio-source-manifest.json)从当前原生播放图及增益恢复后按既有编码格式转换，只覆盖已用文件；共享目录按实际文件分别更新哈希，不能因旧哈希相同而覆盖其他事件的独立素材。

[既有固定分层家具音效](current-native-layered-audio-source-manifest.json)按当前完整音频库字节关联原转换，保留全部嵌入媒体、叠加顺序、延迟及增益；不按单媒体编号截取多层演出。

[地图旧音频副本退役](official-map/current-obsolete-map14-audio-source-manifest.json)关联实际保留的当前 PCM 与历史 Vorbis 哈希；仅删除加载配置已切换、旧 GUID 和旧资源路径均无引用的副本，保留历史转换来源而不保留旧素材备份。

一、二阶基础技能的[历史来源凭据](battle-rules/first-promotion-source-manifest.json)保留逐实体解码结果与完整技能条目投影哈希。历史复核逐项比较基础配置、依赖实体和版本适配，并检查所引用输入的身份；复用该凭据不代表重新解码当前 APK，也不证明原生演出或实机流程完成。

培养数值按所选来源独立复核。当前 APK 的培养组映射与历史配置不一致时，停止该项数值验证并列出差异，保留历史配置与凭据；不得以历史校验通过代替当前数值一致性结论。独立技能包重新核对官方输入后，使用该版本的原始数值方法验证培养计算；对象池与数据存储由本地验证边界提供，计算方法及其属性访问器直接取自官方代码。

历史培养兼容复核先校验保留配置及缺省值凭据，再用当前官方计算方法处理这些历史数值；该结果不表示历史培养表已替换为当前培养表。状态属性兼容复核也可显式选择当前官方的初始化、叠层和属性投影方法，核验所用源码并记录临时比较凭据；验证边界仅提供预计算培养值、实体属性存储和日志，不改写历史来源清单。秘法绑定的历史复核按字段核对角色与战斗目录的共用配置及载荷身份，角色目录的其他字段由所属模块维护。

原生转换的历史复核共用凭据校验器，沿模块已哈希绑定的上游清单核对输入身份，并逐项核验现有输出及配置来源清单；旧验证脚本按 Git 中可匹配的原始字节确认，不表示重新提取旧缓存或执行旧脚本。历史方式须显式选择，默认仍逐项核对原始输入。未重提旧源码的战斗回归先核验共用配置及模块现有输入，只复核保留规则及当前运行行为。

模块文档链接对应清单。历史版本、对象身份、原始配置、脚本和生成结果由各清单维护。

原生图片的当前来源清单独立登记 Sprite、完整图集和既有加载身份；历史原生模块清单保留原输入凭据。只有图片依赖完成替换时，不能将整个原生界面或其控制逻辑标为已迁移。

[其他既有 Sprite 的当前替换](current-existing-sprites-source-manifest.json)按名称和完整原生渲染标识定位当前对象，沿实际图集引用迁移网格、UV 与物理轮廓。保留路径、GUID、本地编号和相同格式；完整纹理数据一致时保留生成图集的本地加载别名及已知空编辑器字段。仅补齐这些 Sprite 确需的当前图集，不覆盖其他消费者仍使用的旧贴图。尚未处理的 PNG 依赖不属于该绑定范围。

[既有 Sprite 的 PNG 依赖](current-sprite-png-dependencies-source-manifest.json)按当前完整单层纹理替换既有文件，保留尺寸、RGBA8 通道、GUID、路径与导入结构，并同步实际采样参数。旧共享图集拆分、尺寸或 mip 层变化另行处理；哈希相同而路径不同的图片不随本批改写。

[PNG 依赖对应的 Sprite](current-png-backed-sprites-source-manifest.json)继续使用已更新的原 PNG 及 GUID，迁移当前网格、UV 与物理轮廓，不新增纹理容器。旧共享图集拆分的引用仍须分别恢复，不能以更新其中一组 Sprite 为由覆盖共用贴图。

[PNG 依赖容器变化的 Sprite](current-changed-sprite-containers-source-manifest.json)分别绑定当前完整原生纹理，覆盖共享图集拆分、尺寸与 mip 层变化；只补齐已有 Sprite 实际引用的依赖。容器变化经 Unity 实际导入、完整 GPU mip 数据、原生几何及渲染检查后安装，保留其他消费者仍需的原 PNG。

[队伍目标 Sprite 载体](official-map/current-map12-target-sprite-carriers-source-manifest.json)保留与历史生成凭据一致的载荷和元数据；其当前原生 Sprite 对象与完整逻辑图片均须相同。Unity 生成载体的空渲染标识不能用于猜测官方对象，变化项另行处理。

[生成别名 Sprite 的当前替换](current-aliased-sprites-source-manifest.json)沿历史生成记录恢复时间轴、元素反馈、结算、布阵、召唤头像和地图图片的原生对象身份，分别保存旧载体与当前渲染标识。序列化布局或纹理容器变化须经实际 Unity 导入、几何、完整 GPU mip 和渲染检查，不能因 YAML 同为 Sprite 就当作相同格式。

[既有 PNG 精灵的当前绑定](current-png-sprites-source-manifest.json)覆盖清单输出中的山之国、幻兽技能、幻想阶梯及创角试炼界面图片。尺寸、颜色通道、GUID 和导入设置保持既有格式；相同像素保留原 PNG 字节。待处理条目不属于此绑定的替换范围。

[既有创角试炼物品预制体](character-creation/current-trial-prefab-bindings-source-manifest.json)核对当前界面层级、图像绑定与已选物品品质，并追溯历史原生层级及其实际外部引用；沿用已安装的当前预制体和本地身份，动画与音频分别维护来源。

[既有 PNG 纹理的补充绑定](current-png-textures-source-manifest.json)按原对象编号覆盖清单中的 Texture2D 图片，沿用既有 PNG 通道、尺寸与导入设置。

[山之国怪物头像](official-map/current-map12-monster-portraits-source-manifest.json)按已有 IconId、历史安装哈希及原生 Sprite 编号核对最新 APK 中保留的完整像素；相同内容继续沿用既有 PNG、元数据和目录引用，不将历史 APK 身份改写成当前来源。

[既有界面 PNG 的补充绑定](current-ui-png-images-source-manifest.json)覆盖清单中的原始路径式图片记录；配套目录中的 PNG 哈希及相关字段由[图片配置绑定](current-png-bindings-source-manifest.json)维护，保留既有表结构和模块中不属于图片替换的字段。

[其他既有 PNG 的当前绑定](current-remaining-pngs-source-manifest.json)同时保留历史输出哈希与实际安装载荷哈希；历史哈希不同的已提交图片作为独立输入快照，不改写原来源凭据。对应目录的同步见[补充图片配置绑定](current-remaining-png-bindings-source-manifest.json)。

仍保留早期逻辑 URI 的本地图像通过[早期图片路径绑定](current-early-map-png-source-manifest.json)对应到原模块的既有 Sprites 目录；逻辑加载键与当前载荷哈希分别保留。

[既有原生纹理的当前绑定](current-retained-texture-assets-source-manifest.json)仅覆盖 `outputs` 中的同格式载荷；`pending` 保留身份或格式差异，不属于已替换范围。

[保留编辑器零值字段的补充绑定](current-editor-texture-assets-source-manifest.json)仅保留旧导出中的已知默认字段，使当前官方纹理载荷沿用既有序列化布局；实际纹理格式不一致的条目仍须转换和验证。

[保留序列化版本字段布局的补充绑定](current-version-layout-texture-assets-source-manifest.json)覆盖既有职业角色及武器占位纹理；省略或显式写出的转换器版本字段沿用安装格式，纹理内容仍取自当前官方来源。

主城任务奖励的[图片](current-home-task-reward-images-source-manifest.json)与[附属图片](current-home-task-reward-attachments-source-manifest.json)，以及[战斗关卡状态图片](battle-hud/current-stage-status-images-source-manifest.json)，仅绑定既有图片与实际引用的图集依赖；保持原有序列化格式和加载身份，其他资源仍保留各自来源凭据。

[战斗状态条预制体](battle-hud/current-stage-status-prefab-source-manifest.json)核对原生对象与精灵实际引用，保留一致的本地投影及 GUID。

[相同载荷的当前来源绑定](current-identical-native-assets-source-manifest.json)及其[补充绑定](current-identical-native-assets-additional-source-manifest.json)仅覆盖完整官方 bundle 的 MD5、SHA-256 以及现有转换输出、元数据均保持一致的资源；这些载荷无需重复复制。变化的输入和已修改输出另行迁移，不能据此认定整个模块完成。

[独立原生对象的当前绑定](current-inline-native-objects-source-manifest.json)覆盖完整对象字节相同、无非空对象引用及外部流载荷的既有网格和着色器；保留原转换文件、GUID 和元数据。带依赖或内容变化的对象不纳入该绑定。

[既有着色器的当前程序替换](current-retained-shader-programs-source-manifest.json)另覆盖该范围中内容变化、程序容器格式一致的着色器；保持名称、通道数与元数据，构建过滤配置同步到当前完整程序组合。

[战斗与外观着色器的补充替换](current-remaining-shader-programs-source-manifest.json)按原对象身份、显式安装路径或完整历史转换内容确认已有资源，保留加载别名、文件路径、GUID 和回退声明，构建过滤同步到当前程序组合；待定位条目仅作后续查找线索。

[其他既有着色器的当前绑定](current-shader-supplements-source-manifest.json)补充完整当前转换、历史转换内容及原生对象名所证明的安装文件；同格式输出保留原加载别名与元数据，容器格式变化的资源单独验证。

[显式对象绑定的补充替换](current-mapped-shaders-source-manifest.json)沿历史安装路径、单一着色器记录及原生成器的名称映射确认雾层、小地图和结算预览的既有载荷；只替换对应文件，不重建所属模块的其他资源。

[召唤与内置着色器的补充替换](current-remaining-native-shaders-source-manifest.json)覆盖既有召唤、职业裁剪、屏幕模糊和 2D 灯光载荷。APK 内置对象同时按实际序列化文件及对象编号定位，与在线共享着色器分开核对。

[界面目录中的着色器替换](current-ui-shader-catalogs-source-manifest.json)按目录行中的原生对象身份和显式路径定位战斗 HUD、场景时序及交物界面载荷，并保留建筑预览的 UGUI 遮罩绑定；已有目录的着色器哈希同步更新，其他字段及模块来源保留原凭据。[HUD 哈希补充同步](current-hud-shader-hashes-source-manifest.json)另连接此前程序替换与现用目录字段。

[时序粒子的固定程序替换](current-timeline-particle-shader-source-manifest.json)保留原有首通道与固定 `USE_MAINTEX` 范围，从当前原生程序更新译码、已用属性和渲染状态；不增加第二通道或其他关键词组合。

[容器格式变化的着色器](current-changed-shader-formats-source-manifest.json)按当前完整 Windows 转换替换，保留原加载名称与 GUID；凭据分别登记原安装字节和 Git 字节，并核对实际材质、项目管线、Windows 程序编译及 Play Mode 渲染。验证范围以所用材质和状态为准。

[时序与副本的格式变化项](current-remaining-changed-shaders-source-manifest.json)另记录实际时序材质的主通道画面、UI 特效材质的矩形裁剪与着色，以及当前全部 Windows 程序的编译结果。[既有着色器范围索引](current-existing-shaders-coverage-source-manifest.json)逐项连接上述替换与沿用凭据，仅覆盖原有选择，不代表其他资源类型已完成。

[既有后处理程序的当前绑定](current-pipeline-shader-programs-source-manifest.json)仅沿用已经过引擎源码等价确认、且当前属性、所选通道状态及完整程序均未变化的 HLSL。其他子着色器新增的程序不扩大原有使用范围。

[既有武器预制体与层级的当前替换](current-weapon-prefabs-source-manifest.json)复用原生恢复工具，从当前对象重新写入持久字段、内部引用和完整层级记录；非持久渲染器状态须符合已知默认值。保留现有场景绘制端点、加载路径、GUID 与根对象编号，标准依赖沿完整对象哈希复用已安装资源，显式预览加载器使用当前映射。同格式直接替换，不扩展预制体选择范围。

[共享武器模型的当前替换](current-weapon-shared-model-source-manifest.json)保留既有数据容器与加载身份，沿当前模型、图集代理和实际图集的原始引用提取完整数据；载体配置显式选择来源版本，变化依赖的验证范围由清单单独记录。

[既有武器网格的当前替换](current-weapon-meshes-source-manifest.json)沿当前原生预制体的网格引用及对应导出 GUID 绑定完整载荷，逐字段核对缓冲与浮点数据后保留原路径、元数据和序列化布局。同格式条目直接替换；导出位置变化按消费者恢复，依赖拆分须随预制体一起迁移，未用网格不导入。该清单独立限定网格范围，不认证整包导出缓存或其他武器依赖。

[独立网格补充绑定](current-weapon-mesh-completion-source-manifest.json)消解上述清单的剩余条目：同名当前原生网格的完整字段与现有文件相同，继续保留本地对象；新版预制体需要的另一网格沿其自身来源引用，不能据此覆写不同的已有对象。

[其他既有独立网格载荷](current-existing-mesh-payloads-source-manifest.json)按当前官方对象的完整字段绑定，核对全部二进制缓冲和浮点值，并排除外部对象引用与流数据。内容相同则保留已有文件、GUID 和本地编号；该凭据只确认载荷来源，不推断历史对象编号或消费者关系，生成网格及变化网格另行处理。

[空缓冲网格的补充绑定](current-empty-buffer-meshes-source-manifest.json)仅在当前原生骨骼、压缩或碰撞缓冲长度确为零时，将历史 YAML 的 `null` 视为等价空值；其他字段仍完整比较，安装文件及格式保留。

[区域光照生成网格](official-map/current-region-light-meshes-source-manifest.json)从当前预制体的实际层级定位 Light2D，核对形状与衰减等完整灯光字段，并重建历史网格输入哈希。生成输入与既有输出均相同则沿用原网格，不重生成；该范围不包含区域灯光配置的其他内容、动画及渲染器数据。

丘之国已有的[升降梯预览生成网格](official-map/current-map12-preview-meshes-source-manifest.json)沿当前完整原始模型包及历史生成凭据维护来源；[匹配圆环网格](official-map/current-map12-matching-mesh-source-manifest.json)按完整原生字段绑定，空缓冲沿上述约定处理。两者均保留现有载荷、格式与元数据，不据此改写所属界面或配置的整体来源。

[陷阱粒子网格](battle-animation/current-grid-trap-mesh-source-manifest.json)沿当前实际消费者引用替换完整载荷，保留本地 GUID 与加载路径。顶点通道和步长变化按格式变化项处理，核对 Unity 导入后的完整顶点、法线、UV 与索引，并运行原生陷阱演出、检查实际渲染及对象池回收；其他陷阱资源仍按各自来源维护。

[武器预制体内独立贴图的当前替换](current-weapon-prefab-textures-source-manifest.json)仅覆盖历史已安装的 Texture2D，使用完整 mip 像素、保留的原生对象编号和名称恢复历史绑定，再接入固定来源的完整转换载荷。移动到无独立地址共享包的对象按当前实际 CAB 和完整对象字节核验；当前材质实际引用的线上对象优先于 APK 保留副本，多个当前副本须完整转换字节一致才共用本地纹理。保留本地格式与加载身份，不导入未用贴图。

[武器加载器与高清材质的当前绑定](current-weapon-materials-source-manifest.json)逐字段比较当前原生材质及实际着色器、纹理对象身份；同值材质保留既有文件和 GUID，比较时仅归一已知编辑器空字段与属性映射写法。此范围不包含预制体目录内其他特效材质，其依赖载荷仍由各自凭据限定。

[武器特效材质的当前绑定](current-weapon-effect-materials-source-manifest.json)通过历史完整层级恢复本地引用，再沿当前原生消费者绑定实际材质。已失去场景消费者的既有材质，仅将同路径元数据用作检索线索，并独立比较当前原生对象的完整字段和实际依赖。浮点负零按原生字段类型比较，完整字段一致时保留原材质文件；贴图依赖按当前引用重绑，不假定整包导出完成。

[既有武器 Sprite 的当前替换](current-weapon-sprites-source-manifest.json)沿当前消费者与元数据定位原生对象，复用完整网格、图集 UV、枢轴及物理轮廓转换，保留原路径、GUID 和序列化布局。最新 APK 保留的单图与线上分帧载荷不同时，分别绑定实际需要的纹理；仅补齐既有 Sprite 的必要依赖，不扩大 Sprite 范围。

[武器图集索引与加载器的当前替换](current-weapon-loader-assets-source-manifest.json)保留现有载体格式，完整写入当前原生材质顺序、占位映射及高低清引用。已有材质与加载器继续共用相同占位纹理对象，其余映射复用项目中已安装的当前资源，不主动转换未用贴图。

[与当前完整转换一致的着色器](current-cached-shader-payloads-source-manifest.json)按完整 Windows 输出核对程序与 ShaderLab 声明，源对象引用对应当前转换输入；依赖素材保留各自来源。该批网格与着色器的[逐项来源索引](current-inline-native-objects-coverage-source-manifest.json)连接上述分批凭据，范围限于原有选择。

[怪物动画](battle-animation/current-monster-animator-assets-source-manifest.json)与[泽之国道具动画](official-map/current-map13-prop-animators-source-manifest.json)的当前绑定按原生对象完整载荷比较，并核对既有派生输出。相同字节直接沿用原加载身份；这些绑定的范围仅以清单输出和逐对象来源为准。

[既有原生动画的当前来源](current-native-animation-assets-source-manifest.json)核对完整官方对象及本地引用，变化片段仅导出已有对象并保留序列化版本、名称、GUID 和路径。场景内编号重排须仅调整已解析引用即可重建完整历史对象哈希，并记录当前引用身份。曲线路径由当前 Animator、控制器到该片段的实际引用及子层级的 CRC32 对应关系恢复；SDK 脚本和已声明的项目脚本分别核对类型与 GUID，其他依赖继续单独迁移。

[山之国邀请动画](official-map/current-map12-invite-animation-source-manifest.json)另按既有选择保留完整控制器与片段引用，变化片段复用已迁移的相同当前官方对象；不扩展邀请界面的资源选择。

[泽之国相同骨骼文本](official-map/current-map13-identical-skeleton-texts-source-manifest.json)同时核对当前 TextAsset 完整原始字节和实际文本载荷，分段动画另核对当前资源 GUID、路径及容器对象。已有解码骨骼须与当前完整输入的解码结果一致；变化的 NPC 数据及其派生输出不纳入该绑定。

[共用 NPC 骨骼数据](official-map/current-shared-npc-skeleton-data-source-manifest.json)替换既有原始、解码、图集和本地数据包，按当前懒加载表、资源 GUID 及字符串表读取已选分段动画。包格式、元数据及本地加载键保持一致，源目录与运行目录同步；未使用的新增分段文件不转换。数据目录显式区分当前骨骼来源和仍沿原凭据维护的渲染器、预制体绑定。

当前 NPC 皮肤引入的[地图页依赖](official-map/current-npc8402-map-page-source-manifest.json)绑定实际官方材质及目标纹理地址，复用已安装的当前材质和完整图集；不将占位纹理作为目标图集使用，也不额外转换未使用资源。

[既有材质的当前绑定](current-material-assets-source-manifest.json)核对原生材质完整载荷、当前解析后的纹理与着色器对象身份，以及安装时的 GUID 重映射和[共享纹理去重关系](shared-textures-source-manifest.json)。相同材质直接沿用既有格式与引用；依赖载荷仍由各自来源清单维护，不据此认定整个界面或特效完成迁移。

原始材质仅因 PPtr 文件索引重排而变化时，使用[逐字段补充绑定](current-material-fields-source-manifest.json)核对解析后的对象身份、全部运行字段和 Unity Float32 实际数值；编辑器默认字段及既有序列化版本单独限定。实际参数或依赖不同的材质另行替换。

[其他既有材质的完整载荷绑定](current-existing-material-payloads-source-manifest.json)同时核对当前完整字段、关键字、属性映射、依赖归属和实际安装对象编号；同值材质保留文件、GUID 与格式。同名在线对象已有变化时不回退绑定 APK 旧副本，缺少依赖凭据或字段不同的条目继续单独处理。

[既有材质属性表的当前替换](current-material-property-maps-source-manifest.json)同步当前参数、关键字和实际纹理／着色器引用，保留原生 Material 版本、顶层字段及属性表的字典或数组写法。参数名与数组长度属于材质内容；改变这些内容不等于改变序列化格式。无穷大数值沿用原有可读写法，同值载荷可保留原字节；来源凭据不足或格式实际变化的项另行处理。

[材质依赖别名的当前绑定](current-material-dependency-aliases-source-manifest.json)沿实际当前 PPtr 恢复引用，并复用已安装的当前 Windows 着色器。完整原生纹理字段，或 PNG 的完整单层像素与采样参数相同时，保留既有纹理文件、元数据和加载身份；多个当前对象的对应关系逐项登记。Shader 序列化载体与嵌入纹理的来源分别维护。

[龙之国材质的纹理替换](official-map/current-map14-material-textures-source-manifest.json)沿原安装凭据更新既有水面与扰动纹理的完整当前 mip 数据及采样参数，保留原生序列化格式和加载身份；对应材质的实际引用分别绑定。

[伙伴外观占位纹理](current-partner-placeholder-textures-source-manifest.json)沿历史提取对象与占位转换记录恢复来源，替换为当前同一对象的完整载荷与尺寸，保留格式、GUID 和本地编号；不能把占位纹理当成正式高清立绘。

引用上述占位纹理的[伙伴材质](current-partner-placeholder-materials-source-manifest.json)按当前完整属性、关键字和实际对象引用核对；同值载荷保留原字节与元数据。

[Common 图标与龙之国特效材质](current-common-and-map14-materials-source-manifest.json)按当前完整字段及实际依赖绑定；生成材质的本地名称须同时对应历史原生对象记录和生成配置，不能仅凭名称猜测。相同内容保留原字节，属性变化沿用现有材质容器替换。

[依赖路径补充绑定](current-recovered-texture-path-materials-source-manifest.json)覆盖恢复既有纹理路径后的材质替换，继续核对完整载荷、实际引用及纹理内容；未处理的依赖单独保留，不将路径检索遗漏当成官方资源缺失。

[材质的单层 PNG 依赖](current-material-png-dependencies-source-manifest.json)沿当前材质实际引用替换已有图片的完整像素与采样参数，并同步已有运行配置的图片哈希及纹理设置。保留 PNG、导入器格式和 GUID；多层 mip 不截断成单层，字体图集另行处理。

引用这些 PNG 的[既有材质](current-single-mip-png-materials-source-manifest.json)同步当前完整参数与实际纹理／着色器引用，保留原生材质格式和加载身份。

[既有材质确需的当前纹理](current-required-material-textures-source-manifest.json)仅补齐当前实际引用的对象，保留完整 mip 链并沿用项目原生 Texture2D 格式；高清图、占位图及引擎内置资源分别保留各自身份，不因名称相关而相互覆盖。

引用这些纹理的[粒子与召唤物材质](current-required-texture-materials-source-manifest.json)按当前完整字段替换，并绑定实际当前依赖，保留本地材质格式及加载身份。

[由当前着色器生成的默认材质](current-generated-default-materials-source-manifest.json)单独记录历史载荷与当前着色器的完整绑定，继承规则见[资源管理](../../docs/asset-management.md)；不虚构官方原生材质对象。

[小地图材质的内置着色器绑定](current-minimap-material-source-manifest.json)核对当前材质完整字段、历史内置引用及当前官方着色器完整对象字节，并核实项目 Unity 的内置编号与名称；绑定未变时保留已有材质和内置引用。

[多层纹理依赖](current-multi-mip-material-textures-source-manifest.json)与[对应材质](current-multi-mip-materials-source-manifest.json)按当前实际引用安装完整 mip 链，保留材质 GUID 及属性容器，并按[容器变化验证](current-material-mip-validation-source-manifest.json)核对 GPU 数据、当前材质渲染和原生粒子回放。来源与验证范围独立限定，不扩展到完整职业或副本界面。

[字体实际材质身份](current-font-owned-material-identities-source-manifest.json)沿当前动态字体对象的原始引用恢复，区分同名静态与动态材质；字体、材质及原始图集的完整对象字节分别核对。相同字段与本地图集依赖的[材质绑定](current-font-owned-materials-source-manifest.json)沿用原字节，冷启动缓存等派生状态另行处理。

[同名内容一致的已有原生纹理](current-unanimous-texture-contents-source-manifest.json)核对所有同名当前对象的完整转换字段、全部 mip 字节和实际 APK／云端输入，沿用匹配的本地载荷与元数据；来源分组保留，不虚构唯一历史对象映射，打包图集别名按实际引用另行定位。

[补充地牢 Sprite](current-additional-dungeon-sprites-source-manifest.json)按当前原生名称、完整渲染键和实际 SpriteAtlas 条目迁移，复用对应 PNG 图集，保留路径、GUID、对象编号及序列化／顶点通道布局。

[地牢既有 Sprite 的 PNG 图集](current-dungeon-sprite-pngs-source-manifest.json)沿当前 SpriteAtlas 的实际渲染条目替换完整像素；保留 RGBA PNG、尺寸、单层 mip、导入器字节及 GUID，Sprite 载荷分别维护。

[GenJyuu 字体的原生空图集](current-genjyuu-font-atlas-source-manifest.json)沿当前字体实际引用恢复不存在的 PNG 载荷所对应的原始 0×0 Alpha8 对象，保留 GUID 并接入已有 TMP 字体脚本；[当前材质](current-genjyuu-font-material-source-manifest.json)继续绑定同一图集。[容器变化验证](current-genjyuu-font-validation-source-manifest.json)覆盖实际导入、公共字体服务、当前 TTF 字形渲染及动态缓存生命周期，TTF 仅用于隔离验证。

[既有原始 TextAsset 载荷](current-existing-raw-textassets-source-manifest.json)核对当前原生对象的完整脚本字节与历史安装记录；匹配名称的当前候选必须内容一致，保留相同原始文件与元数据，不虚构唯一历史对象映射。

[气之国完整对象图未变化的已有预制体](official-map/current-map14-unchanged-prefab-graphs-source-manifest.json)在来源包变化时逐项比较原始与当前层级内所有 GameObject、组件完整字节及有序外部引用表，只沿用完全一致的既有载荷；实际变化的对象图另行迁移。

[山之国](official-map/current-map12-environment-prefabs-source-manifest.json)与[泽之国既有环境预制体](official-map/current-map13-environment-prefabs-source-manifest.json)沿各自历史原始包、完整层级、当前托管字段和实际外部引用核对，保留相同内容及格式的本地资源。山之国的[材质移包补充绑定](official-map/current-map12-relocated-environment-prefabs-source-manifest.json)沿当前材质安装凭据和 prefab 实际 GUID 接回共享资源。来源记录只核对本批 prefab 范围，不因其他素材后来去重或替换而改写历史凭据；复用的旗帜等资源继续沿所属清单维护。

[龙之国既有环境预制体](official-map/current-map14-environment-prefabs-source-manifest.json)以完整原生层级字节、当前完整托管字段与历史解码记录核对，并逐个比较实际使用的外部 CAB／对象编号。未被这些对象使用的引用表新增项不改变其绑定；历史输入和导入凭据从原始 Git 快照恢复，保留现有 prefab 与元数据。实际变化的对象、外部素材及运行代码分别迁移。 [引用表重排的补充绑定](official-map/current-map14-reindexed-environment-prefabs-source-manifest.json)仅归一类型明确的引用编号，并恢复历史完整对象字节；材质移包时同时绑定已安装的当前材质及原 prefab 中的实际 GUID 引用，不将材质内容变化误记为原始字节相同。

[气之国来源包未变化的已有实体预制体](official-map/current-map14-unchanged-entity-prefabs-source-manifest.json)核对完整官方包字节及既有 prefab／meta 绑定，保留本地序列化载荷和加载标识；来源包已变化的条目继续单独迁移，外部资源与运行代码不随此项认定完成。

[战斗字体预热缓存](current-element-font-cache-source-manifest.json)核对当前官方字体、实际材质、初始图集对象、源 TTF 及原始字形像素，保留已有动态字形缓存；[对应材质](current-element-font-material-source-manifest.json)沿用字体内部的图集对象 ID，不将预热像素登记为官方原始图集。

[地牢动态字体图集](current-dungeon-font-png-source-manifest.json)按当前字体实际材质引用迁移完整 Alpha8 数据，保留已有 RGBA PNG、字形坐标、导入器及 GUID；相同格式直接替换。[对应材质](current-dungeon-dynamic-font-material-source-manifest.json)迁移当前完整字段并继续绑定同一字体的本地图集。

[泽之国字体本地图集](current-map13-font-atlas-source-manifest.json)以当前完整 Alpha8 数据替换已保存的空图集，保持可读写格式、GUID 及字体／材质的本地实例关系；字体、材质、原始图集对象与既有来源逐项核对，源 TTF 同时匹配当前官方数据。[对应材质](current-map13-font-material-source-manifest.json)以当前完整字段及图集引用核对，保留原字节和 GUID。

[既有原生模块着色器的当前绑定](current-installed-native-shaders-source-manifest.json)使用当前完整 Windows 转换结果，保留加载名称、元数据及已有关键词程序域；程序域变化的条目须连同编译过滤配置更新。伙伴立绘的[材质参数与着色器引用](current-partner-portrait-materials-source-manifest.json)单独绑定当前官方字段，不扩展到未使用的资源。

[地图 GLSL 源码文本](official-map/current-map-shader-source-texts-source-manifest.json)按当前着色器对象、通道及关键词绑定已有文件，仅替换既有文本。保留本地文件名和元数据，实际程序通道及编号以清单中的当前映射为准；跨通道位置调整时，只有完整源码和关键词唯一匹配当前程序才绑定该对应关系。Windows 着色器及编译过滤配置继续沿各自清单维护。

[既有地图 Windows 着色器](official-map/current-map-native-shaders-source-manifest.json)按当前 DefaultPackage 与 Launch 的实际对象和完整转换替换，保留程序容器格式、加载名称、元数据及已有原生回退绑定。着色器目录单独核对当前源身份与引擎对应对象，构建配置同步保留的程序组合；固定宏和互斥关键词按实际选择关系核对。

[程序域变化的补充替换](current-native-shader-domains-source-manifest.json)同步安装当前官方关键词组合，并更新公共过滤器；[过滤配置绑定](current-shader-program-filter-source-manifest.json)按已安装程序分支维护逐项数量、整体及所属子集总数。过滤配置本身不代表其引用的全部资源已完成来源替换。

[保留换行字节的着色器绑定](current-retained-native-shaders-source-manifest.json)及[字体材质绑定](current-retained-font-material-source-manifest.json)区分历史输出哈希、当前安装字节和元数据换行约定；只在当前原生对象、完整字段或转换载荷相符时沿用，不改写历史来源。

[界面 ColorShift 着色器](current-ui-color-shift-shader-source-manifest.json)用当前完整 Windows 转换替换历史手工适配，保留本地加载名称、GUID、CG 程序容器和原有四种关键字组合；同格式直接替换，材质字段及依赖另行绑定。

地图界面已有的 [ColorShift 材质](current-ui-color-shift-materials-source-manifest.json)沿当前原生对象更新完整参数及实际引用，复用上述当前着色器，保留既有 Material 格式、GUID 和属性容器。

已有的 [TMP Sprite 着色器](current-tmp-sprite-shader-source-manifest.json)使用当前完整 Windows 程序替换项目随包版本，保留原加载名称、GUID、CG 程序容器及四种全局关键字组合；TMP 图标材质及图集另行绑定。

[Common 图标图集](current-common-sprite-textures-source-manifest.json)按当前完整单层像素替换已有 PNG，并同步官方采样包裹参数与来源／运行目录图片哈希。保留 PNG 和导入器格式、GUID 及其他设置；图标字形表不据此标为已迁移。

[伙伴共享包重排绑定](current-relocated-partner-materials-source-manifest.json)沿当前官方消费者的实际 CAB 引用恢复移动后的材质及纹理对象。材质全部字段、引用身份及纹理完整 mip 载荷一致时保留原 GUID 和安装字节，不按旧 bundle 路径直接判定资源缺失。

[泽之国](official-map/current-map13-entity-materials-source-manifest.json)与[龙之国](official-map/current-map14-entity-materials-source-manifest.json)的实体材质当前绑定核对完整运行字段及逐字段的 CAB、对象编号和类型，沿用相同材质的本地格式与引用。清单中的属性或依赖变化条目另行替换，纹理和着色器载荷不据此标为完成。

[地图材质属性替换](official-map/current-map-material-properties-source-manifest.json)按当前原生对象更新已用材质的浮点参数，并同步当前共享着色器的完整程序与编译过滤配置；保留既有材质版本、GUID、其他字段及本地着色器名称，范围以清单输出为准。

[原生数组材质的补充替换](official-map/current-map-material-properties-additional-source-manifest.json)保留既有浮点属性的字典或单项映射数组写法，同时替换当前官方数值，包含已有属性的颜色强度变化；不改写材质版本和其他资源来源。

[地图材质颜色替换](official-map/current-map-material-colors-source-manifest.json)覆盖当前官方颜色值变化，保留既有颜色容器、其他字段及引用。历史原始字段表继续保留原来源，当前替换值由独立清单绑定。

[泽之国](official-map/current-map13-deduplicated-materials-source-manifest.json)与[龙之国去重后的材质绑定](official-map/current-map14-deduplicated-materials-source-manifest.json)同时核对当前完整字段、原始引用和已记录的 GUID 去重关系；原始输出与后续去重哈希分别保留，不将有凭据的共享引用改动误判为未知修改。历史换行约定通过实际 Git 快照核对，去重差异须仅包含已登记的纹理 GUID 替换。

[重打包地图材质的当前替换](official-map/current-repacked-map-materials-source-manifest.json)优先绑定所选在线资源中的同编号、同名对象，移动后的纹理引用须同时匹配当前别名表、实际安装载荷及官方原始像素。保留本地 GUID 与材质容器格式，并更新实际变化的参数；APK 保留副本与在线对象分开记录。

[地图默认字体材质](official-map/current-map13-default-font-material-source-manifest.json)按当前数字字体的默认材质内容迁移；多个当前对象只有在完整原始字节一致时才作为同一内容来源组，不虚构历史对象编号映射。复用当前既有着色器并保留本地加载标识。

[升降梯预览材质](official-map/current-map12-preview-materials-source-manifest.json)按当前完整原始材质及其着色器引用绑定，补回历史转换读取旧关键字字符串时遗漏的有效／无效关键字数组，并同步预览生成配置。保留本地材质格式与元数据；该绑定不扩展到预览几何、纹理或对话框来源。

- [风魔之影](battle-rules/wind-shadow-source-manifest.json) · [技能碎片类型](skill-piece-types-source-manifest.json)
- [召唤模型](battle-animation/live-monsters-source-manifest.json) · [动画绑定](battle-animation/monster-animator-bindings-source-manifest.json) · [控制器](battle-animation/monster-animation-controllers-source-manifest.json) · [附件](battle-animation/monster-attachments-source-manifest.json) · [阴影](battle-animation/monster-additional-shadows-source-manifest.json)
- [公共状态与模型生命周期](battle-animation/status-model-lifecycle-source-manifest.json)
- [竞技场结算图片与图集](current-arena-result-images-source-manifest.json)：覆盖历史结算来源中的图片载荷身份，保留原生资源的 GUID 和加载入口；其他结算资源仍沿用各自来源凭据。
- [魔物结算图片与图集](current-demon-result-images-source-manifest.json)：当前 Sprite 依赖重新打包的图集时独立绑定，其他模块仍使用的旧图集按共享依赖约定保留。
- [反射装甲规则](battle-rules/reflection-armor-source-manifest.json) · [补充状态实体](battle-animation/additional-status-assets-source-manifest.json) · [原生技能图](battle-animation/skill-native-graph-assets-source-manifest.json)

[战斗音乐子节点与事件配置](battle-animation/current-bgm-scene-assets-source-manifest.json)按当前原生场景中的实际音乐组件、事件引用及当前表构造器更新，保留既有节点提取边界、脚本绑定、GUID、本地编号和已用场景／配置选择。仅替换已有音乐资源及目录，未使用的新增配置不导入；整张场景、播放媒体与全局监听节点各沿所属来源维护。

[全局音乐与共享监听节点](battle-animation/current-listener-nodes-source-manifest.json)按当前完整原生字段及每个已选场景的实际监听上下文绑定，保留原生子节点提取边界、相机父节点、本地对象编号、脚本和 GUID；监听目录只同步来源版本，媒体与 SDK 代码继续分别管理。

[龙之国实体组件数据](official-map/current-map14-entity-component-fields-source-manifest.json)按当前完整原生字段替换已有 prefab 中的组件记录，保留层级、GUID、本地编号、脚本绑定及原有版本 2 引用容器。动态列表的条目和参数随当前来源更新；顶层字段布局、未知引用及层级变化另行迁移。历史字段与导入凭据从确切 Git 快照恢复，运行脚本接入不据此标为完成。

[龙之国引用表增补后的实体绑定](official-map/current-map14-used-reference-prefab-graphs-source-manifest.json)及[历史包恢复后的补充绑定](official-map/current-map14-recovered-reference-prefab-graphs-source-manifest.json)核对完整原生层级字节、当前完整托管字段和逐字段的实际 CAB／对象编号，仅允许未用引用表项变化；保留既有 prefab、GUID 和本地编号，实际播放对象引用变化另行迁移。[引用编号重排的实体及显示预制体](official-map/current-map14-reindexed-entity-prefab-graphs-source-manifest.json)逐项比较完整内置与托管字段，将引用编号还原为实际 CAB／对象编号后保持一致，其余字段不作归一。

[怪物外观图集与纹理加载绑定](battle-animation/current-monster-appearance-bindings-source-manifest.json)及[伙伴外观绑定](battle-animation/current-partner-appearance-bindings-source-manifest.json)逐项比较当前完整原生图集与加载器字段，并核对已有图集、加载器和纹理目录的每个本地字段及实际引用。相同时保留载荷、GUID 和本地编号；纹理、材质、骨骼、共享管理配置及运行代码分别维护来源。

[已有地图界面动画的当前原始片段](official-map/current-map-ui-animation-inputs-source-manifest.json)及[恢复原始包后的补充绑定](official-map/current-map-ui-animation-recovered-inputs-source-manifest.json)从确切 Git 快照恢复历史界面输入，并核实所记录的官方原始包；完整字节、完整类型字段及有序外部引用表均相同时保留现有 Unity 动画。弹窗沿现有导入路径绑定，共用动画仅保留已核实的名称适配；无法唯一定位时须全部候选当前输入均一致，不将未知对应记为唯一对象。恢复输入后的绑定仅在完整类型字段中每个实际引用的 CAB／对象编号均一致时允许未用引用表项变化。其他界面数据与运行代码分别维护。

[泽之国已有渐隐动画](official-map/current-map13-fade-clips-source-manifest.json)以当前完整原生片段及对应单项导出替换曲线、采样率和播放模式，保留既有序列化格式、消费者类型、名称、GUID 和本地编号。仅处理无外部引用的已有片段，完整原生输入与实际导出载荷分别核对。

[龙之国引用重排后的视图驱动字段](official-map/current-map14-reindexed-view-fields-source-manifest.json)按当前完整托管字段替换已有组件数据，逐项还原引用编号并核对其他完整内置／托管对象。保留层级、脚本、GUID、本地编号及引用容器格式；实际指向新素材的字段须先完成所属素材绑定，不能按编号相近沿用旧对象。

[副本已有导出 PNG](current-exported-dungeon-pngs-source-manifest.json)按历史安装记录中的原始资源路径，在固定来源目录中定位实际 Texture2D，使用当前完整单层像素直接替换尺寸及通道格式一致的已有文件。导出 GUID 与官方目录 GUID 分别记录，保留本地 GUID 和导入配置；尺寸变化及来源未定位的文件另行迁移。

[已有无外部引用的界面动画](current-exported-ui-clips-source-manifest.json)从历史原始资源目录定位当前包内唯一同名片段，核对实际官方输入、完整原生类型字段及对应单项导出。保留序列化格式、播放类型、名称、GUID、本地编号和现有控制器绑定；全量导出未完成状态不据此改变，带外部引用的片段另行迁移。

[怪物完整骨骼包](battle-animation/current-monster-skeleton-packets-source-manifest.json)核对当前原始骨骼的全部解码字节、实际图集的完整区域数据及原生缩放，再比较既有压缩包的完整内容、摘要与结束位置。相同时保留原载荷及消费者兼容标签；当前输入来源另行记录，不将历史标签当作当前输入版本，也不据此更新其他目录字段。

[伙伴战斗完整骨骼包与副本](battle-animation/current-partner-skeleton-packets-source-manifest.json)通过已有加载器的原始路径定位当前 SkeletonDataAsset，核对完整骨骼二进制、实际图集、全部区域、缩放与压缩包内容，并核对已安装 JSON 和原始文本副本。内容一致时保留载荷、GUID 与消费者兼容标签，实际当前输入另行记录；其他目录字段和渲染依赖不据此标为当前。

[伙伴详情完整骨骼包](current-partner-detail-skeleton-packets-source-manifest.json)仅绑定已有未分段模型：核对历史实际包内对象身份、当前类型与名称、本地数据资产到载荷的 GUID，以及完整骨骼、实际图集区域和缩放。相同时保留包字节及消费者兼容标签，当前来源单独记录；分段动画、已迁移绑定、数据资产其他字段和渲染依赖分别核对。

[伙伴详情其他目录中的骨骼包](current-partner-detail-additional-skeleton-packets-source-manifest.json)沿既有载荷、GUID 与完整当前内容核对；[已有分段骨骼包](current-partner-detail-split-skeleton-packets-source-manifest.json)同时认证历史原始包中的实际共用分段表，按既有载荷中的分段名称解析当前实际输入及字符串池。仅保留完整内容一致的包；新出现且尚未使用的动画不导入，骨骼和图集内容发生变化的包另行迁移。

[伙伴详情已有骨骼包的当前载荷](current-partner-detail-selected-packets-source-manifest.json)从当前完整原始骨骼、图集及既有分段动画构造，逐项比较包版本、Spine 版本、字段及类型结构和附件类型，并核对现有图集页面、混合参数及本地 GUID。格式相同时直接替换完整载荷，保留原包头身份与消费者兼容标签；新格式和未完成的依赖绑定另行验证，未使用的新增分段资源不转换。

伙伴详情的分段选择保留原始 NPC 前缀和既有包中的已用片段范围。原始骨骼的基础动画直接来自当前实际骨骼，共用分段表里同名的其他骨骼基础动画不得覆盖；历史已安装载荷需从已认证的确切 Git 快照恢复后核对。

[伙伴详情共用模型的格式迁移](current-partner-detail-format-changes-source-manifest.json)保留既有包身份及本地 GUID，只纳入已有模型已用的分段输入；变更格式的载荷通过原始模型、实际图集纹理、动画与约束、网格及纹理释放验证后替换。共用物理参数规则见[伙伴详情说明](../../docs/city-and-home/functions/partners.md)。

[活动怪物图标完整骨骼来源](daily-challenges/current-activity-monster-skeleton-packets-source-manifest.json)核对现有包的全部骨骼、图集区域、缩放及本地载荷绑定，内容相同则保留包字节与消费者兼容标签；不转换未使用资源。

[活动怪物骨骼与图集载体](daily-challenges/current-activity-monster-wrappers-source-manifest.json)分别核对历史和当前完整原生对象及有序外部引用，沿用相同内容的既有载体、GUID 和导入设置；材质及纹理来源独立维护。

[活动怪物既有预制体](daily-challenges/current-activity-monster-prefabs-source-manifest.json)核对完整历史及当前原生层级、对象字节和有序外部引用，沿用已安装的相同投影及加载身份；骨骼、材质、纹理与运行代码分别维护来源。

[活动与排行榜配置](daily-challenges/current-activity-rank-configuration-source-manifest.json)按当前官方设置和规则表核对已安装配置投影，一致时保留原 JSON、GUID 和导入设置；文案与预制体分别维护来源。

[家园奖励既有预制体](home-award-queue-current-prefabs-source-manifest.json)核对历史和当前完整原生层级，对外部引用表变化的对象逐项解析并排除实际引用，沿用内容相同的既有预制体和 GUID；[奖励队列面板](current-home-award-queue-panel-prefab-source-manifest.json)按当前组件结构更新并验证原生显示与交互；[普通及节庆奖励条目](current-home-award-queue-items-source-manifest.json)的原生字段与实际引用对象一致，保留已有投影，贴图与材质分别维护来源。

[活动入口、底栏及伙伴属性既有预制体](current-884-index-shifted-ui-prefabs-source-manifest.json)解析当前引用表重排，核对完整原生字段与实际引用对象后保留原有投影和资源标识。

[结算、家园和伙伴既有预制体](current-884-shared-ui-prefabs-source-manifest.json)核对历史和当前完整原生层级，并逐项解析变化的外部引用，沿用内容相同的预制体投影与 GUID；其引用的资源各自维护来源。

[家园货币界面的既有预制体](home-currency-current-prefabs-source-manifest.json)核对历史和当前完整原生层级，排除对变化的外部引用的实际使用，保留既有本地别名和 GUID；货币配置及资源依赖分别维护来源。

[家园货币窗口配置](home-currency-current-rules-source-manifest.json)按当前官方表及颜色配置替换既有购买选项、等级数值与设置，保留已有物品范围和资源 GUID；新版复合条件复用家园条件模块，其子条件使用当前正式配置。

[快速挂机既有配置](home-fast-hangup-current-rules-source-manifest.json)以官方组和条件对应已有奖励行，替换当前字段、排序及共用设置，保留原有物品与奖励选择、文案和图片绑定；新增未使用的奖励行不转换。

[已有 GLSL 归档文本的当前内容](current-existing-identical-glsl-texts-source-manifest.json)按完整文本核对当前官方着色器程序，先选择实际图形 API、通道及可执行记录，再认证完整程序字节。内容相同时保留原文本、换行、路径及元数据；旧归档文件名和程序编号不作为当前通道或关键词身份，运行用 Windows 着色器与材质引用继续沿各自来源维护。

[地图既有 Windows 精灵资源包](official-map/current-identical-map-sprite-bundles-source-manifest.json)仅在当前官方完整输入包的 MD5、SHA256 和大小与历史转换输入一致时保留原 Windows 载荷，包含原始对象与全部纹理流字节的核对。原有类型树、对象身份、纹理 mip、加载别名及本地 GUID 保持原绑定；输入变化的包与目录、实体消费图另行迁移，不转换未使用的资源。

[变化包中的既有精灵图片范围](official-map/current-identical-map-sprite-closures-source-manifest.json)逐项核对已有 Sprite／Atlas 的完整原生内容、纹理元数据及每层压缩源 mip，并核实原始地址名到对象的绑定。同一地址可同时对应纹理和 Sprite 子资产，按地址与对象身份共同识别；既有内容相同则保留 Windows 载荷，不转换源包中新出现的其他图片。

[地图已有精灵图集的当前内容](official-map/current-map-sprite-atlas-content-source-manifest.json)仅替换既有 Windows 包内已用精灵对应的官方图集矩形、UV 绑定与完整纹理 mip。替换前逐类核对完整原生类型树、已有精灵字段、纹理尺寸、mip、采样及对象身份；保留本地别名、GUID 和消费者兼容标签，并同步所属目录的包哈希。图集新添且未有本地载荷的精灵及其图集记录不导入，包内引用须完整闭合。

[地图共用界面的当前图片范围](official-map/current-map-common-sprite-closures-source-manifest.json)保留已有对象、加载根及别名，原始路径迁移以官方资产 GUID 和实际对象共同核对。在线目录中已无入口、但仍存在于所选最新 APK 的既有图片，沿该 APK 的原始路径及 GUID 绑定；所需图集与纹理按来源分配独立本地依赖身份，避免与当前在线对象混用。仅投影已有精灵及必要依赖，未用的新精灵不导入；完整原生类布局及既有纹理格式、尺寸、mip 一致时直接替换，并同步目录哈希。

[小地图地面与区域预制体的当前输入](official-map/current-identical-minimap-region-prefabs-source-manifest.json)核对完整官方输入包的 MD5、SHA256、大小及实际层级对象，并完整解析当前内建和托管字段。输入和已有输出相同时保留原预制体、根节点适配及本地 GUID；瓦片、纹理、材质与运行时代码分别沿各自来源迁移，不扩展未使用的区域资源。

[地图 13 既有原生区域预制体](official-map/current-identical-map13-native-regions-source-manifest.json)核对完整当前输入包及实际原生 Tilemap 层级，保留与历史输出一致的预制体和已记录 GUID；底层图片、瓦片及材质来源分别维护。

[已有区域标签预制体的相同输入](official-map/current-identical-region-label-prefabs-source-manifest.json)按历史转换的完整输入包与当前包逐项核对，历史清单改变时从确切 Git 快照认证原始输入。包内容相同则保留原标签投影、节点身份及本地 GUID，变化包中的标签字段另行迁移。

[区域标签的完整层级绑定](official-map/current-region-label-native-graphs-source-manifest.json)补充处理包已变化而层级对象字节未变的既有预制体。外部表变化须排除所有实际 PPtr 对变化条目的引用；原始字节无法排除时，按完整原生字段解码核对。保留既有载荷与加载身份，依赖素材和实际变化的对象分别迁移。

[区域标签的引用重排绑定](official-map/current-reindexed-region-labels-source-manifest.json)补齐上述选择中的剩余预制体：逐字段恢复历史 PPtr 编号后，完整原生字节与历史输入一致；移入共享包的材质须核对实际当前对象及已有本地材质安装，并确认预制体引用该材质 GUID。沿用现有预制体格式、载荷及加载身份，不扩大资源选择范围。

[已有伙伴详情预制体的相同输入](current-identical-partner-detail-prefabs-source-manifest.json)按完整当前官方包与历史转换输入核对，并核实原始根对象、完整层级及现有预制体和元数据。输入相同则保留原生节点投影、渲染初始化绑定、本地身份及载荷；变化包中的层级、骨骼、材质、纹理与运行时代码分别迁移，不导入未使用的模型。

[地图已有界面预制体的相同输入](official-map/current-identical-map-ui-prefabs-source-manifest.json)按当前完整官方包、原始容器路径和对象编号，以及历史安装的预制体与元数据逐项核对。输入相同时保留既有组件投影、GUID 与载荷；变化的预制体及字体、材质、纹理依赖沿各自来源另行迁移，不转换未使用的界面。

[伙伴详情预制体的移包材质绑定](current-relocated-partner-prefab-materials-source-manifest.json)完整核对当前与历史原生层级和字段，将已迁移材质的旧、新官方对象分别对应到既有本地 GUID。引用包变化而现有本地材质和预制体绑定已正确时保留预制体载荷；实际引用按 CAB 与对象编号核对，即使组件原始字节相同也不跳过。

[伙伴详情预制体的当前组件层级](current-partner-detail-prefab-components-source-manifest.json)仅移除当前完整原生层级已删除的旧 Bloom 组件及其所属组件表项，完整核对所有保留组件字段和引用，保留本地节点编号、GUID 与显式渲染初始化绑定。层级格式变化须通过原加载器的实际渲染、动画、立绘点击、纹理释放及画面检查后安装；测试选择沿官方 NPC 到模型的映射，原始错误请求路径只作溯源。

[一转已有状态的当前视图层级](battle-animation/current-first-promotion-status-view-hierarchies-source-manifest.json)按完整原始包、保留字段及实际依赖逐项核对，加入当前原生视图子节点和完整托管引用，仅删除官方已移除的空字段；现有节点编号、GUID 和已用资源范围保留。格式变化通过实际状态生命周期、原生渲染与角色动画检查后安装；目录逐项标记当前视图来源，尚未迁移的事件类型和引用另行处理。

[一转护盾状态的当前事件视图](battle-animation/current-first-promotion-shield-status-views-source-manifest.json)补齐当前官方余量事件源、精确零值转换器和按索引播放处理器，复用已有结算数据与实体查找端口；当前视图接管时关闭旧组件的重复订阅，未迁移预制体保留历史分支。实际检查原生事件注册、重复播放顺序、释放配置、卸载解绑和既有耗尽特效，只安装已选状态及其已用依赖。

[一转状态的当前独立特效引用](battle-animation/current-first-promotion-rebound-status-view-source-manifest.json)仅补齐既有状态更换引用后必需的原生图；从完整当前对象字段转换，保留节点身份及实际材质、网格和脚本绑定，并保留旧共享图。Unity 文本中的布尔字段使用整数编码，实际检查节点激活、渲染开关、完整层级与原生画面。已有状态视图全部完成来源核对后，状态目录统一记录当前版本；其余资源沿各自清单继续迁移。

[一转已有特效的当前转换来源](battle-animation/current-first-promotion-existing-playables-source-manifest.json)逐项核对当前完整资源包、导出文件和类型描述文件，沿用现有粒子坐标、贴图动画及网格转换，保留本地节点编号、脚本和资源 GUID。相同格式且映射后载荷一致时保留原字节并登记当前来源；生成网格按完整字段对应既有资源。未解析的引用及尚未确认格式的条目仍保留历史载荷，只处理已有特效的实际依赖。

[一转已有特效的当前切片与网格](battle-animation/current-first-promotion-sprite-playables-source-manifest.json)接入当前导出图实际引用的切片及生成网格，纹理复用已迁移资源；只加入已替换特效所需的依赖，不转换其他资源。原有对象层级、组件与字段格式及序列化版本保留，切片、粒子尺寸曲线和材质引用按同一当前转换产物配套替换。尚未绑定的裁切纹理和来源条目保留历史载荷。

[一转剩余已有特效的当前依赖闭包](battle-animation/current-first-promotion-remaining-playables-source-manifest.json)从已迁移状态中的真实引用绑定空中连击图，核对完整当前层级及脚本身份；裁切纹理、配套材质、切片和网格仅沿已有特效的实际引用递归接入。裁切图保留当前导出的 PNG 与同版本原生导入器，重绑现有 Windows 着色器和已迁移纹理，保留原预制体路径及本地身份。材质属性表、引用值及数组长度作为数据更新，字段结构和序列化版本变化继续要求验证。

[一转已有动画、控制器和回退着色器的当前来源](battle-animation/current-first-promotion-typed-assets-source-manifest.json)沿当前预制体及状态机的真实引用选择动画与控制器，保留本地路径、GUID 和节点编号；同名导出文件的数字后缀不作为对象身份。既有内置回退着色器按明确的包内路径与原生名称核对。当前映射后的完整载荷一致时保留原字节；仅处理历史已安装条目，不附带转换其他动画。

历史 Unity 资源的替换范围按已记录输出及当前文件确定；原始输入、历史快照、未安装模板和待处理条目不作为当前替换凭据。当前输出哈希匹配只说明文件身份，格式变化仍须独立验证；缺少来源记录的文件不能因未出现在筛选结果中视为完成迁移。

[战斗幻兽 HUD 已用头像的当前来源](battle-hud/current-pet-hud-portraits-source-manifest.json)以历史原始包和对象编号对应当前 Sprite，沿实际图集与纹理引用提取既有头像及技能图标，保留 PNG 格式、路径、GUID 和导入设置。裁切矩形及 UV 沿同一当前对象写回既有配置；头像来源单独记录，不覆盖尚未迁移的 HUD 层级和动画来源，不补转换未使用的图标。

资源或其来源凭据在多会话快照期间发生变化时，须重新核对实际文件身份，不继承变化前的来源判断。

[泽之国既有界面粒子](official-map/current-map13-ui-particles-source-manifest.json)按完整原生字段恢复历史对象哈希，区分引用表重排与实际粒子参数变化。必要网格逐字段对应当前官方对象，保持原有序列化版本、索引格式及顶点通道；实际界面的粒子组件与载体同步更新，其他界面字段的来源不因此改变。绑定目录和导入器同步当前版本，仅在无引用后退役旧网格。

[既有小地图标记与资源点预制体](official-map/current-minimap-marker-resource-graphs-source-manifest.json)核对完整历史包、当前原生层级、实际 PPtr 和本地托管字段布局；无变化的载荷保留原格式、GUID 与对象编号。入口标记新增状态配置时，完整回写并重建新旧原生对象字节，仅将当前官方条目绑定到既有节点。选择表、管理器和依赖素材不因预制体绑定而自动认证；历史包按原来源配置缓存，不切换当前替换来源。

[小地图根节点与管理器](official-map/current-minimap-root-manager-graphs-source-manifest.json)按原目录 GUID 选择既有投影，核对完整原生层级和托管字段；保留已有音频字段适配，按当前官方内容删除根节点上的旧组件并同步已经核实的粒子投影。[资源点配置与目录](official-map/current-minimap-resource-configuration-source-manifest.json)使用当前反编译构造器解析完整表数据，仅更新已有 JSON 投影，保留地图、管理器分组、图标与加载标识。数组条目和字典键属于数据内容，字段与值类型单独核对；不扩展未安装的预制体或图标。

[小地图区域与依赖预制体](official-map/current-minimap-region-dependency-graphs-source-manifest.json)沿已安装的区域、连接线和地区说明节点分别核对完整历史包、当前原生层级及实际引用；引用表重排按类型恢复旧字节，保留内容与格式一致的本地投影、GUID 和节点编号。依赖的素材与配置继续单独维护来源。

山之国组队目标的[既有箭头图片](official-map/current-map12-target-arrow-source-manifest.json)沿当前精灵的图集引用提取完整逻辑像素，保留原有 RGBA 尺寸、导入设置和精灵载体；其他界面资源的来源分别维护。

山之国组队界面的[默认头像](official-map/current-map12-default-portrait-source-manifest.json)与当前 APK 中的原生纹理包、像素及采样设置一致，沿用既有 PNG 和导入设置。

[已安装的小地图瓦片](official-map/current-minimap-tiles-source-manifest.json)通过当前设置对象的真实 Tile 引用定位，逐字段对应原生值、Unity 内置脚本及已迁移精灵的完整对象哈希；保留矩阵字段转换、本地 GUID、对象编号和元数据。数值与现有载荷一致时直接保留，不扩展当前设置中尚未安装的瓦片、精灵或纹理；设置对象自身的配置来源单独维护。

[既有小地图设置](official-map/current-minimap-settings-source-manifest.json)完整比较当前原生字段在已安装配置编号和地图选择下的投影，并沿真实引用核对瓦片、脚本和虚线预制体；相同投影保留原字节及整数列表编码。虚线预制体的完整当前包与历史输入一致时直接保留。当前新增地图选择及其未安装瓦片不在替换范围内。

[战斗怪物头像的当前来源](battle-hud/current-monster-portraits-source-manifest.json)按原生 Sprite 包和对象编号定位既有头像，沿实际图集与纹理引用提取像素。保持 PNG 尺寸、通道、导入器、GUID 和头像目录选择；像素一致时保留原文件。不扩展尚未安装的怪物头像，其他战斗资源继续独立维护来源。

[幻想阶梯既有图片的当前界面引用](tower-push/current-ui-sprites-source-manifest.json)按官方预制体地址、节点路径和图像组件取得实际 Sprite、图集与纹理；动态组件的实例适配同时核对根组件类型、完整子路径及精灵身份。保留 PNG 尺寸、通道、URI、GUID 与导入器，只同步已有图片字段，锚点沿裁切后坐标转换。面板其他字段保持独立来源，不因图片更新视为整体迁移完成；不转换未使用的预制体或图片。

[既有 NPC 战斗回退模型的当前来源](current-npc-fighter-resources-source-manifest.json)沿当前原生组件、控制器和拆分动画 GUID 选择已有模型，保留官方皮肤及时间线字节，以既有 Spine 4.2.28 格式重新组装。贴图保留 PNG 通道格式、路径和原有导入设置，图集页尺寸与 Unity 材质顺序配套更新；仅加入当前保留皮肤实际引用的必要贴图及材质。原有 Windows 着色器、离线烘焙加载适配和局部模型目录分别登记，不覆盖其他战斗模型的历史来源，也不转换未使用的 NPC。

[森之国与山之国既有对话立绘的当前来源](official-map/current-map11-map12-dialogue-portraits-source-manifest.json)沿原生 `PortraitFace` 主图及表情代理 GUID，明确选择 PNG 地址下的 Sprite 子资源，并沿实际图集与纹理引用恢复透明边距。保持 RGBA PNG、锚点、像素密度和原有导入器，像素相同则保留原字节；立绘布局、表情偏移和实际尺寸单独同步。右侧专用图仅作为已有表情的必要依赖接入现有 `rightResource` 字段，不转换其他角色或表情；配置中的剧情、音频和对话框来源独立维护。

[既有透明对话背景](official-map/current-dialogue-transparent-background-source-manifest.json)核对当前官方精灵及完整原始包，保留用户要求的去阴影处理、现有 PNG 和导入设置；其他对话界面素材分别维护来源。

[既有伙伴动态立绘数据包的当前来源](current-partner-portrait-resources-source-manifest.json)沿当前数据资产、图集、材质与纹理的实际引用绑定已安装选择；相同原生载荷保留既有 Windows 纹理和资源身份。骨骼与图集继续使用既有数据包结构及 Spine 4.2.28 数据格式，版本标识在数据包和延迟加载入口中配套同步；材质配置写入当前完整属性表与着色器描述。Android 编译着色器载荷不作为 Windows 立绘数据包的替代资源，不扩展未使用的伙伴、皮肤或动画。

[既有副本与竞技场控件](dungeon-ui/current-identical-prefab-graphs-source-manifest.json)按历史资源地址、原始包和对象编号对照当前完整原生层级，并核对引用表变化；原始对象一致的控件保留已有载荷、GUID 和节点编号。依赖素材及其他预制体继续分别核实。

[战报分隔控件](battle-hud/current-result-report-split-source-manifest.json)沿历史记录的组件定位所属预制体根节点，比较完整原生层级及引用表；内容一致时保留已安装载荷和资源标识。

[每日副本奖励掉落的完整原生对象](dungeon-ui/current-reward-prefab-graphs-source-manifest.json)按历史安装身份核对当前对象图与引用表；已由当前演出目录接管的旧副本，沿[替代资源与引用清理凭据](dungeon-ui/current-reward-duplicate-retirement-source-manifest.json)核实实际配置、安装载荷及引用后删除。共享依赖继续按各自来源维护。

[既有副本与竞技场面板组件](dungeon-ui/current-panel-components-source-manifest.json)按完整原生对象图核对官方删除的组件，并区分引用表重排与字段变化。DLL 脚本引用沿历史程序集身份与原生类型对应，保留其余投影字段和资源标识；原有投影的渲染对照、原生控件输入及生命周期在隔离 Unity 工程中核验，历史业务脚本及依赖素材继续分别维护来源，不视为完整界面迁移。

[鲸背岛既有地图配置](official-map/current-map16-definition-source-manifest.json)沿当前官方构造器和序列化器解码导航、摆放、组件、模板及表数据；模板新增的快进类型字段通过实际地图加载入口、导入及来源摘要检查后接入。内容一致的导航与[实体目录投影](official-map/current-map16-entity-catalog-source-manifest.json)沿用既有载荷，仅同步来源配置和导入入口；美术、剧情及其他规则继续独立维护来源。

[鲸背岛既有剧情](official-map/current-map16-story-source-manifest.json)仅提取已接入的剧情图及其文本、交付和奖励依赖；当前选项表不再携带文本，按同版本地化键生成[运行数据](official-map/current-map16-story-runtime-source-manifest.json)。新增子图遮罩字段按原值保留，适用条件沿官方实现；格式变化须通过 Unity 生产数据类型导入及字段、选项和连接检查，历史来源清单保留。

[鲸背岛已接入的消失演出](official-map/current-map16-native-story-playables-source-manifest.json)按完整原生层级、外部引用表、材质和网格逐项对应当前输入；内容一致的预制体与目录沿用原 GUID，其他依赖引用各自的当前来源凭据，仅同步演出配置中的版本。

[地图 15/16 既有玩家视图](official-map/current-map15-map16-player-views-source-manifest.json)完整描述对应当前公共玩家和世界相机预制体；模型、排序、投影、适配及跟随参数一致时保留原载荷与元数据，分别记录当前对象及解码来源。

[鲸背岛既有地面与小地图目录](official-map/current-map16-ground-source-manifest.json)逐项对应完整原生层级与当前区域地址，仅投影当前瓦片调色板的颜色变化；其余原生字段及外部引用不变，依赖保留各自的当前来源凭据，沿用原有 GUID。

[地图 10 至 14 既有小地图区域目录](official-map/current-minimap-region-catalogs-source-manifest.json)沿当前官方区域表、资源清单和已接入预制体的当前来源维护，保留区域顺序、对象引用、目录载荷及元数据。

[既有小地图标记目录](official-map/current-minimap-marker-catalog-source-manifest.json)按当前资源清单与预制体来源逐项对应，保留既有逻辑路径、对象引用和载荷，不新增尚未使用的标记。

[伙伴通话奖励灰色标记附件](current-partner-got-gray-prefab-source-manifest.json)的完整原生层级和对象内容与当前来源一致；外部引用表变化仅涉及未使用项，保留原有载荷、图片绑定和资源身份。

伙伴既有红点的[目录定义](current-partner-tipdot-catalog-source-manifest.json)按当前官方构造器核对已安装条目及顺序，逐项关联[当前原生图](current-partner-tipdot-graphs-source-manifest.json)，保留原有空引用及加载身份。新增未使用定义不接入，同格式沿用原载荷。

[主城与伙伴的既有适配目录](current-home-partner-adapter-catalogs-source-manifest.json)逐项关联当前预制体、配置、文案及音效载荷，并核对音效事件与实际本地文件的对应关系。奖励条目的原始 GUID 沿当前官方清单保留，目录版本与加载约束配套同步；同格式沿用已有字段、顺序和资源标识，历史安装器不得覆盖当前目录。

[补充的完整输入相同预制体](current-additional-identical-prefab-inputs-source-manifest.json)覆盖既有餐桌剧情碰撞体、玩家立绘摄影棚、小地图筛选条目及小推车外观。当前完整官方包与历史转换输入的 MD5、SHA256、长度相同，原生根对象与完整层级相符时保留安装载荷和 GUID；外部素材及业务规则继续独立维护来源。

[玩家立绘摄影棚的既有数据](current-portrait-studio-data-source-manifest.json)完整比较当前类型解码后的层级组件、摄影参数及已安装投影，沿实际精灵引用核对当前载荷。字段一致时保留配置、序列化格式和元数据，仅同步层级目录的来源版本；角色、外观和运行规则继续分别维护来源。

[既有快速挂机、床窗口与家具修复目录](current-home-hangup-adapter-catalogs-source-manifest.json)逐项关联当前预制体、规则、文案、图片与完整分层音效；图片按当前显式资源地址及原始 GUID 解析，音效事件绑定完整混音，家具图标按当前官方枚举与预制体地址对应。相同格式保留既有字段、顺序和加载身份，不扩展未使用资源；运行代码及其他目录分别维护来源。

[既有伙伴卡片与赠礼图片目录](current-partner-card-gift-catalogs-source-manifest.json)按当前资源地址、精灵对象、字体配置和本地化文本同步来源；本地引用沿各自的当前载荷凭据关联。相同格式保留图片选择、消费者、资源标识和已确认的联动暂停范围，不补转换未安装图片；所属界面及业务规则继续分别维护来源。

[伙伴详情既有演出素材目录](current-partner-detail-presentation-catalog-source-manifest.json)沿历史地址和当前官方 GUID 关联已安装的立绘、背景、冒险图标、设置及地区配置，保留用户确认的同角色图片替代。依赖和所选文案均对应当前来源时保留原目录载荷；所属界面及业务规则分别维护来源。

[伙伴既有卡片与共用条目](current-partner-secondary-prefabs-source-manifest.json)按历史安装身份及原生根对象核对当前完整层级、字段与实际引用目标，覆盖卡片、详情属性条目组、通话回放条目及星神卡片组。完整内容与格式相同时保留载荷、GUID 和节点编号；外部素材与运行规则继续分别维护来源。

[星神既有加载目录](current-partner-star-god-catalog-source-manifest.json)沿当前伙伴规则、星神与地区图片表关联原有角色定义、立绘和结识物品图标，并核对官方中文文案及当前图片地址。依赖与字段一致时保留原载荷、条目顺序与资源身份，不扩展未使用的角色或图片。

[伙伴主窗口](current-partner-panel-prefab-source-manifest.json)按当前完整原生层级移除已取消的泛光组，保留其余完整字段、引用、已接入的角色适配与资源身份。格式变化经名册、空通话页与星神页切换、窗口动画、关闭重开、功能限制回退、红点显示及作用域释放验证；角色预览与已记录通话的完整播放分别维护验证范围。

[伙伴主窗口加载目录](current-partner-panel-adapter-source-manifest.json)关联已替换的当前窗口、既有官方中文及对应事件的完整本地音效载荷；内容和格式一致时保留原字段、资源引用与加载身份。

[伙伴既有输入对话框](current-partner-input-dialog-prefab-source-manifest.json)完整迁移当前原生布局、分隔线及组件结构，沿用既有节点与加载身份，实际依赖复用已安装的当前精灵。对象引用沿 Unity 原生内联格式序列化；结构变化通过隔离 Unity 导入、实际输入显示、提交、重置、取消、重新打开及渲染检查后安装。字体缓存只在隔离验证工程中生成，不覆盖用户缓存。

[伙伴输入窗口的既有目录](current-partner-prompt-catalog-source-manifest.json)逐项关联当前输入对话框、遮罩及文案；目录只包含资源引用，保留原有字段、载荷及加载身份。原生预制体的结构验证沿所属凭据维护。

[主城既有屏幕框架](current-home-screen-frame-source-manifest.json)按当前 MainCanvas 重新投影已安装的屏幕、安全区和边框节点，完整比较组件字段及有序引用；等价精灵别名沿实际原生对象与当前载荷对应。投影相同时保留原文件、GUID 和本地对象编号；[屏幕框架目录](current-home-screen-catalog-source-manifest.json)沿当前投影保留既有引用，不转换未安装的功能子树。

[既有主城剧情角色组与任务奖励附件](current-home-story-reward-prefab-graphs-source-manifest.json)逐项对应完整历史输入、当前原生对象图及实际引用；对象字节和引用目标一致时保留本地投影、子树父级适配及加载身份。历史输入只用于核对原转换，不切换当前替换来源；[角色组目录](current-home-story-character-catalog-source-manifest.json)和[奖励附件目录](current-home-task-attachment-catalog-source-manifest.json)逐项关联当前预制体与原始资源地址，保留原有配置和加载标识。外部素材及脚本分别维护来源。

[补充的既有界面子树与剧情预制体](current-recovered-subtree-prefabs-source-manifest.json)沿已记录原生根节点或实际安装模板子树核对完整历史输入、当前对象字节和有序引用表，并核对安装层级的对象类型、节点名称及范围。内容一致时保留已有投影、GUID 与节点编号；引用索引使用当前官方字段解析后分别对应新旧外部表，避免按缓存路径推测对象身份。对象图变化、外部素材及运行规则继续分别迁移。

[既有预制体的完整字段对应](current-reindexed-recovered-prefabs-source-manifest.json)沿历史根对象、GUID 别名或明确的模板子树定位，完整解码新旧对象并按实际引用表对应目标。层级、完整字段和浮点位级数值一致时保留原有投影及资源身份；结构或字段布局变化分别迁移，不按引用编号差异判断资源更换。

[主城既有下载入口与固定任务槽](current-reindexed-home-subtrees-source-manifest.json)逐个完整解码新旧原生对象，按实际外部表还原引用目标，并保留浮点位级差异的判定。字段、数值及目标一致且仅引用编号重排时，保留现有模板投影、父级适配、GUID 和节点编号；外部载荷及运行规则分别维护来源。

[既有数量滑条](current-home-count-slider-source-manifest.json)同步当前原生文本格式字段，复用已迁移的共用数量控制器并保留其余完整字段、引用和资源身份。历史字段布局以已安装投影、当前官方类型描述及完整原始字节对应核对；格式变化经加减、拖动、边界、长按加速与取消、按钮组回调和释放验证。完整购买窗口与存档事务分别核验。

[既有家具剧情对话框](current-home-story-dialog-prefab-source-manifest.json)沿完整当前原生对象图同步组件结构，移除新版已删除的根泛光组件，保留其余节点、字段及实际引用。结构变化须通过隔离 Unity 的对白、立绘、语音顺序、输入遮挡、选项分支及关闭释放检查，并查看实际渲染后安装；隔离字体缓存与验证工程附属文件不写回运行资源。

[既有主城场景指引](current-home-scene-guider-source-manifest.json)按当前原生对象标识恢复已安装子树，同步粒子尺寸、旋转、网格及翻转设置，保留节点编号、加载身份和父级适配。材质与精灵沿实际共享引用复用当前载荷；共享纹理可按完整字段与嵌入像素逐项对应当前转换。只补转换已有特效实际新增引用的网格；对象集合与序列化格式一致时直接替换，不扩大到未安装的主画布功能。

[主城既有昼夜预制体](current-home-environment-prefabs-source-manifest.json)沿完整层级、组件顺序、严格字段解码与浮点位值对应当前来源。原生场景及脚本编号变化以真实层级和完整脚本记录归一；保留相同内容和格式的既有载荷、GUID，以及根节点分离和镜头跟随接线。时间轴、月相与外部素材依各自来源维护。

[挂机窗口既有修复与成功提示副本](current-home-hangup-repair-prefabs-source-manifest.json)按当前原生组件列表移除旧泛光组，其余完整字段、实际引用、GUID 及本地音效适配保持一致。格式变化经隔离 Unity 的原生指针、费用分支、通知顺序、家具图标与收益行、遮罩和动画及实际渲染检查；完整主城和真实修复事务仍由所属流程验证。

[主城背景既有星光渲染器](current-home-backdrop-mesh-particles-source-manifest.json)沿完整原生对象图、已更新的标量字段及实际网格引用同步当前模式与翻转，仅恢复其两个必需网格的完整原生字段和缓冲。背景层级、现有资源身份及其余字段保留；渲染方式变化经隔离 Unity 的真实网格导入、全部目标粒子的发射与几何、背景曲线和实际画面检查。太阳、云山与完整主城组合分别验证，不由该凭据覆盖。

[主城已安装的主／UI 相机及 UI Volume](current-home-camera-prefabs-source-manifest.json)按完整层级、严格字段解码、浮点位值、实际脚本描述和相机栈引用对应当前来源，并单独核对 UI Volume 的 profile 与 Bloom。重排的场景上下文按唯一完整层级对应；相同内容和格式沿用原载荷、元数据及本地相机、音频与父层级适配，完整场景接线分别维护。

[既有快捷购买窗口](current-home-quick-buy-window-source-manifest.json)同步当前完整层级、普通／强化选项、内嵌数量滑条字段及实际外部引用，保留原有加载身份与兼容适配。选中动画、精灵和字体沿已有当前来源复用；仅转换两个选项实际新增依赖的物品图像及其纹理。运行组件与购买组规则取当前官方客户端及通用代码，主城与祈愿入口共享原子购买计数、持久解锁状态及既有请求去重标识；结构变化须经隔离 Unity 的原生输入、真实存档事务和实际渲染检查后安装。

[主城既有顶栏与货币窗口目录](current-home-currency-catalogs-source-manifest.json)逐项关联当前完整资源凭据，核对货币类型枚举、官方物品编号及音效事件到实际音频的映射。目录字段、顺序、资源引用和 GUID 保持原样；格式变化的窗口及运行适配由各自凭据验证，不随目录核对转换未使用资源。

[主城既有玩家信息与状态面板目录](current-home-player-catalogs-source-manifest.json)关联当前预制体、父级布局、文案、精灵及音频，保留原有资源地址和有序引用。字体缓存条目及默认选择逐项对应当前完整字体配置，实际选用字体核对配置中的摘要与长度；目录及格式保持原样，不转换未选用的字体。

[主城既有环境、背景与剧情目录](current-home-scene-catalogs-source-manifest.json)关联当前完整资源凭据，并逐项核对昼夜长度、月相编号及官方图片地址、背景动画名称、剧情语音事件与实际音频。餐桌剧情位置沿当前家具、房屋及场景挂点的完整父级变换核对，保留原生创建器的可选偏移分支；隐形遮罩沿当前默认窗口容器按类型选取，完整字段、脚本标识及父级上下文一致时保留已安装投影。目录和遮罩内容、格式及加载身份保持原样，完整场景表现与运行规则分别验证。

[既有全局剧情遮罩](official-map/current-story-mask-prefabs-source-manifest.json)按完整当前原生对象图保留相同内容和格式的 `StoryMask`，并从 `Mask` 删除新版已移除的泛光组及注册组件。其余严格解码字段、规范化引用、对象身份及既有当前素材依赖保持一致，不转换未使用资源；结构变化经隔离 Unity 的圆角镂空、中文提示、射线过滤、目标跟随、注入点击、重开与释放及实际渲染核验。

[既有地图雷达提示](official-map/current-map-radar-prefabs-source-manifest.json)关联秒杀、组合、费用提示及其已使用的字体副本和淡出动画；完整原生对象载荷、严格字段解码与实际引用均对应当前来源。字体沿历史转换保留独立实例，所选 TTF 核对当前配置的摘要及长度，材质、图集、动画和动态精灵复用已有当前凭据。内容和格式一致时沿用载荷、元数据与本地适配，不新增未使用资源。

[既有外观动画规则与目录](battle-animation/current-appearance-animation-catalogs-source-manifest.json)将两份命名规则、角色与伙伴动画器目录对应当前原生配置、官方地址及完整控制器凭据。命名行逐字段一致；目录沿实际原生对象核对，保留历史适配编号及通用模型别名，不按文件名编造新的编号关系。已有载荷、顺序、格式与加载身份保持一致，不转换额外资源。

[既有结算、活动与家具剧情字体副本](current-existing-font-copies-source-manifest.json)按严格当前字体字段、浮点位值、完整初始字形表及实际材质／图集引用关联当前来源；依赖须具备匹配实际原生对象的完整当前输出凭据。仅将历史空 YAML 标量按 Unity 空字符串解释，保留相同载荷、各模块的独立字体与图集、资源标识及外部字体服务，不转换未使用字体。

[既有竞技场与魔王结算目录](current-result-asset-catalogs-source-manifest.json)逐项核对当前原生音效事件、实际音频输出、竞技场停止／淡入淡出／目标设置，以及结算资源到完整当前凭据的引用。只停止声音的事件沿相同完整音频库关联；目录内容、顺序、事件编号、格式及加载身份保持原样，不重复转换音频或扩展未使用资源。

[既有战斗头像目录](battle-hud/current-battle-portrait-catalogs-source-manifest.json)逐项对应已接入幻兽与怪物的编号、当前官方图片地址、原生精灵及已安装的完整当前输出凭据；PNG 纹理引用修正沿有哈希约束的父级精灵记录关联。保留目录顺序、资源身份、图片与导入类型，不新增头像或转换未使用资源。

[小地图面板既有索引](official-map/current-minimap-panel-data-source-manifest.json)从当前原生表按完整官方构造器读取已有地图及标记行，同步可见范围和描述键，保留已安装行的身份、顺序及字段结构。图标沿完整当前输出凭据核对，画布缩放参数对应当前原生组件；不加入未使用的新行或图片，同格式直接替换，章节宿主与本地化服务另行维护。

[职业界面既有武器图集与高清加载器](profession-ui/current-weapon-loaders-source-manifest.json)按严格当前原生字段同步完整材质顺序、占位映射及原始元数据；保留载体、GUID 与已有独立素材实例。材质和占位纹理须引用同一 Unity 对象，新映射仅复用已安装且有完整当前输出凭据的素材，不扩展实际高清贴图或转换未使用资源；字段格式一致时直接替换。

[活动页与排行榜的既有武器加载器](daily-challenges/current-weapon-loaders-source-manifest.json)及独立图集按严格当前原生字段同步材质顺序与高清映射；原有映射按官方目标／染色 GUID 对关联，材质和占位纹理须逐项匹配实际当前原生对象与完整输出凭据。保留各页独立素材、提取别名、空元数据及载体格式，仅复用已有当前依赖，不转换未使用贴图；同格式直接替换。

[既有武器资源目录与职业外观管理器](current-weapon-resource-catalogs-source-manifest.json)核对严格当前管理器字段、实际着色器与材质依赖、原生加载器及图集，以及每项已接入高／低清贴图的官方 GUID、直接引用或动态 Resources 地址。目录内容、顺序、载荷、资源身份及尚未绑定的范围保持原样，不转换额外贴图；内容和格式一致时直接沿用。

[既有角色场景动作目录](battle-animation/current-scene-motion-catalog-source-manifest.json)按每行性别、动作名及原始模型动画包解析当前实际 AnimationClip 子对象，并与对应的完整当前输出凭据绑定。保留已有目录顺序、载荷、GUID 及加载入口；不将控制器子对象名称误作独立官方地址，不扩展尚未使用的动作。内容和格式一致时直接沿用。

[既有怪物外观选择目录](battle-animation/current-monster-appearance-catalog-source-manifest.json)核对完整当前渲染器和材质属性组件字段、实际节点路径、骨骼／图集关系及原生加载器配置；直接复制网格的分支另核对复制节点与替换材质。所有既有素材引用均关联完整当前凭据，材质按实际原生对象身份匹配，保留目录载荷、顺序、低清默认值及资源身份，不转换未使用怪物或进行同格式运行验证。

[既有伙伴外观选择目录](battle-animation/current-partner-appearance-catalog-source-manifest.json)按实际当前实体预制体核对完整材质属性及各部件外观组件字段、层级路径、目标渲染器、启用状态与原生骨骼／图集／加载器关系。各材质匹配实际当前原生对象，所有既有资源引用须具备完整当前输出凭据；保留历史适配编号、各部件、目录格式及 GUID，不转换未使用伙伴，内容与格式一致时直接沿用。

[既有活动怪物图标资源目录](daily-challenges/current-activity-monster-catalog-source-manifest.json)按当前官方地址及贴图 GUID 核对实际原生对象、直接引用和动态 Resources 路径。预制体沿有哈希约束的父级输出凭据关联，整包相同的资源核对当前完整包身份；保留已有六个怪物、图集别名、素材实例及目录载荷，不转换额外资源，内容和格式一致时直接沿用。

[既有伙伴详情角色资源目录](current-partner-detail-actor-catalog-source-manifest.json)将直接引用和 Resources 动态地址关联当前官方配置、加载器、预制体及贴图 GUID；每个图集提取别名对应唯一既有当前图集副本。实际原生身份按完整输出凭据、受哈希约束的父级记录、原生对象摘要或完整包摘要及对象编号核对；保留目录顺序、别名、素材实例和加载范围，不转换未使用伙伴，内容和格式一致时直接沿用。

[既有技能内嵌 3205 Mecanim 资料与目录](battle-animation/current-embedded-mecanim-catalogs-source-manifest.json)按严格当前字段、实际层级及控制器图关联现有清单、图集、低清加载器和资源目录；材质逐字段及浮点位值核对，实际引用和动态贴图使用完整当前输出凭据。现有技能图资源沿其完整当前迁移记录复用，着色器仅允许保留既有命名空间差异且完整程序相同；读取兼容标签和历史来源记录保留，当前真实输入另行记录。内容和格式一致时保留载荷，不转换额外资源。

[既有 Windows 音频 SDK 与 DSP](battle-animation/current-wwise-windows-sdk-source-manifest.json)保留独立厂商平台来源，沿最新固定 APK 的完整音频引擎摘要及实际 ARM64 版本 getter 对应相同 SDK 构建。厂商清单、原始包及所需 DLL 逐项核对摘要，现有 PE32+ AMD64 载荷、GUID 和 Profile／Release／DSP 导入分工保持原样；Windows ABI 适配、游戏设置、音频包和路由分别维护，不扩展 SDK 资源或进行同格式运行验证。

[既有全局与 Windows Wwise 初始化设置](battle-animation/current-wwise-windows-settings-source-manifest.json)从固定当前 Launch 包的 WwiseGlobal 读取完整严格字段并沿实际引用选择 Windows。AOT 类型描述通过固定 APK 元数据摘要及描述文件输出摘要核验，仅用于反序列化；运行脚本仍沿厂商 SDK 来源。所有嵌套参数、属性列表及浮点位值与已有配置一致，保留 Windows 平台投影、空字符串写法、GUID 和载荷，不接入额外平台，同格式直接沿用。

[全量 `catalog.json` 当前来源审计](current-catalog-sources-audit-manifest.json)逐项记录 Unity 目录的载荷摘要、旧版本标签和当前来源凭据。已切换到 911 的目录同步修改目录自身及引用凭据；目录内仍保留旧标签的条目不得视为完成，需继续迁移其已有旧资源并更新配置与文档。

[当前伙伴战斗目录](battle-animation/current-native-partners-catalog-manifest-source-manifest.json)已将 NativePartners/catalog.json 及其当前引用凭据切换为 911_156995；伙伴模型、外观、骨骼、附件、动画与角色视图沿各自当前来源维护，保留已有目录范围和 GUID。
[既有地图路障原生预制体](npc-assistance/current-roadblock-native-prefabs-source-manifest.json)逐对象核对当前完整层级载荷、严格字段和实际 CAB／对象编号；仅外部引用表重排时比较解析后的真实目标。现有投影按历史生成摘要核验，外部素材使用各自完整当前输出凭据，运行与精灵加载适配代码独立维护。保持八个既有预制体的载荷、GUID 和局部编号，不转换额外资源，同格式直接沿用。

[既有路障弹窗图标](npc-assistance/current-roadblock-dialog-icons-source-manifest.json)沿实际历史包与当前来源比较完整严格层级字段及真实引用；对引用表重排保留原投影。精灵使用当前完整输出凭据，并核对 PNG 单精灵导入身份；保留五个已有图标、局部编号和 GUID，不扩展界面资源，同格式直接沿用。

[既有路障显示目录](npc-assistance/current-roadblock-display-catalog-source-manifest.json)沿完整当前输出凭据核对五组显示与图标、背景及激活音效，区域标签和背景映射以当前原生配置表为准；背景同时对应实际当前 Sprite。目录中的历史版本字符串为现有运行入口兼容标签，实际资源输入另记当前来源；保留载荷、引用顺序与 GUID，不扩大范围，同格式直接沿用。

[既有魔神结算与活动 RT 怪物清单和目录](battle-animation/current-rt-monster-catalogs-source-manifest.json)沿完整当前素材输出凭据核对渲染器、骨骼、变换链、动画、材质、贴图和网格副本的全部已用字段与实际引用。骨骼统计、附件类别及图集页由现有完整当前数据包核对；公共外观配置只选择已有低清加载器，着色器复用当前程序。历史读取标签和提取来源保留为兼容资料，真实当前输入另记，不扩展怪物范围，同格式直接沿用。

[既有共享 TipInfo1 预制体](npc-assistance/current-shared-tip-info-prefabs-source-manifest.json)沿经摘要核验的完整历史包比较当前全部层级字段与实际引用；保留地图道路、活动页和排行榜现有投影及独立字体实例。公共战斗字体的并发字形缓存按独立来源维护，本凭据只约束其引用身份，不认证或改写缓存；其他外部素材沿各自当前凭据关联，内容及格式一致时直接沿用。

[既有活动与排行榜骨骼包装](daily-challenges/current-activity-actor-wrappers-source-manifest.json)将武器页面引用补齐到当前骨骼包和加载器，新增引用复用项目已迁移的当前占位素材；既有页面的私有素材引用不变。NPC 包装只核对原有页面子集及选定动画，不因当前主图集增加其他 NPC 而转换资源；默认混合、实际骨骼与图集身份沿严格当前字段核对，保留序列化结构、GUID 和读取兼容标签，同格式直接替换。
