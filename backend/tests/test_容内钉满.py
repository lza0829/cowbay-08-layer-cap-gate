"""容内钉满：容内打满绿，计数逐发上抬并可核回。

驱动 fixtures/layer_cap_full.json。
"""


def test_容内打满绿_计数上抬可核回(client, 读夹):
    夹 = 读夹("layer_cap_full")
    卷号, 上限 = 夹["卷号"], 夹["上限"]
    client.post("/演示清台")
    pre = client.post("/容量预置", json={"卷号": 卷号, "上限": 上限}).json()
    assert pre["容量"]["上限"] == 上限
    assert pre["容量"]["已占"] == 0

    for 步 in 夹["发序"]:
        r = client.post("/容量快照", json={"卷号": 卷号})
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is True
        assert body["容证号"].startswith("容证-")
        量 = body["容量"]
        assert 量["已占"] == 步["期望已占"]
        assert 量["钉中层数"] == 步["期望钉中层数"]
        assert 量["余量"] == 步["期望余量"]
        assert 量["顶格"] is 步["顶格"]
        # 容内打必须能核回计数上抬：独立核证接口同票对拍
        核 = client.get("/容量核证", params={"卷号": 卷号}).json()
        assert 核["已占"] == 步["期望已占"]
        assert 核["钉中层数"] == 步["期望钉中层数"]
        assert 核["核对点"] == "符"

    终 = client.get("/容量核证", params={"卷号": 卷号}).json()
    for k, v in 夹["终态"].items():
        assert 终[k] == v
    # 页上容量仪表与层数对拍：计数册已占 == COW 层叠实钉层数
    assert 终["已占"] == 终["钉中层数"] == 上限
    # 容证票满票数与计数册同源
    票 = client.get("/容证票", params={"卷号": 卷号}).json()
    assert [p["态"] for p in 票].count("满票") == 上限
