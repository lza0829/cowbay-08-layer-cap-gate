"""半截超容清残：容证半写拉起后层数不得假涨，仪表停在二人水位；清残单独绿。

驱动 fixtures/layer_cap_halfwrite.json。
"""
from conftest import assert_超容必拒, 钉满袋


def test_容证半写_层数不假涨_清残单独绿(client, 读夹):
    夹 = 读夹("layer_cap_halfwrite")
    卷号, 上限 = 夹["卷号"], 夹["上限"]
    钉满袋(client, 卷号, 上限)
    二人水位 = client.get("/容量核证", params={"卷号": 卷号}).json()
    assert (二人水位["已占"], 二人水位["钉中层数"]) == (2, 2)

    # 故障注入：容证半写（票已写、主链未落层、计数未涨）
    注 = client.post("/故障_半写容证", json={"卷号": 卷号})
    assert 注.status_code == 200
    注入量 = 注.json()["容量"]
    assert 注入量["半写票数"] == 1
    assert 注入量["已占"] == 2  # 半写不计数
    assert 注入量["钉中层数"] == 2  # 层数不得假涨
    assert 注入量["顶格"] is True

    # 半写现场下顶格再超打仍红，且不产生新层
    assert_超容必拒(client, 卷号)
    核 = client.get("/容量核证", params={"卷号": 卷号}).json()
    assert (核["已占"], 核["钉中层数"]) == (2, 2)

    # 半截超容清残：单独可点、必绿
    清 = client.post("/半截清残", json={"卷号": 卷号})
    assert 清.status_code == 200
    body = 清.json()
    assert body["ok"] is True
    assert body["撤残票数"] == 1
    assert body["残票号"][0].startswith("容证-")
    清后 = body["容量"]
    assert 清后["半写票数"] == 0
    assert 清后["已占"] == 2  # 清残不动计数，停在二人水位
    assert 清后["钉中层数"] == 2
    assert 清后["核对点"] == "符"

    # 清残后再超打仍红（半票撤回不会凭空放余量）
    assert_超容必拒(client, 卷号)

    # 终态对拍
    终 = client.get("/容量核证", params={"卷号": 卷号}).json()
    for k, v in 夹["终态"].items():
        assert 终[k] == v
    票态 = [p["态"] for p in client.get("/容证票", params={"卷号": 卷号}).json()]
    assert "半写" not in 票态
    assert "残撤" in 票态


def test_清残函数幂等_无残也绿(client):
    """半截超容清残函数必须单独绿：无残可清时同样成功。"""
    client.post("/演示清台")
    r = client.post("/半截清残", json={"卷号": "卷乙"})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["撤残票数"] == 0
    assert r.json()["容量"]["核对点"] == "符"
