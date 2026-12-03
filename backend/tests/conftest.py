import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

后端 = Path(__file__).resolve().parent.parent
夹具目录 = 后端.parent / "fixtures"
sys.path.insert(0, str(后端))


def 读夹具(名: str) -> dict:
    return json.loads((夹具目录 / f"{名}.json").read_text(encoding="utf-8"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    monkeypatch.setenv("预置目录", str(夹具目录))
    from app import seed
    import app.db as dbmod

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "影卷.db"
    dbmod.预置目录 = 夹具目录
    seed.初始化库()
    from app.main import app

    return TestClient(app)


@pytest.fixture()
def 读夹():
    return 读夹具


def 钉满袋(client, 卷号: str, 上限: int = 2) -> None:
    """容内打满袋：经闸放 上限 发绿，钉到顶格水位。"""
    client.post("/演示清台")
    client.post("/容量预置", json={"卷号": 卷号, "上限": 上限})
    for i in range(上限):
        r = client.post("/容量快照", json={"卷号": 卷号})
        assert r.status_code == 200, f"第{i + 1}发容内打应绿: {r.text}"
        assert r.json()["ok"] is True


def assert_超容必拒(client, 卷号: str) -> dict:
    """硬断言：超容打快照不得成功绿；回包固定层容量闸且带拒号/末容证号。"""
    r = client.post("/容量快照", json={"卷号": 卷号})
    assert r.status_code == 400
    详情 = r.json()["detail"]
    assert 详情["错码"] == "层容量闸"
    assert 详情["拒号"].startswith("拒-")
    assert 详情["上限"] == 详情["已占"]
    return 详情
