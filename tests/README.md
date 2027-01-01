# Tests

按族分目录；共享件（构造器、环境闸、模板物化）一律 `tests/_*.py`，住在根。

| 目录 | 装什么 |
|------|--------|
| `sim/` | 引擎、编译、调度、机制原语、schema / 表达式 / rulebook、版本线回归、sim CLI 与 web |
| `templates/` | per-entity 模板 e2e（角色 / 光锥 / 遗器）与模板基础设施（生成 / 物化 / 校验） |
| `crosscheck/` | 与 hsr-optimizer 及手算的三方对拍 |
| `research/` `agents/` `ops/` `pipeline/` `account/` `llm/` `common/` | `src/hsr_nous/` 同名模块的测试 |
| `docs/` | 文档闸 `test_doc_lint.py`；测试套件自身的闸 `test_suite_lint.py` |

`test_enemy_*.py` 暂留根目录（另一条线在改），落完再进 `enemy/`。

## 运行测试

### 最小测试（文档闸 / 测试闸 / 纯单元测试）

只需安装项目与 dev 依赖，不需要数据、optimizer 或浏览器：

```bash
uv pip install -e ".[dev]"
.venv/bin/python -m pytest tests/docs/ -v
```

### 全量回归

完整配置步骤与常见问题见 [`docs/development_environment.md`](../docs/development_environment.md)。

本地与 CI 共用同一个环境准备脚本。它会安装项目依赖、从 GitHub Release 恢复固定数据快照、生成模板、安装 pinned optimizer、DSH 和 Playwright：

```bash
bash scripts/setup_test_env.sh
.venv/bin/python -m pytest tests/ -q -rs
```

本地已有完整数据时默认复用；需要强制从 Release 刷新时运行 `TEST_ENV_REFRESH_DATA=1 bash scripts/setup_test_env.sh`。CI 每次都会从 Release 恢复快照。缺依赖导致的 skip 是环境诊断信息，应先检查环境而不是直接接受。

## 规矩（tests/docs/test_suite_lint.py）

能写成闸的规矩不靠口头约定。违反即红；存量豁免清单 `_suite_lint_baseline.py` 只许减不许增。

| 闸 | 规矩 |
|----|------|
| construct | 对局构造（`CombatEngine` / `compile_encounter`）只许在共享件里调 |
| cross_import | 测试文件不得 import 别的测试文件 |
| shadow | 不得重定义从共享件 `tests/_*.py` import 的名字（本地定义会遮蔽 import） |
| jargon | 注释 / docstring / 断言消息不许内部黑话（过堂 / 收编 / 在案 / 勘正 / draft 误判） |
| docstring | docstring 里不许有表格、日期日志、过程清单 |
| dup_body | 不许复制粘贴测试体（跨文件、字面量归一化后同形） |
| dead | 无 `print(` / `# noqa` / 未用 import / 未用的模块级常数、辅助函数与类 |
| file_path | 不许用 `__file__` 推路径，走 `common.paths.repo_root()` |

尺寸（文件行数、测试长度）不出闸，只出软报告：`.venv/bin/python -m tests.docs.test_suite_lint`。

## 写新测试

- 放哪个目录看最上面的表；跨模块的横向族（模板 e2e、对拍）进对应目录。
- 构造对局用共享件（引擎直测 `tests/_builders.py`；模板 e2e `tests/_kit.py`），不要在测试文件里重新造构造器。
- 同一个断言体只换 ID 或数值，就改成一张表加参数化——复制粘贴会被 dup_body 闸拦。
- 「编译后直读产物」「纯面板」类断言进全族事实表（角色 `tests/templates/test_char_compile_facts.py`、遗器 `tests/templates/test_relic_set_stats.py`），不在各角色 / 遗器文件里重复写；带行为的断言留在各族文件。
- 断言消息写「期望 vs 实际 + 机制名」，不写内部流程编号。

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
