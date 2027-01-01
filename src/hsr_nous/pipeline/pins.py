"""数据快照钉值（唯一事实源——本地与 CI 同读；CD 定期前移见 .github/workflows/data-cron.yml）.

设计：数据以钉版快照解包作底、经 hsr-data update 定期刷新后打包成 GitHub Release 资产
（外部失败源保留底包旧文件）；CI/本地只从镜像恢复数据环境，降低上游网络抖动影响。
tag 语义 = data-full-<日期>（打包后的完整快照包）。
"""

#: 全量数据快照镜像（首个为 2026-10-16 手工 bootstrap；之后 CD 每两周生产）
SNAPSHOT_REPO = "pzc2004/HSR_Nous"
SNAPSHOT_TAG = "data-full-20261205"
SNAPSHOT_ASSET = "data-snapshot.tar.gz"


def snapshot_url(tag: str | None = None) -> str:
    """数据快照 tar 包的永久下载地址（缺省=当前钉值）."""
    return (
        f"https://github.com/{SNAPSHOT_REPO}/releases/download/"
        f"{tag or SNAPSHOT_TAG}/{SNAPSHOT_ASSET}"
    )
