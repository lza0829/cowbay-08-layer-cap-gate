import React, { useEffect, useState } from "react";
import { get, post } from "../api.js";

export default function 总览台() {
  const [概, set概] = useState(null);
  const [空桩, set空桩] = useState([]);
  const [层徽, set层徽] = useState([]);
  const [错, set错] = useState("");
  const 刷 = async () => {
    set错("");
    set概(await get("/总览"));
    set空桩(await get("/空桩"));
    // 总览台层徽与核证同源：只展示 /容量核证 回包，禁本地加减
    set层徽(await get("/容量核证"));
  };
  useEffect(() => {
    刷().catch((e) => set错(String(e)));
  }, []);
  const 跑 = async (fn) => {
    try {
      set错("");
      await fn();
      await 刷();
    } catch (e) {
      set错(String(e));
    }
  };
  return (
    <div className="卡">
      <h2>总览台</h2>
      <p>清台后打快照，再克隆；强删被引用快照应落删账。</p>
      <div className="钮行">
        <button className="主" onClick={() => 跑(() => post("/演示清台"))}>演示清台</button>
        <button onClick={() => 跑(() => post("/演示快照", { 卷号: "卷甲" }))}>演示快照</button>
        <button onClick={() => 刷().catch((e) => set错(String(e)))}>刷新</button>
      </div>
      {错 && <p className="错">{错}</p>}
      {层徽?.length > 0 && (
        <>
          <h2 style={{ marginTop: 18 }}>宿主卷层徽（同源容量核证，禁本地加减）</h2>
          <div className="徽行">
            {层徽.map((r) => (
              <span key={r.卷号} className={`层徽${r.顶格 ? " 顶" : ""}`}>
                {r.卷号} · 层 {r.已占}/{r.上限}
                {r.顶格 ? " · 顶格" : ` · 余${r.余量}`} · 钉{r.钉中层数} · {r.册层对拍} · {r.核对点}
                {r.有拒 ? ` · 拒${r.拒数}` : ""}
              </span>
            ))}
          </div>
        </>
      )}
      {概 && (
        <div className="格">
          {Object.entries(概).map(([k, v]) => (
            <div className="项" key={k}>
              {k}
              <b>{v}</b>
            </div>
          ))}
        </div>
      )}
      <h2 style={{ marginTop: 18 }}>空桩</h2>
      <p>邻题扩展入口，当前均为空态。</p>
      <div className="表壳">
        <table>
          <thead>
            <tr>
              <th>名</th>
              <th>说明</th>
              <th>态</th>
            </tr>
          </thead>
          <tbody>
            {空桩.map((r) => (
              <tr key={r.名}>
                <td>{r.名}</td>
                <td>{r.说明}</td>
                <td>{r.态}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
