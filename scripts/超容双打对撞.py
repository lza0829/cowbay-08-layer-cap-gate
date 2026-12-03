"""超容双打对撞：真线程 + 独立 sqlite 连接，对撞层容量闸的 BEGIN IMMEDIATE 串行化。

硬约束：
- 场景甲（顶格双发）：两线程都红，失败闭，已占停在上限，绝不溢出。
- 场景乙（余一双发）：恰一绿一红，绿者占回余量，终态正好顶格。
- 连点超打不算容内双线程：顶格后逐发连点也全红。

用法：
  python -I scripts/超容双打对撞.py
退出码 0 表示全部对撞断言通过。
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

后端 = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(后端))

_tmp = tempfile.mkdtemp(prefix="层容量对撞_")
os.environ["数据目录"] = _tmp
os.environ.setdefault("预置目录", str(后端.parent / "fixtures"))

from app.db import 连接  # noqa: E402
from app import seed  # noqa: E402
from app.modules import 层容量闸  # noqa: E402

卷号 = "卷甲"
上限 = 2
失败: list[str] = []


def 断言(cond: bool, 消息: str) -> None:
    print(("  ✓ " if cond else "  ✗ ") + 消息)
    if not cond:
        失败.append(消息)


def 核():
    c = 连接()
    try:
        return 层容量闸.容证(c, 卷号)
    finally:
        c.close()


def 打一线程(收成: list, idx: int) -> None:
    c = 连接()
    try:
        try:
            r = 层容量闸.打快照闸(c, 卷号)
            收成.append({"idx": idx, "绿": True, "容证号": r["容证号"]})
        except 层容量闸.层容量异常 as e:
            收成.append({"idx": idx, "绿": False, "错码": e.错码, "详情": e.详情})
    finally:
        c.close()


def 对撞(线程数: int) -> list[dict]:
    收成: list[dict] = []
    ts = [threading.Thread(target=打一线程, args=(收成, i)) for i in range(线程数)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return sorted(收成, key=lambda x: x["idx"])


def 清台预置() -> None:
    c = 连接()
    try:
        from app.modules import 影卷栈

        影卷栈.演示清台(c)
        层容量闸.容量预置(c, 卷号, 上限)
    finally:
        c.close()


def 场景甲_顶格双发() -> None:
    print("场景甲：顶格后两线程并发超打，须双红失败闭")
    清台预置()
    c = 连接()
    try:
        for _ in range(上限):
            层容量闸.打快照闸(c, 卷号)
    finally:
        c.close()
    前 = 核()
    收成 = 对撞(2)
    绿 = [r for r in 收成 if r["绿"]]
    红 = [r for r in 收成 if not r["绿"]]
    断言(len(绿) == 0, "无一发假冒绿")
    断言(len(红) == 2, "两发皆红")
    断言(all(r["错码"] == "层容量闸" for r in 红), "回包错码固定层容量闸")
    断言(all(r["详情"]["拒号"].startswith("拒-") for r in 红), "红包带拒号且落超容拒行")
    后 = 核()
    断言(后["已占"] == 上限 == 前["已占"], f"已占停在上限 {上限}，计数不涨")
    断言(后["钉中层数"] == 上限, "COW 层叠层数不假涨")
    断言(后["拒数"] == 2, "两发各落一行超容拒")
    断言(后["核对点"] == "符", "核证核对点仍符")


def 场景乙_余一双发() -> None:
    print("场景乙：仅余一格时两线程并发，恰一绿一红，终态顶格不溢出")
    清台预置()
    c = 连接()
    try:
        层容量闸.打快照闸(c, 卷号)  # 先占一格，余一
    finally:
        c.close()
    断言(核()["余量"] == 1, "起手余量恰为 1")
    收成 = 对撞(2)
    绿 = [r for r in 收成 if r["绿"]]
    红 = [r for r in 收成 if not r["绿"]]
    断言(len(绿) == 1 and len(红) == 1, "恰一绿一红，串行放行不双开")
    断言(红[0]["错码"] == "层容量闸", "落败者错码层容量闸")
    后 = 核()
    断言(后["已占"] == 上限, "赢家占回余量，终态正好顶格")
    断言(后["钉中层数"] == 上限, "实钉层数与计数册同位")
    断言(后["核对点"] == "符", "核证核对点符")


def 场景丙_连点冒充() -> None:
    print("场景丙：顶格后连点五发，全红，连点不算容内双线程")
    清台预置()
    c = 连接()
    try:
        for _ in range(上限):
            层容量闸.打快照闸(c, 卷号)
    finally:
        c.close()
    红 = 0
    for _ in range(5):
        c = 连接()
        try:
            try:
                层容量闸.打快照闸(c, 卷号)
            except 层容量闸.层容量异常 as e:
                断言(e.错码 == "层容量闸", "连点回包错码层容量闸")
                红 += 1
        finally:
            c.close()
    断言(红 == 5, "五发连点全红")
    断言(核()["已占"] == 上限, "连点后水位仍停顶格")


def main() -> int:
    seed.初始化库()
    场景甲_顶格双发()
    场景乙_余一双发()
    场景丙_连点冒充()
    print("-" * 48)
    if 失败:
        print(f"对撞失败 {len(失败)} 项")
        return 1
    print("超容双打对撞全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
