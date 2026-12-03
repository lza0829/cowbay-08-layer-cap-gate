"""层容量闸 —— 宿主卷 COW 层数上限闸。

量法只贯彻一种：跟「容量册」计数（已占 + 容证票），不跟水位常量。
容量册.已占 是全闸唯一计数源；核证里的 钉中层数 仅作对拍，不参与放行判定。
容量册 与 任何水位字段 不会并行各涨：本模块不存在水位列，容量上限以常量
默认值入册，放票/抽票只动 已占 一个计数。

硬约束：
- 超容并发打：BEGIN IMMEDIATE 串行化，失败闭，最多放到上限，不溢出。
- 半截超容：容证半写（票已写、主链未提交）清残只撤回半票，不动计数，
  不得假忙绿（清残本身必绿），拉起后仪表停在原水位。
- 邻卷容量票按卷隔离，不得串抬本卷。
- 连点超打不算容内双线程：顶格后每一发都红，计数不涨。
"""
from __future__ import annotations

import uuid

from app.modules import 影卷栈

空桩名 = "层容量闸"
错码 = "层容量闸"

# 容量上限的唯一常量来源；入册后以册为准，不再存在并行水位。
默认层上限 = 2


class 层容量异常(Exception):
    """层容量闸拒绝，错码固定为 层容量闸。"""

    def __init__(self, 消息: str, 详情: dict | None = None):
        super().__init__(消息)
        self.错码 = 错码
        self.详情 = 详情 or {}


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 容量册 (
  卷号 TEXT PRIMARY KEY,
  上限 INTEGER NOT NULL,
  已占 INTEGER NOT NULL DEFAULT 0,
  预置 TEXT NOT NULL DEFAULT '',
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 容证票 (
  容证号 TEXT PRIMARY KEY,
  卷号 TEXT NOT NULL,
  快照号 TEXT NOT NULL DEFAULT '',
  层号 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '半写',
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 超容拒 (
  拒号 TEXT PRIMARY KEY,
  卷号 TEXT NOT NULL,
  错码 TEXT NOT NULL,
  已占 INTEGER NOT NULL,
  上限 INTEGER NOT NULL,
  末容证号 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
"""
    )


def _保册(c, 卷号: str) -> None:
    """卷在册外则按默认上限入册；已在册不动计数（杜绝重置式串抬）。"""
    now = 影卷栈.现在()
    c.execute(
        "INSERT OR IGNORE INTO 容量册(卷号,上限,已占,预置,更新时) VALUES(?,?,?,?,?)",
        (卷号, 默认层上限, 0, "", now),
    )


def _钉中层数(c, 卷号: str) -> int:
    """主链 COW 层叠实钉层数，只用于对拍，绝不用于放行计数。"""
    return c.execute(
        """
        SELECT COUNT(*) FROM cow层叠 l
        JOIN 快照簿 s ON s.快照号 = l.快照号
        WHERE s.源卷=? AND s.态!='作废'
        """,
        (卷号,),
    ).fetchone()[0]


def _末容证号(c, 卷号: str) -> str:
    row = c.execute(
        "SELECT 容证号 FROM 容证票 WHERE 卷号=? AND 态='满票' ORDER BY 记时 DESC LIMIT 1",
        (卷号,),
    ).fetchone()
    return row["容证号"] if row else ""


def 容证(c, 卷号: str | None = None) -> dict | list[dict]:
    """核证吐容量、钉中层数、拒有无、核对点。纯只读，绝不隐式开写事务。"""

    def 单卷(v: str) -> dict:
        册 = c.execute("SELECT * FROM 容量册 WHERE 卷号=?", (v,)).fetchone()
        if 册:
            已占, 上限 = 册["已占"], 册["上限"]
        else:
            # 册外卷只合成默认视图，不落库；正常 seed/清台后不会走到
            已占, 上限 = 0, 默认层上限
        钉 = _钉中层数(c, v)
        拒数 = c.execute("SELECT COUNT(*) FROM 超容拒 WHERE 卷号=?", (v,)).fetchone()[0]
        半写 = c.execute(
            "SELECT COUNT(*) FROM 容证票 WHERE 卷号=? AND 态='半写'", (v,)
        ).fetchone()[0]
        满票 = c.execute(
            "SELECT COUNT(*) FROM 容证票 WHERE 卷号=? AND 态='满票'", (v,)
        ).fetchone()[0]
        册层同位 = 已占 == 钉
        # 核对点只核容量册自身：界内、无半写残票、满票数与已占同源。
        # 抽回容证只释放计数不删层，册层差异由 册层对拍 位单独呈现，不污染核对点。
        核对 = 0 <= 已占 <= 上限 and 半写 == 0 and 满票 == 已占
        return {
            "卷号": v,
            "上限": 上限,
            "已占": 已占,
            "余量": 上限 - 已占,
            "钉中层数": 钉,
            "册层对拍": "同位" if 册层同位 else "异位",
            "顶格": 已占 >= 上限,
            "拒数": 拒数,
            "有拒": 拒数 > 0,
            "半写票数": 半写,
            "满票数": 满票,
            "末容证号": _末容证号(c, v),
            "核对点": "符" if 核对 else "不符",
        }

    if 卷号 is not None:
        return 单卷(卷号)
    卷s = [r["卷号"] for r in c.execute("SELECT 卷号 FROM 卷册 ORDER BY 卷号")]
    for r in c.execute("SELECT DISTINCT 卷号 FROM 容量册"):
        if r["卷号"] not in 卷s:
            卷s.append(r["卷号"])
    return [单卷(v) for v in 卷s]


def 打快照闸(c, 卷号: str) -> dict:
    """容量服务 + 计数册 + 打快照闸 贯通的唯一放行路径。

    超容：写超容拒行（落末容证号）后抛 层容量异常，计数不涨、不产生层。
    容内：放满票 → 已占 +1 → 主链落层，整单提交。
    """
    影卷栈._校验可打(c, 卷号)
    c.execute("BEGIN IMMEDIATE")
    try:
        _保册(c, 卷号)
        册 = c.execute("SELECT * FROM 容量册 WHERE 卷号=?", (卷号,)).fetchone()
        if 册["已占"] >= 册["上限"]:
            拒号 = 新号("拒")
            末票 = _末容证号(c, 卷号)
            c.execute(
                "INSERT INTO 超容拒(拒号,卷号,错码,已占,上限,末容证号,记时) "
                "VALUES(?,?,?,?,?,?,?)",
                (拒号, 卷号, 错码, 册["已占"], 册["上限"], 末票, 影卷栈.现在()),
            )
            c.commit()
            raise 层容量异常(
                f"层容量闸：卷{卷号}已 {册['已占']}/{册['上限']} 顶格，超容打快照拒",
                {
                    "ok": False,
                    "错码": 错码,
                    "拒号": 拒号,
                    "卷号": 卷号,
                    "已占": 册["已占"],
                    "上限": 册["上限"],
                    "末容证号": 末票,
                },
            )
        ts = 影卷栈.现在()
        票号 = 新号("容证")
        c.execute(
            "INSERT INTO 容证票(容证号,卷号,快照号,层号,态,记时) VALUES(?,?,?,?,?,?)",
            (票号, 卷号, "", "", "半写", ts),
        )
        r = 影卷栈._落快照(c, 卷号, ts)
        c.execute(
            "UPDATE 容证票 SET 快照号=?,层号=?,态='满票' WHERE 容证号=?",
            (r["快照号"], r["层号"], 票号),
        )
        c.execute(
            "UPDATE 容量册 SET 已占=已占+1, 更新时=? WHERE 卷号=?", (ts, 卷号)
        )
        c.commit()
    except 层容量异常:
        raise
    except Exception:
        c.rollback()
        raise
    return {"ok": True, "容证号": 票号, **r, "容量": 容证(c, 卷号), "总览": 影卷栈.总览(c)}


def 抽回容证(c, 卷号: str, 容证号: str) -> dict:
    """抽回一张满票：计数 -1。抽完再超打须红（仍按册计数判定）。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        _保册(c, 卷号)
        票 = c.execute(
            "SELECT * FROM 容证票 WHERE 容证号=? AND 卷号=?", (容证号, 卷号)
        ).fetchone()
        if not 票:
            c.rollback()
            raise 层容量异常("层容量闸：容证号不存在或不属本卷", {"错码": 错码})
        if 票["态"] != "满票":
            c.rollback()
            raise 层容量异常(
                f"层容量闸：容证态为{票['态']}，不可按满票抽回", {"错码": 错码}
            )
        ts = 影卷栈.现在()
        c.execute("UPDATE 容证票 SET 态='抽回' WHERE 容证号=?", (容证号,))
        c.execute(
            "UPDATE 容量册 SET 已占=MAX(已占-1,0), 更新时=? WHERE 卷号=?", (ts, 卷号)
        )
        c.commit()
    except 层容量异常:
        raise
    except Exception:
        c.rollback()
        raise
    return {"ok": True, "容证号": 容证号, "容量": 容证(c, 卷号)}


def 清残(c, 卷号: str) -> dict:
    """半截超容清残：撤回半写票，不动计数、不动层。单独可点、必绿。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        _保册(c, 卷号)
        半票 = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM 容证票 WHERE 卷号=? AND 态='半写'", (卷号,)
            ).fetchall()
        ]
        for p in 半票:
            c.execute("UPDATE 容证票 SET 态='残撤' WHERE 容证号=?", (p["容证号"],))
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {
        "ok": True,
        "卷号": 卷号,
        "撤残票数": len(半票),
        "残票号": [p["容证号"] for p in 半票],
        "容量": 容证(c, 卷号),
    }


def 标记半写(c, 卷号: str) -> dict:
    """故障注入：模拟打快照途中崩溃，只留半写容证，主链不落层、计数不涨。"""
    影卷栈._校验可打(c, 卷号)
    c.execute("BEGIN IMMEDIATE")
    try:
        _保册(c, 卷号)
        ts = 影卷栈.现在()
        票号 = 新号("容证")
        c.execute(
            "INSERT INTO 容证票(容证号,卷号,快照号,层号,态,记时) VALUES(?,?,?,?,?,?)",
            (票号, 卷号, "", "", "半写", ts),
        )
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {"ok": True, "注入半写票": 票号, "容量": 容证(c, 卷号)}


def 容量预置(c, 卷号: str, 上限: int = 默认层上限) -> dict:
    """seed 支撑：上限二人预置。只入/改册上限，不替任何人打快照。"""
    if 上限 < 1:
        raise 层容量异常("层容量闸：上限须 >= 1", {"错码": 错码})
    c.execute("BEGIN IMMEDIATE")
    try:
        now = 影卷栈.现在()
        _保册(c, 卷号)
        c.execute(
            "UPDATE 容量册 SET 上限=?, 预置='seed', 更新时=? WHERE 卷号=?",
            (上限, now, 卷号),
        )
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {"ok": True, "容量": 容证(c, 卷号)}


def 清台(c) -> None:
    """演示清台钩子：清空容量三表并按现存卷重建空册。"""
    for t in ("超容拒", "容证票", "容量册"):
        c.execute(f"DELETE FROM {t}")
    for r in c.execute("SELECT 卷号 FROM 卷册"):
        _保册(c, r["卷号"])
