"""测试套件规矩的存量豁免清单（test_suite_lint.py 现场生成，只许减不许增）."""

EXEMPT = {
    "construct": [
        "test_enemy_ability.py",
        "test_enemy_ai.py",
        "test_enemy_policy.py",
    ],
    "cross_import": [
    ],
    "shadow": [
    ],
    "jargon": [
        "test_enemy_ability.py",
        "test_enemy_ai.py",
        "test_enemy_policy.py",
        "test_enemy_source_parity.py",
        "test_enemy_template.py",
    ],
    "docstring": [
    ],
    "dup_body": [
    ],
    "dead": [
        "test_enemy_source_parity.py",
    ],
    "file_path": [
        "test_enemy_template.py",
    ],
}
