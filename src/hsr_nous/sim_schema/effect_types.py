"""hook effect_type 单一事实源：引擎已实现集合 + 编译期校验共用.

引擎 `sim/hooks.py` `HookRuntime` 的 `_h_<type>` 方法表（`_run_hook_effect` 经
getattr 分派）是本集合的唯一实现位（engine 留同名薄委托；test_doc_lint 的 G4 闸从
方法名派生实现集与本表双向核对）；
编译器（`sim/compile/build_compiler.py`）与引擎同读本文件——模板写未登记的
effect_type 编译期即炸（不允许静默吞）。文档侧登记见 `docs/05_effects.md` §5.2
（每个 effect_type 标注 已实现 / 待收编）。
"""

#: grant_extra_turn 的 queue_mode 合法值（05_effects §grant_extra_turn；编译期闸 + hooks 映射同读）：
#: insert（缺省）= 第 2 层额外回合队列；after_action = 「本回合不会结束」战技类，排在 insert
#: 队列之后；两者都不消耗 buff 回合数
EXTRA_TURN_QUEUE_MODES = ("insert", "after_action")

#: 引擎已实现的 hook effect_type（与 _run_hook_effect 分支一一对应）
ENGINE_EFFECT_TYPES = frozenset({
    "apply_modifier",    # 挂 modifier（dict 声明→物化）
    "remove_modifier",   # 摘除 modifier
    "absorb_modifier",   # 按名称吸收 modifier：累计层数入持有者资源并摘除
    "adjust_stacks",     # 层数增减（clamp [0, max_stack]）
    "deal_damage",       # 直伤（scaling_atk/scaling_hp 单行倍率）
    "barrage_damage",    # 右侧优先的连续攻击；重复目标追加 repeat_scaling_atk 段
    "random_choice",     # options 中随机执行一个 effect（expected 取首项）
    "break_damage",      # 击破伤害（通用 settle "break" 路由 × ratio）
    "trigger_break",     # 触发完整击破链（复用 _trigger_break；damage_type + ignore_mute_break 尊重 MuteBreak）
    "trigger_dot",       # 强制结算目标 DoT（卡芙卡族；不消耗 duration，on_dot_retrigger 照发；
                         # scope="all"（缺省全结）/"self"/modifier_id + dot_element 属性窄化可选；
                         # ratio=引爆比例（缺省 1.0——「立即产生原伤害 X%」族，卢卡 111104 首实例））
    "adjust_duration",   # modifier 时长 ±N（≠ refresh 重置满值；调到 0 按到期移除——刃族）
    "add_toughness_bar", # 追加韧性条（03_actor §3.10 虚韧性族机制赋予；运行期追加按加入序承接）
    "restore_toughness", # 恢复韧性至上限并解除击破态（bar_index 回主条，追加条保留）
    "exit_break_state", # 仅解除弱点击破状态，不改变韧性与条序
    "reset_stance",     # 回主条并重置韧性（默认补满；set/add amount 可选），不改弱点击破状态
    "clear_protected_weakness",  # Protected 按元素解除（不是摘整个 modifier）
    "clear_attached_weakness",  # Attach 按元素撤销附加弱点（保留基底与其他修饰）
    "clear_secret_weakness",  # 解除弱点显示隐藏，不改有效弱点或削韧规则
    "set_targetable",  # 设置目标 enemy/ally 可选状态（AttachEntityUnselectable 直译）
    "reduce_toughness",  # 固定削韧（amount + floor 保底；toughness_lock 与 bars_exhausted 同闸）
    "trigger_stance_countdown",  # 逐目标发射倒计时事件；不直接改韧性
    "trigger_action",    # 代放/复制行动（可选 scaling_atk 动态倍率覆写、target 强制主目标）
    "gain_resource",     # 自定义资源 +=（发 on_resource_gain）
    "set_resource",      # 自定义资源直接设值
    "set_dynamic_value", # 任意 actor_id 动态值直接设值（dynamic_key + amount，可存档）
    "loop_effects",     # 循环执行嵌套 effects（count 定次数 / condition 逐轮重求值二选一）
    "set_modifier_dynamic_value", # 具名 modifier 实例动态值 Set/Add（缺失实例跳过）
    "set_dynamic_target", # 动态目标绑定（dynamic_key + target，可选 owner/unique_name scope）
    "modify_shield",     # ModifyShield/ModifyShieldMax 的 Set 盾值/上限改写
    "create_battle_event", # 创建战斗事件伪实体并注册 EventID（CreateBattleEvent 直译）
    "emit_phase_custom_event", # 阶段开始/结束自定义事件（TriggerModifierCustomEvent 13/8 直译）
    "emit_modifier_custom_event", # 通用 modifier 自定义事件（逐目标保留事件值与可选数值）
    "bind_roll",        # 执行帧共享掷骰绑定锚（roll_key + 可选 scale——编译器概率分支
                        # 翻译前置绑定，23_event_hook_system §23.15；roll 模式采主流、
                        # expected 绑 0.5 下邻浮点，与 mechanic_chance 期望口径一致）
    "once_per_battle",  # 战斗级 latch（latch_id 已存在则终止当前 hook 剩余效果）
    "refund_bank",       # bank 返还（16 §16.12 糖展开原语：<rid>_bank → <rid> clamp 回填不回流）
    "gain_skill_point",  # 战技点 +=（可携 overflow_to——溢出恢复转记资源池，花火 1130603 族）
    "set_sp_max",        # 战技点上限覆写（state.sp_max_override——花火天赋「上限额外增加」族首实例）
    "refill_skill_point",  # 溢出回补（from_resource 记录池补足至上限——花火 1130603 族）
    "gain_energy",       # 回能（可走 err_exempt 豁免 ERR）
    "consume_energy",    # 扣能（amount 非负，min(amount, 当前能量)，不走 on_gain_energy）
    "set_energy",        # 直接设当前能量（ModifySPNew.SetValue，不乘 ERR、不走 on_gain_energy）
    "modify_special_sp", # 特殊充能增减（逐目标求值，钳在 0..MaxSpecialSP）
    "set_skill_point",   # 直接设当前战技点（ModifyTeamBoostPoint.Set，经统一 SP 差量通道）
    "heal_self",         # 自疗（hp_scaling=ratio，走统一治疗管线）
    "heal",              # 治疗（target 选择器 + ratio=施放者 HP 比例，走统一治疗管线——忆灵/丰饶族）
    "set_hp_to_percent", # HP 设为上限×比例（可致死，走死亡检查）
    "drain_hp",          # 生命流失/汲取（floor 保底 + drain_ratio 治疗转化 + into_resource 记账；
                         # 发 on_hp_decrease reason='drain'，不触发伤害类 hook——遐蝶耗血族）
    "summon",            # 召唤物入场（summon_id 或 summon_id_source+summon_variants → 布场+上行动条+actor_enter；12_summon）
    "dismiss_summon",    # 召唤物离场（summon_id → actor_exit reason=dismiss）
    "remove_shield",     # 清空目标全部护盾（target 选择器；shields.clear()——RemoveShield 节点收编）
    "leave_battle",      # 非击杀离场/逃跑（actor_exit reason=flee，不发 on_kill）
    "grant_extra_turn",  # 授予额外回合
    "immediate_action",  # 立即行动（剩余距离置 0 到顶，无视推条；普通回合口径）
    "end_current_turn",  # 结束目标当前回合（复用 engine.end_current_turn 的时长补偿与末结算）
    "set_action_delay",  # 剩余行动条设指定百分数；可选 near_target 排近目标后（After）
    "delay_action",      # 行动延后（amount 百分数）
    "advance_action",    # 行动提前（amount 百分数；remaining ≤ 0 时无效——小伊卡消失拉忆师族）
    "lock_action_delay", # 行动条锁（LockActionDelayChange；来源/方向白名单）
    "set_team_location", # 编队位置移动（队首/队尾/参照前后；复用统一布场顺序）
    "record_formation_index", # 记录目标在同侧编队中的位置，供 FormationRecord 召唤复用
    "cancel_event",      # waterfall 事件取消（免死族）
    "modify_amount",     # waterfall 事件 amount 改写（抵扣/减免族——遐蝶 E2 炽意抵扣焰息耗血首实例）
    "aha_instant",       # 额外阿哈时刻（21_elation §21.4——结算档=模板 amount 槽声明（必填，
                         # 表达式通道；引擎零游戏数值），不耗池，爻光终结技族）
    "activate_ultimate", # 激活终结技（目标 ult 立即插入发动、不耗充能——昔涟 141503 族，v1 口径）
    "exit_state",        # 退出当前形态（engine.exit_state 单漏斗——非倒计时退出条件族
                         # （致命/锁血即收、玩家选择完毕）的 hook 通道，1510 拓星者首实例）
})

#: hook effect `target` 选择器合法值（HookRuntime._hook_target_states 实现）；
#: 另支持动态前缀 `$event.<字段>`（payload actor_id 寻址，见 HookRuntime._event_actor）
HOOK_TARGET_SELECTORS = frozenset({
    "self", "$level", "$light_team", "$dark_team",
    "all_allies",
    "other_allies",
    "all_enemies",
    "enemy_first",
    "highest_hp",
    "highest_hp_hit",
})

#: policy target_rules 字符串选择器合法值（CompiledPolicyRuntime._apply_selector 实现集）；
#: 编译期（build_compiler._compile_policy）与运行期同读本表——未知选择器编译期炸，
#: 运行期绕过编译层手写 CompiledPolicy 同口径炸（与 hook 选择器同纪律，不许静默兜底）
POLICY_TARGET_SELECTORS = frozenset({
    "primary_target", "enemy_single", "all_enemies", "all_allies",
    "self",
    "lowest_hp", "lowest_hp_ally", "highest_hp",
    "lowest_hp_pct", "highest_hp_pct",
    "highest_atk", "lowest_atk",
    "highest_spd", "lowest_spd",
    "broken", "highest_break",
    "random",
})

#: policy target_rules 参数化 dict 选择器的合法 type（_apply_selector dict 分支实现集）
POLICY_SELECTOR_DICT_TYPES = frozenset({"min", "max", "random", "has_modifier", "filter", "first"})

#: hook effects 的已知表达式槽位：字符串值按白名单表达式编译期预编译（B8：
#: 非法表达式编译期炸——condition 早有闸，effects 数值槽同口径）
EFFECT_EXPR_SLOTS = frozenset({
    "amount", "ratio", "scaling_atk", "scaling_hp", "delta", "percent", "floor",
    "toughness_dmg", "punchline_source", "pool_override", "elation",
    "instances_expr", "repeat_scaling_atk", "scale", "apply_chance", "count",
    # 漏登记补全（复查 B#40）：三槽均经 _hook_amount 现场求值，须同受编译期
    # param 替换 + 白名单校验——drain_hp.drain_ratio / summon.summon_id_source /
    # emit_modifier_custom_event.value（value 在 effect 层仅本效果用，duration/
    # state_config 的 value 是嵌套键不经此闸）
    "drain_ratio", "summon_id_source", "value",
})
