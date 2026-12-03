"""超容再打：超容打快照不得成功绿；拒行落容证号；邻卷不串；连点不冒。

驱动 fixtures/layer_cap_over.json、layer_cap_interleave.json、
layer_cap_neighbor.json、layer_cap_burst.json。
"""
from conftest import assert_超容必拒, 钉满袋


def test_第三人触发超容_红且计数不涨(client, 读夹):
    夹 = 读夹("layer_cap_over")
    卷号, 上限 = 夹["卷号"], 夹["上限"]
    钉满袋(client, 卷号, 上限)

    前 = client.get("/容量核证", params={"卷号": 卷号}).json()
    详情 = assert_超容必拒(client, 卷号)
    # 超容拒行须落容证号
    assert 详情["末容证号"].startswith("容证-")

    后 = client.get("/容量核证", params={"卷号": 卷号}).json()
    assert 后["已占"] == 前["已占"] == 上限
    assert 后["钉中层数"] == 上限
    assert 后["顶格"] is True
    assert 后["拒数"] == 1
    assert 后["有拒"] is True
    assert 后["核对点"] == "符"

    # 拒行样张可回翻：分页接口含拒号与末容证号
    页 = client.get("/超容拒", params={"卷号": 卷号}).json()
    assert 页["总"] >= 1
    行 = 页["行"][0]
    assert 行["错码"] == "层容量闸"
    assert 行["末容证号"] == 详情["末容证号"]
    assert 行["已占"] == 上限

    终 = 夹["终态"]
    for k in ("已占", "钉中层数", "拒数"):
        assert 后[k] == 终[k]


def test_抽容证后再超打须红(client):
    """满袋抽回一张满票释放余量；不补打直接再超打仍是红判定路径，
    补打占回后再超打须红。"""
    钉满袋(client, "卷甲", 2)
    票 = client.get("/容证票", params={"卷号": "卷甲"}).json()
    满票 = [p for p in 票 if p["态"] == "满票"]
    assert len(满票) == 2
    抽 = client.post("/抽回容证", json={"卷号": "卷甲", "容证号": 满票[0]["容证号"]})
    assert 抽.status_code == 200
    assert 抽.json()["容量"]["已占"] == 1
    # 抽票只释放计数不删层：册层异位，但容量册自身核对点仍符（满票数==已占、无半写）
    抽态 = client.get("/容量核证", params={"卷号": "卷甲"}).json()
    assert 抽态["核对点"] == "符"
    assert 抽态["册层对拍"] == "异位"
    assert 抽态["满票数"] == 1 and 抽态["钉中层数"] == 2
    # 余量被一发占回（容内绿），随即顶格；再超打须红。
    # 补打新增一层（钉 2→3），抽回的旧层仍在 COW 栈，故册层仍异位但各自账平。
    assert client.post("/容量快照", json={"卷号": "卷甲"}).status_code == 200
    回位 = client.get("/容量核证", params={"卷号": "卷甲"}).json()
    assert 回位["已占"] == 2 and 回位["钉中层数"] == 3
    assert 回位["满票数"] == 2 and 回位["核对点"] == "符"
    assert_超容必拒(client, "卷甲")
    # 抽回的票不得二次抽回
    r = client.post("/抽回容证", json={"卷号": "卷甲", "容证号": 满票[0]["容证号"]})
    assert r.status_code == 400
    assert r.json()["detail"]["错码"] == "层容量闸"


def test_超容与容内交错_互不串抬(client, 读夹):
    夹 = 读夹("layer_cap_interleave")
    client.post("/演示清台")
    for 卷 in ("卷甲", "卷乙"):
        client.post("/容量预置", json={"卷号": 卷, "上限": 2})
    错码集 = []
    for 步 in 夹["交错序"]:
        r = client.post("/容量快照", json={"卷号": 步["卷"]})
        if 步["期望"] == "绿":
            assert r.status_code == 200, 步
        else:
            assert r.status_code == 400
            错码集.append(r.json()["detail"]["错码"])
    assert 错码集 == ["层容量闸", "层容量闸"]
    甲 = client.get("/容量核证", params={"卷号": "卷甲"}).json()
    乙 = client.get("/容量核证", params={"卷号": "卷乙"}).json()
    assert (甲["已占"], 甲["钉中层数"], 甲["拒数"]) == (2, 2, 2)
    assert (乙["已占"], 乙["钉中层数"], 乙["拒数"]) == (2, 2, 0)


def test_邻卷容量票不得串抬本卷(client, 读夹):
    夹 = 读夹("layer_cap_neighbor")
    client.post("/演示清台")
    client.post("/容量预置", json={"卷号": "卷甲", "上限": 2})
    client.post("/容量预置", json={"卷号": "卷乙", "上限": 2})
    钉满袋(client, "卷甲", 2)
    # 卷乙只打一发
    乙发 = client.post("/容量快照", json={"卷号": "卷乙"})
    assert 乙发.status_code == 200

    甲 = client.get("/容量核证", params={"卷号": "卷甲"}).json()
    乙 = client.get("/容量核证", params={"卷号": "卷乙"}).json()
    assert 甲["已占"] == 2 and 乙["已占"] == 1
    甲票 = {p["容证号"] for p in client.get("/容证票", params={"卷号": "卷甲"}).json()}
    乙票 = client.get("/容证票", params={"卷号": "卷乙"}).json()
    assert all(p["容证号"] not in 甲票 for p in 乙票)
    assert 乙["末容证号"] == 乙票[0]["容证号"]

    # 跨卷抽回：乙票冒充甲票，失败闭，水位不动
    乙容证 = 乙票[0]["容证号"]
    r = client.post("/抽回容证", json={"卷号": "卷甲", "容证号": 乙容证})
    assert r.status_code == 400
    assert r.json()["detail"]["错码"] == "层容量闸"
    甲2 = client.get("/容量核证", params={"卷号": "卷甲"}).json()
    assert 甲2["已占"] == 2  # 停打前水位
    # 邻卷再打也救不了本卷：本卷超打仍红
    assert_超容必拒(client, "卷甲")


def test_连点超打不算容内双线程(client, 读夹):
    夹 = 读夹("layer_cap_burst")
    卷号 = 夹["卷号"]
    钉满袋(client, 卷号, 夹["上限"])
    绿数 = 红数 = 0
    for i in range(夹["连点"]["发数"]):
        r = client.post("/容量快照", json={"卷号": 卷号})
        if r.status_code == 200:
            绿数 += 1
        else:
            红数 += 1
            assert r.json()["detail"]["错码"] == "层容量闸"
    assert (绿数, 红数) == (夹["连点"]["绿数"], 夹["连点"]["红数"])
    终 = client.get("/容量核证", params={"卷号": 卷号}).json()
    assert 终["已占"] == 2
    assert 终["钉中层数"] == 2
    assert 终["核对点"] == "符"
