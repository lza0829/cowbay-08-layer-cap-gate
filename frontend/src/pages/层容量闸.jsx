import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";
import Table from "../Table.jsx";
import 容量对拍表 from "../components/容量对拍表.jsx";

const 页量 = 8;

export default function 层容量闸页() {
  const [核证行, set核证行] = useState([]);
  const [票行, set票行] = useState([]);
  const [拒页, set拒页] = useState(null);
  const [翻, set翻] = useState(0);
  const [选中卷, set选中卷] = useState("卷甲");
  const [错, set错] = useState("");
  const [回执, set回执] = useState("");

  const 刷 = async () => {
    set错("");
    const [核, 票, 拒] = await Promise.all([
      get("/容量核证"),
      get(`/容证票?卷号=${encodeURIComponent(选中卷)}`),
      get(`/超容拒?翻=${翻}&页量=${页量}`),
    ]);
    set核证行(核);
    set票行(票);
  };

  useEffect(() => {
    刷().catch((e) => set错(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [选中卷, 翻]);

  const 跑 = async (fn, 标签) => {
    set错("");
    set回执("");
    try {
      const r = await fn();
      set回执(`${标签}绿：${JSON.stringify(r.容量 ?? r)}`);
      await 刷();
    } catch (e) {
      // 第三人超打回包固定层容量闸；拒行落容证号
      set回执("");
      set错(`${标签}红：${e.message}`);
      await 刷().catch(() => {});
    }
  };

  const 末满票 = 票行.filter((p) => p.态 === "满票").slice(-1)[0];

  return (
    <div className="卡">
      <h2>层容量闸</h2>
      <p>
        容量故事线从宿主卷上限计数起笔：上限二人预置，第三人触发超容。量法只跟容量册计数，
        不跟水位常量；容内打满绿，超容再打红，半截超容清残单独绿。功能互斥账不进本页。
      </p>
      <div className="钮行">
        <select value={选中卷} onChange={(e) => set选中卷(e.target.value)}>
          {["卷甲", "卷乙"].map((v) => (
            <option key={v} value={v}>{v}</option>
          ))}
        </select>
        <button className="主" onClick={() => 跑(() => post("/容量预置", { 卷号: 选中卷, 上限: 2 }), "上限二人预置")}>
          上限二人预置
        </button>
        <button onClick={() => 跑(() => post("/容量快照", { 卷号: 选中卷 }), "容内/超容打快照")}>
          打快照（容内绿·顶格红）
        </button>
        <button onClick={() => 跑(() => post("/故障_半写容证", { 卷号: 选中卷 }), "容证半写注入")}>
          容证半写注入
        </button>
        <button onClick={() => 跑(() => post("/半截清残", { 卷号: 选中卷 }), "半截清残")}>
          半截超容清残（单独点）
        </button>
        <button
          disabled={!末满票}
          onClick={() => 跑(() => post("/抽回容证", { 卷号: 选中卷, 容证号: 末满票.容证号 }), "抽回末张满票")}
        >
          抽回末张满票
        </button>
        <button onClick={() => 刷().catch((e) => set错(String(e)))}>刷新</button>
      </div>
      {回执 && <p className="回执">{回执}</p>}
      {错 && <p className="错">{错}</p>}

      <h3>容量仪表与层数对拍表（同源核证，禁本地加减）</h3>
      <容量对拍表 核证行={核证行} />

      <h3 style={{ marginTop: 18 }}>容证票 · {选中卷}（容证号与层数同屏可对拍）</h3>
      <Table rows={票行} />

      <h3 style={{ marginTop: 18 }}>超容拒行样张（可回翻，拒行落容证号）</h3>
      <div className="钮行">
        <button disabled={翻 === 0} onClick={() => set翻((f) => Math.max(0, f - 1))}>上一页</button>
        <span className="页签">第 {翻 + 1} 页 / 共 {Math.max(1, Math.ceil((拒页?.总 ?? 0) / 页量))} 页（总 {拒页?.总 ?? 0} 行）</span>
        <button
          disabled={!拒页 || (翻 + 1) * 页量 >= 拒页.总}
          onClick={() => set翻((f) => f + 1)}
        >
          下一页
        </button>
      </div>
      <Table rows={拒页?.行 ?? []} />
    </div>
  );
}
