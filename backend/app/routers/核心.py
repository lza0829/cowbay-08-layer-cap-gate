from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 层容量闸, 影卷栈

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "影卷"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 影卷栈.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/卷册")
def 列卷():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 卷册 ORDER BY 入册时, 卷号").fetchall()]
    c.close()
    return rows


@api.get("/快照簿")
def 列快照():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 快照簿 ORDER BY 打时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/cow层叠")
def 列层():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM cow层叠 ORDER BY 序").fetchall()]
    c.close()
    return rows


@api.get("/克隆册")
def 列克隆():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 克隆册 ORDER BY 启时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/回滚点")
def 列回滚():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 回滚点 ORDER BY 落时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/删账")
def 列删账():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 删账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/影卷核")
def 核():
    c = 连接()
    try:
        return 影卷栈.影卷核(c)
    finally:
        c.close()


@api.post("/演示清台")
def 清台():
    c = 连接()
    try:
        return 影卷栈.演示清台(c)
    finally:
        c.close()


class 快照体(BaseModel):
    卷号: str = "卷甲"


@api.post("/演示快照")
def 打快照(body: 快照体):
    c = 连接()
    try:
        return 影卷栈.演示快照(c, body.卷号)
    except 影卷栈.影卷异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


# ---------- 层容量闸 ----------

def _容量错(e: 层容量闸.层容量异常) -> HTTPException:
    # 第三人超打回包固定层容量闸；拒行须落容证号
    return HTTPException(status_code=400, detail={"错码": 层容量闸.错码, **e.详情})


@api.get("/容量核证")
def 容量核证(卷号: str | None = None):
    """核证吐容量、钉中层数、拒有无、核对点。"""
    c = 连接()
    try:
        return 层容量闸.容证(c, 卷号)
    finally:
        c.close()


@api.get("/容证票")
def 列容证(卷号: str | None = None):
    c = 连接()
    try:
        if 卷号:
            rows = c.execute(
                "SELECT * FROM 容证票 WHERE 卷号=? ORDER BY 记时", (卷号,)
            ).fetchall()
        else:
            rows = c.execute("SELECT * FROM 容证票 ORDER BY 记时").fetchall()
        return [行(r) for r in rows]
    finally:
        c.close()


@api.get("/超容拒")
def 列拒(卷号: str | None = None, 翻: int = 0, 页量: int = 10):
    """超容拒行样张可回翻：分页返回，拒行带末容证号。"""
    c = 连接()
    try:
        where = "WHERE 卷号=? " if 卷号 else ""
        参数: tuple = (卷号,) if 卷号 else ()
        总 = c.execute(f"SELECT COUNT(*) FROM 超容拒 {where}", 参数).fetchone()[0]
        rows = c.execute(
            f"SELECT * FROM 超容拒 {where}ORDER BY 记时 DESC, 拒号 LIMIT ? OFFSET ?",
            (*参数, 页量, 翻 * 页量),
        ).fetchall()
        return {"总": 总, "翻": 翻, "页量": 页量, "行": [行(r) for r in rows]}
    finally:
        c.close()


class 容量快照体(BaseModel):
    卷号: str


@api.post("/容量快照")
def 容量打快照(body: 容量快照体):
    """容内打必须能核回计数上抬；超容打快照不得成功绿。"""
    c = 连接()
    try:
        return 层容量闸.打快照闸(c, body.卷号)
    except 层容量闸.层容量异常 as e:
        raise _容量错(e) from e
    finally:
        c.close()


class 抽证体(BaseModel):
    卷号: str
    容证号: str


@api.post("/抽回容证")
def 抽证(body: 抽证体):
    """抽容证后再超打须红。"""
    c = 连接()
    try:
        return 层容量闸.抽回容证(c, body.卷号, body.容证号)
    except 层容量闸.层容量异常 as e:
        raise _容量错(e) from e
    finally:
        c.close()


class 清残体(BaseModel):
    卷号: str


@api.post("/半截清残")
def 清残(body: 清残体):
    """半截超容清残单独可点，必绿，计数不回退也不假涨。"""
    c = 连接()
    try:
        return 层容量闸.清残(c, body.卷号)
    finally:
        c.close()


@api.post("/故障_半写容证")
def 半写注入(body: 清残体):
    """夹具：容证半写 —— 票已写、主链未落层的崩溃现场。"""
    c = 连接()
    try:
        return 层容量闸.标记半写(c, body.卷号)
    except 层容量闸.层容量异常 as e:
        raise _容量错(e) from e
    finally:
        c.close()


class 预置体(BaseModel):
    卷号: str
    上限: int = 层容量闸.默认层上限


@api.post("/容量预置")
def 容量预置(body: 预置体):
    """seed：上限二人预置（第三人触发超容）。"""
    c = 连接()
    try:
        return 层容量闸.容量预置(c, body.卷号, body.上限)
    except 层容量闸.层容量异常 as e:
        raise _容量错(e) from e
    finally:
        c.close()


class 克隆体(BaseModel):
    快照号: str


@api.post("/自快照克隆")
def 克隆(body: 克隆体):
    c = 连接()
    try:
        return 影卷栈.自快照克隆(c, body.快照号)
    except 影卷栈.影卷异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 删体(BaseModel):
    快照号: str


@api.post("/强删快照")
def 强删(body: 删体):
    c = 连接()
    try:
        return 影卷栈.强删快照(c, body.快照号)
    except 影卷栈.影卷异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 回滚体(BaseModel):
    卷号: str
    目标快照: str


@api.post("/封印回滚点")
def 封印(body: 回滚体):
    c = 连接()
    try:
        return 影卷栈.封印回滚点(c, body.卷号, body.目标快照)
    except 影卷栈.影卷异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()
