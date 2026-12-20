# Tests 测试

项目测试目录，扁平布局——按版本线 + 横向族组织（见下「测试组织」）。

## 运行测试

### 最小测试（文档 lint 或纯单元测试）

只需安装项目与 dev 依赖，不需要数据、optimizer 或浏览器：

```bash
uv pip install -e ".[dev]"
.venv/bin/python -m pytest tests/docs/test_doc_lint.py -v
```

### 全量回归

完整配置步骤与常见问题见 [`docs/development_environment.md`](../docs/development_environment.md)。

本地与 CI 共用同一个环境准备脚本。它会安装项目依赖、从 GitHub Release 恢复固定数据快照、生成模板、安装 pinned optimizer、DSH 和 Playwright：

```bash
bash scripts/setup_test_env.sh
.venv/bin/python -m pytest tests/ -q -rs
```

本地已有完整数据时默认复用；需要强制从 Release 刷新时运行 `TEST_ENV_REFRESH_DATA=1 bash scripts/setup_test_env.sh`。CI 每次都会从 Release 恢复快照。缺依赖导致的 skip 是环境诊断信息，应先检查环境而不是直接接受。

## 文档 lint（tests/docs/test_doc_lint.py）

把 `sim_schema/docs` 全部章节当代码做机械全量检查——文档即代码，全量、机械、无语义判断。
闸按编号组织（编号见下表；部分闸拆多个测试函数，数量以现场 `pytest --collect-only` 为准）：

| # | 闸 | 检查内容 | 失败时怎么办 |
|---|----|---------|-------------|
| 1 | 表达式闸 | 文档所有表达式字符串过 ast 白名单解析 | 表达式写错或白名单缺函数，改文档或 `sim_schema/expression.py` |
| 2 | effect_type 闸 | 用法命中声明清单（05 + 17/19/23 章） | 新 effect_type 要先在 05 章声明 |
| 3 | 触发器闸 | trigger/hook 事件名命中 §4.8 + §23.4 清单 | 新事件先改 §4.8/§23.4 |
| 4 | 公式闸 | 01_formula 顶层公式的标识符有 parameters 定义 | 缺定义补 parameters |
| 5 | 命名残留闸 | 已退役标识符 0 命中（豁免修改记录/废弃语境） | 退役清单在测试文件 `RESIDUE`，改名后把旧名加进去 |
| 6 | 镜像闸 | 同名公式跨文件逐字相等（归一化） | 登记在 `MIRRORS`；改公式必须两边同步 |
| 7 | 公式↔表格闸 | 伤害类型：公式乘区 = 02 生效表行 = §1.9 矩阵列 | 三处必须同增同减 |
| 8 | 引用闸 | 文档间 §X.Y 引用解析到真实章节 | 改章节号时全局搜引用 |
| 9 | 算术闸 | a) 遗器副词条三档对原始数据；b) EHR 断点表按公式重算 | 数值按公式重算后改表 |
| 10 | 索引闸 | README 索引清单 ↔ 磁盘文件双向一致 | 加/删章节文件后更新 `docs/README.md`、`sim_schema/README.md` |
| 11 | 边界闸 | AGENTS.md 模块边界表 ↔ 闸门配置 ↔ 实际 import 三向一致 | 越界 import 改代码；新增合法边改 AGENTS.md 表 + `BOUNDARY_ALLOWED` |
| 12 | 同步闸 | README `<!-- module-boundaries -->` 标记区 == AGENTS.md 边界表 | 改表只改 AGENTS.md，把该节表格同步进 README 标记区 |
| 13 | rulebook 镜像闸 | `sim_schema/rulebook.yaml` ↔ 01_formula 公式/乘区逐字一致（双向）+ rulebook 表达式过白名单 + break_effects 逐元素字段级镜像 | 改公式/击破效果两边同步（rulebook 为可执行唯一来源，01_formula 为文档镜像） |
| 14 | 词表闸 | §22.4 函数表"已实现"集 == `sim_schema/expression.py` 白名单（EFFECT ∪ FORMULA），"未实现"集与之不交 | 改白名单只改 expression.py；§22.4 新登记函数必须标状态 |
| 15 | terminology 乘区键闸 | terminology.yaml"伤害乘区"键 ⊆ rulebook zones ∪ 公式标识符 | 乘区键改名先改 rulebook（唯一来源），terminology 跟随 |
| 16 | 事件契约闸 | §23.4 表"状态"列 ↔ `sim/bus.py` DEFAULT_CONTRACT（已登记集 == 契约 − §4.8 生命周期表；未登记集与契约不交；契约每个键必须在 §23.4 已登记行或 §4.8 表登记） | 改契约只改 bus.py；§23.4 新事件行必须标状态；生命周期事件（on_turn_start 族）归 §4.8 表 |
| 17 | 遗器词条镜像闸 | `rulebook.yaml` relic_affixes 段逐值 == pipeline 词条数据重算（`calc_relic_main/sub_affix_values`）；键集与编译器 `_AFFIX_FIELD` 词表互锁 | 数值漂移按重算结果改 rulebook；词表增删三处（rulebook/_AFFIX_FIELD/闸 `_AFFIX_ID2PROP`）同步 |
| 18 | 公共基建单一来源闸 | 路径根（`repo_root`/`data_root`/`repo_data_dir`）与 `.env` 解析只许住在 `common/`：全库扫描禁止其它模块重新定义；另钉 `common/` 零项目依赖 | 重复实现删掉、改 import `hsr_nous.common`；`common/` 不许 import 项目模块 |
| 19 | 生产写保护闸 | tests/ 调生成器 `write_*_template` 必须显式 `out_dir=`（缺省写生产 `data/sim_templates/`） | 给调用补 `out_dir=` 指向测试隔离目录——写生产会覆盖标注层 |
| 20 | import 有效闸 | 全库 `hsr_nous.*` import 必须解析到磁盘真实模块（合法模块集现场推导，无人工清单） | 导入路径拼错/模块删搬后漏改 |

```bash
pytest tests/docs/test_doc_lint.py -v
```

原则：能写成闸的规矩就不要只靠口头约定。新增"文档必须遵守"的硬规矩时，优先加闸。

## 测试组织

按版本线组织：`test_engine_v01`（直伤闭环）→ `test_engine_v02`（击破/敌动/波次）→ `test_compile`（编译层）→ `test_modifier_v04`（modifier 完整版）→ `test_template_gen` / `test_enemy_template`（模板生成+全量冒烟）→ `test_state_machine_v06`（形态机）→ `test_multitarget_v07` / `test_policy_v07` / `test_multihit_v07`（多目标/策略/多段）→ `test_montecarlo_v08` / `test_perf_v08`（方差/性能看守）→ `test_*_v09` 族（`test_hit_chain_e2e_v09` 命中链 / `test_hit_energy_v09` 受击回能 / `test_shield_v09` 护盾 / `test_survival_v09` 生存 / `test_compile_merge_v09` 编译合并）→ `test_taunt_v10`（嘲讽）→ `test_cycle_v11`（轮次）。实验层专项：`test_montecarlo_experiment`（终止 survival/wipe、结果分类器、指标族、CSV、版本指纹四件 e2e 钉）。

版本线之外的横向族：hook DSL 与模板 e2e（`test_hook_dsl` / `test_ruan_mei_template` / `test_tribbie_template` / `test_phainon_*` / `test_thanatoplum`——手工模板真身在 `data/library/`（机制库正典根，git 追踪），测试编译经 `template_roots=TEST_TEMPLATE_ROOTS` 注入（正典根优先于 data/sim_templates 生成根，见 `tests/template_materialize.py`））、`test_execution_frame_v26`（执行帧语义钉：写后读三层链/跨事件链/提交跨执行可见/回滚丢弃/嵌套隔离+提交合并/roll 首采后续零消耗（RNG 流位置断言）/condition 读未绑定拒绝/同 seed 存档回放逐字段全等——裁决卡 `designs/DECISIONS.md` #26，文档锚 23_event_hook_system.md §23.15）、`test_caveats_channel`（近似置信度通道三层钉：caveats 词表闸/编译聚合/结果附带+确定性无关钉）、`test_extract_caveats`（提取脚本 `_classify` 规则闸钉：空账/完成陈述不误提、真挂账不误杀）、`test_save_restore`（真·全状态存档与恢复两层钉：三编队 roll+expected 世界线全等（含 JSON 落盘往返/转波后存档/累积队列非空时刻）+ 完备性闸（存档字段策略表 ↔ dataclasses 反射、引擎/调度器/管线/hooks 字段「存档∪豁免」二分））、`test_doc_lint`（文档闸，见上）、`test_pipeline*` / `test_crosscheck_optimizer`（数据管道与对拍）。`scheduler_debug.py` 是调度器调试辅助（行动条预览/快照，纯测试消费的白箱视图，不是测试文件，pytest 不收集）。

脚本化世界线由 `test_scripted_worldline`（固定随机序列、普通行动/终结技窗口/目标严格回放、连续插入、耗尽与未消费错误、随机与窗口游标存档恢复）覆盖；真实黄泉队全决策轴与后续 research 验收共用 `tests/_worldline_builders.py`，不新增 YAML fixture。`test_policy_scripted` 钉逐回合策略兼容，`test_save_restore` 钉既有存档完备性，`test_taunt_v10` 钉随机值 0 不得选中零权重单位。该能力只验证模拟器内声明轨迹，不作为官方概率或实战稳定性证据。

研究后端横向族：`test_research_schema` / `test_research_protocol`（mechanism/configuration 契约组合、override 冻结与固定协议）、`test_research_core_artifacts` / `test_research_core_runner`（YAML/build.json variant、两臂 policy 指纹、只读 store 与真实 64 局证据）、`test_research_core_kernel`（Fraction 统计与固定 bootstrap golden）、`test_research_core_claims`（独立重算及 accepted/rejected/inconclusive/stale）、`test_research_core_e2e`（停云 mechanism、黄泉速度鞋/攻击鞋、白板四人队缇宝/赛飞儿 configuration 的 schema v2 报告、动态 flags、描述性 actor_damage、伪造拒绝与下钻）、`test_research_core_execution`（完整生命周期、第三局取消、resume 只补 61 局、cache 不调用 runner、replay 幂等、失败保留及 history/revision 持久化）、`test_research_worldline`（worldline-v1 单世界线证据链：契约闸、黄泉队 scripted 世界线验收、幂等重跑、失败保留、读时篡改拒绝与身份公式）、`test_worldline_lineage`（世界线派生 lineage：derived_from 形状闸、派生继承/覆盖 happy path、读时父链校验——父缺失/哈希断链/自环拒绝、失败父代修复派生）、`test_research_permissions`（默认禁用、路径/凭证边界、submit_claim 的 contract/trial_id/claim 三通道、伪造拒绝与状态返回）、`test_research_web`（DeepSeek Search/Fetch 的 mock 检索、域名白名单、完整结果集、预算持久化、重试与 SSRF/重定向防护，不真实联网）、`test_research_mcp`（真实 stdio MCP、完整模拟、报告与伪造拒绝）、`test_agents_dsh`（隔离进程、超时清理、工具 guard 与宿主复核）和 `test_agents_dsh_live`（真实 DSH/MCP/模拟 + 回环 Messages 服务，不访问真实模型凭据）；ACP 聊天桥由 `test_acp_client`（进程内假对端：握手/会话生命周期/prompt 在途泵 update/取消/错误映射/aclose 清理，外加真 `dsh --profile acp` + 回环 OpenAI mock 的 hermetic live 用例）和 `test_chat_server`（假对端注入 + TestClient：建会话/prompt/SSE 事件序/取消/list）覆盖。多候选横向族：`test_candidate_set`（候选校验、完整执行、dev 排名、holdout 修正、失败保留、确定性与伪造拒绝）、`test_candidate_mcp`（候选 MCP 与报告读取）、`test_agents_candidates`（宿主关联与候选 CLI）和 `test_agents_candidates_live`（真实 DSH 多候选调用）。自然语言候选提案由 `test_candidate_proposals`（白名单生成、真实 MCP、多字段 edits 与 action_value 独立确认）、`test_agents_candidate_proposals`（宿主身份关联与篡改拒绝）和 `test_agents_candidate_proposals_live`（真实 DSH 提案调用）覆盖。后台任务由 `test_candidate_tasks`（独立 worker、取消恢复、异常退出与通知）、`test_candidate_task_mcp`（MCP 任务链）和 `test_agents_background`（DSH 后台提交与宿主复核）覆盖。只读研究台由 `test_research_workbench`（真实 API、证据链与世界线列表/详情/失败/lineage）、`test_research_workbench_ui`（Node 图表/转义/空态/世界线深链/面板路径/事件回合映射/Selection 契约）和 `test_research_workbench_e2e`（Chromium 任务、图表、报告、原 sim.web 世界线面板、事件回合跳转与 Selection 下钻）覆盖。共享纯 Python 构造件 `tests/_research_builders.py`，不新增 YAML fixture。文档一致性另有两道机械闸：`test_doc_lint` 的 research/schema/README ↔ docs 双向索引，以及 `test_research_protocol` 的 02_protocol.md ↔ PAIRED_V1 参数镜像。权限与反伪造规范见 `research/schema/docs/07_permissions.md`，其中明确区分当前实现与目标态，未实现能力不纳入回归通过声明；候选集与提案规范见 `research/schema/docs/09_candidates.md`、`10_candidate_proposals.md`，后台任务见 `11_async_tasks.md`，只读研究台见 `12_workbench.md`。

## 修改记录

- 候选任务终态/终局事件竞态：终态迁移与终局事件在状态锁临界区内写入，`wait` 同锁读取并幂等恢复缺失事件，MCP 测试轮询跨轮累计并等待终局事件。
- 任务节点/谓词长尾族收编：`test_enemy_ability` 扩长尾钉——DamageStance→reduce_toughness（含引擎级削韧落地）/弱点植入+韧性锁+清除配对/SetResilience 受击表现/PerformDelayExecute 两态/表现类 IGNORED 零成本钉/逐型拒因钉；谓词族语境门控钉（当前技能名/类型/伤害属性/弱点持有/UniqueID 静态支）
- 被动事件族收编：`test_enemy_ability` 扩被动通道钉——真实样例（Kafka Passive01 双触发挂载/BGM LevelEntity 显式拒、AML Minion02 击破回调 on_break 映射、Lesser Sting 亡语钩按事件选取）+ 手工样例（OnHPChange 无载体显式拒/纯表现忽略、双触发互斥、OnListenModifierDispel 映射结构、引擎级 on_battle_start 挂载生效钉）；`_is_passive_row`（SkillType=Passive）修正顺带消除"主动技能不存在"假拒因
- 执行帧期 2/3（编译器翻译）：`test_enemy_ability` 扩真实样例钉——SW_Boss_00 概率分支 bind_roll 结构/写后读 effect 级守卫、Cocolia IF_02 Switch 活读守卫与 AddValue 钳制表达式、RandomConfig 加权翻译/表现跳过/战斗级记忆拒收、Copying 自指翻译、事件域概率拒收、引擎级 roll/expected 两模式行为钉；三个"旧事件快照拒收"测试改写为活读翻译语义钉
- 新增横向族 `test_execution_frame_v26`（执行帧 #26 语义钉，见「测试组织」）

- 公共基座 `common/` 落地：路径根（`repo_root`/`data_root`/`repo_data_dir`）与 `.env` 解析统一收口——`pipeline/paths.py`、`sim_schema/templates.py` 的重复数据根解析、`llm`/`account` 的重复 `.env` 解析全部消除；`test_env_parity` 对拍闸退役，doc_lint 闸18 由「数据根镜像闸」改为「公共基建单一来源闸」（全库扫描盯防重复实现回潮 + 钉 `common/` 零项目依赖）
- 补登记闸 19（生产写保护闸，1a7ef51 引入；编号无闸 18——按测试文件实际编号）：tests/ 调 `write_*_template` 必须显式 `out_dir=`，缺省写生产 `data/sim_templates/`（标注层团灭事故见测试文件头注）
- 首行结构描述勘正：目录实为扁平布局（版本线 + 横向族，见「测试组织」），非与 `src/hsr_nous/` 对应
- 新增闸 17（遗器词条镜像闸）：`rulebook.yaml` relic_affixes ↔ pipeline 重算 ↔ 编译器 `_AFFIX_FIELD` 词表三向互锁
- 测试组织改为版本线索引（原"待补充测试"规划表过时删除——各模块均已有测试）
- 初始创建：目录结构占位
