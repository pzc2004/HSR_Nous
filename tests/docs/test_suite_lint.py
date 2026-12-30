"""测试套件自身的规矩（闸）——只查能机械判定的实质问题；尺寸只出软报告，不拦提交。

规矩（违反即红；存量豁免清单 `_suite_lint_baseline.EXEMPT` 只许减不许增）：

- construct    对局构造（`CombatEngine` / `compile_encounter`）只许在共享件 `tests/_*.py` 里调
- cross_import 测试文件不得 import 别的测试文件（共享件一律 `tests/_*.py`）
- shadow       不得重定义从共享件 `tests/_*.py` import 的名字（本地定义会遮蔽 import）
- jargon       注释 / docstring / 断言消息不许内部黑话（过堂 / 收编 / 在案 / 勘正 / draft 误判）
- docstring    docstring 里不许有表格、日期日志、过程清单（映射表 / 修改记录 / skip 清单）
- dup_body     不许复制粘贴测试体——跨文件、字面量归一化后同形（太短的不算抄）
- dead         `print(` / `# noqa` / 未用 import / 未用的模块级常数、辅助函数与类
- file_path    不许用 `__file__` 推路径（走 `hsr_nous.common.paths.repo_root()`）

直接运行本文件出软报告（违反统计 / 最大的文件 / 最长的测试）。
"""
from __future__ import annotations

import ast
import copy
import io
import re
import tokenize
from collections import Counter, defaultdict

import pytest

from hsr_nous.common.paths import repo_root

from tests.docs._suite_lint_baseline import EXEMPT

TESTS = repo_root() / "tests"
SELF = "docs/test_suite_lint.py"
RULES = ("construct", "cross_import", "shadow", "jargon", "docstring", "dup_body", "dead", "file_path")

_JARGON = re.compile(r"过堂|收编|在案|勘正|draft 误判")
_DOCSTRING_BANNED = re.compile(r"^\s*\|.*\|?\s*$|^\s*-?\s*20\d\d-\d\d-\d\d|修改记录|映射表|skip 清单|结构差清单|待收")
_TEST_MODULE = re.compile(r"^tests(\.\w+)*\.test_\w+$")
_SHARED_MODULE = re.compile(r"^tests\._\w+$")
#: 复制粘贴判定下限：归一化后不足这么多语法节点的测试体不参与比对（短断言撞形不算抄）
_MIN_NODES = 12


def _test_files():
    return sorted(p for p in TESTS.rglob("test_*.py") if "__pycache__" not in p.parts)


def _texts(src: str, tree: ast.Module):
    """产出 (出处, 文本) —— docstring / 断言消息 / 注释。"""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                yield "docstring", doc
        elif isinstance(node, ast.Assert) and node.msg is not None:
            yield "断言消息", "".join(
                v.value for v in ast.walk(node.msg)
                if isinstance(v, ast.Constant) and isinstance(v.value, str))
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            yield "注释", tok.string


def _unused_imports(src: str, tree: ast.Module):
    """import 进来的名字在 import 语句之外从未出现（按词计，注释里提到算用过）。"""
    words = [set(re.findall(r"\w+", line)) for line in src.splitlines()]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module != "__future__":
            names = [a.asname or a.name for a in node.names if a.name != "*"]
        elif isinstance(node, ast.Import):
            names = [a.asname or a.name.split(".")[0] for a in node.names]
        else:
            continue
        for name in names:
            if not any(name in w for i, w in enumerate(words)
                       if not node.lineno - 1 <= i < node.end_lineno):
                yield node.lineno, name


def _module_level_hits(src: str, tree: ast.Module):
    """模块级定义的两类问题 → (shadow, dead)。

    shadow：从共享件 `tests/_*.py` import 的名字，又在模块级被重定义（本地定义遮蔽 import）。
    dead  ：模块级常数（全大写）/ 辅助函数 / 非测试类，整个文件里再没人提到（按词计）。
    """
    words = Counter(re.findall(r"\w+", src))
    shared = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and _SHARED_MODULE.match(node.module):
            shared |= {a.asname or a.name for a in node.names if a.name != "*"}
    shadow, dead = [], []
    for node in tree.body:
        kind = None
        if isinstance(node, ast.Assign):
            defined = [e.id for t in node.targets
                       for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            defined = [node.target.id]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_") or any("fixture" in ast.unparse(d) for d in node.decorator_list):
                continue
            defined, kind = [node.name], "辅助函数"
        elif isinstance(node, ast.ClassDef):
            if node.name.startswith("Test"):
                continue
            defined, kind = [node.name], "类"
        else:
            continue
        for name in defined:
            if name in shared:
                shadow.append(f"{node.lineno}: 重定义共享件 import {name}")
            elif words[name] <= 1:                   # 只在定义处出现
                if kind:
                    dead.append(f"{node.lineno}: 未用模块级{kind} {name}")
                elif name.isupper():
                    dead.append(f"{node.lineno}: 未用模块级常数 {name}")
    return shadow, dead


class _Literals(ast.NodeTransformer):
    """字面量归一化：字符串 → S、数字 → 0（"同一函数换 ID/数值"即同形）。"""

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            return ast.Constant(value="S")
        if isinstance(node.value, (int, float, complex)) and not isinstance(node.value, bool):
            return ast.Constant(value=0)
        return node


def _shape(fn: ast.FunctionDef | ast.AsyncFunctionDef):
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]                              # 去 docstring
    tree = ast.Module(body=copy.deepcopy(body), type_ignores=[])   # 副本：下面要清断言消息，不能动原树
    for n in ast.walk(tree):
        if isinstance(n, ast.Assert):
            n.msg = None
    tree = _Literals().visit(tree)
    return ast.dump(tree), sum(1 for _ in ast.walk(tree))


def scan():
    """返回 (违反清单, 软报告素材)。违反清单：规则 → {文件相对路径: [说明...]}。"""
    hits = {r: defaultdict(list) for r in RULES}
    sizes, longest, shapes = [], [], defaultdict(list)
    for p in _test_files():
        rel = p.relative_to(TESTS).as_posix()
        src = p.read_text(encoding="utf-8")
        tree = ast.parse(src)
        sizes.append((len(src.splitlines()), rel))
        shadow_hits, dead_hits = _module_level_hits(src, tree)
        hits["shadow"][rel] += shadow_hits
        hits["dead"][rel] += dead_hits

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                if (isinstance(f, ast.Name) and f.id in ("compile_encounter", "CombatEngine")) or (
                        isinstance(f, ast.Attribute) and f.attr == "from_compiled"
                        and isinstance(f.value, ast.Name) and f.value.id == "CombatEngine"):
                    hits["construct"][rel].append(f"{node.lineno}: 对局构造")
                elif isinstance(f, ast.Name) and f.id == "print" and rel != SELF:
                    hits["dead"][rel].append(f"{node.lineno}: print(")
            elif isinstance(node, ast.ImportFrom) and node.module and _TEST_MODULE.match(node.module):
                hits["cross_import"][rel].append(f"{node.lineno}: from {node.module}")
            elif isinstance(node, ast.Import):
                bad = [f"{node.lineno}: import {a.name}" for a in node.names if _TEST_MODULE.match(a.name)]
                if bad:
                    hits["cross_import"][rel] += bad
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                longest.append(((node.end_lineno or node.lineno) - node.lineno + 1,
                                f"{rel}:{node.lineno} {node.name}"))
                shape, n_nodes = _shape(node)
                if n_nodes >= _MIN_NODES:
                    shapes[shape].append((rel, node.name))
        for where, text in (() if rel == SELF else _texts(src, tree)):
            hits["jargon"][rel] += [f"{where}: {m.group(0)}" for m in _JARGON.finditer(text)]
            if where == "docstring" and any(_DOCSTRING_BANNED.search(l) for l in text.splitlines()):
                hits["docstring"][rel].append("docstring 含表格 / 日期日志 / 过程清单")
        hits["dead"][rel] += [f"{ln}: 未用 import {name}" for ln, name in _unused_imports(src, tree)]
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
        for i, tok in enumerate(toks):
            if tok.type == tokenize.COMMENT and "noqa" in tok.string:
                hits["dead"][rel].append(f"{tok.start[0]}: noqa")
            elif tok.type == tokenize.NAME and tok.string == "__file__" and (i == 0 or toks[i - 1].string != "."):
                hits["file_path"][rel].append(f"{tok.start[0]}: __file__")
        for rule in RULES:                           # 空清单不算违反（defaultdict 会留空键）
            if rel in hits[rule] and not hits[rule][rel]:
                del hits[rule][rel]
    for members in shapes.values():
        files = {rel for rel, _ in members}
        if len(files) > 1:
            for rel in files:
                hits["dup_body"][rel].append(f"{members[0][1]} ×{len(members)}")
    return hits, sizes, longest


def _check(rule: str, hits) -> None:
    violating = set(hits[rule])
    exempt = set(EXEMPT.get(rule, ()))
    new = sorted(violating - exempt)
    stale = sorted(exempt - violating)
    assert not new, f"[{rule}] 新增违反（存量豁免清单只许减不许增）：{new[:8]}"
    assert not stale, f"[{rule}] 豁免清单已过期（这些文件已不违反，请从 _suite_lint_baseline 删掉）：{stale[:8]}"



@pytest.fixture(scope="module")
def scanned():
    return scan()


@pytest.mark.parametrize("rule", RULES)
def test_suite_rule(rule, scanned):
    _check(rule, scanned[0])


def test_shape_keeps_assert_messages():
    """_shape 在副本上算形状——不得清掉原树的断言消息（否则 jargon 闸漏检断言消息）。"""
    tree = ast.parse("def test_x():\n    assert 1 == 1, '在案'\n")
    _shape(tree.body[0])
    assert tree.body[0].body[0].msg is not None


def test_module_level_shadow_and_dead():
    """模块级定义：遮蔽共享件 import / 定义了没人用，各报一条；fixture 与测试类不算死代码。"""
    src = (
        "from tests._kit import Z, cast\n"
        "Z = 0.5\n"
        "ATK = 2000\n"
        "def _helper():\n"
        "    return 1\n"
        "def _used():\n"
        "    return ATK2\n"
        "ATK2 = 1\n"
        "_ = _used()\n"
        "@pytest.fixture(autouse=True)\n"
        "def _auto():\n"
        "    yield\n"
        "class TestX:\n"
        "    pass\n"
    )
    shadow, dead = _module_level_hits(src, ast.parse(src))
    assert shadow == ["2: 重定义共享件 import Z"]
    assert dead == ["3: 未用模块级常数 ATK", "4: 未用模块级辅助函数 _helper"]


def _report():
    hits, sizes, longest = scan()
    print("违反统计（文件数）：")
    for r in RULES:
        print(f"  {r:<13}{len(hits[r]):>4}  例：{'; '.join(f'{k} → {v[0]}' for k, v in list(hits[r].items())[:2])}")
    print("\n最大的 10 个文件：")
    for n, rel in sorted(sizes, reverse=True)[:10]:
        print(f"  {n:>6} 行  {rel}")
    print("\n最长的 10 个测试：")
    for n, where in sorted(longest, reverse=True)[:10]:
        print(f"  {n:>6} 行  {where}")


if __name__ == "__main__":
    _report()
