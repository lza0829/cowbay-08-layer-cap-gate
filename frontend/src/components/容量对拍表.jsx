import React from "react";

/**
 * 容量仪表与层数对拍表（单独交付）。
 * 数据只来自 /容量核证 同源回包：总览台层徽与本对拍表同源，禁本地加减。
 * 容量册.已占 是唯一计数源；钉中层数 仅作对拍，不参与放行。
 */
export default function 容量对拍表({ 核证行 }) {
  if (!核证行?.length) return <p className="空">暂无容量核证</p>;
  return (
    <div className="表壳">
      <table>
        <thead>
          <tr>
            <th>卷号</th>
            <th>容量仪表（已占/上限）</th>
            <th>钉中层数</th>
            <th>仪表·层数对拍</th>
            <th>半写票</th>
            <th>拒有无</th>
            <th>末容证号（同屏可对拍）</th>
            <th>核对点</th>
          </tr>
        </thead>
        <tbody>
          {核证行.map((r) => {
            const 百分 = r.上限 ? Math.min(100, Math.round((r.已占 / r.上限) * 100)) : 0;
            const 同位 = r.册层对拍 === "同位";
            return (
              <tr key={r.卷号}>
                <td>{r.卷号}</td>
                <td style={{ minWidth: 180 }}>
                  <div className="仪表" aria-label={`已占 ${r.已占} 上限 ${r.上限}`}>
                    <div
                      className={`仪表条${r.顶格 ? " 顶" : ""}`}
                      style={{ width: `${百分}%` }}
                    />
                    <span className="仪表字">
                      {r.已占}/{r.上限}
                      {r.顶格 ? " 顶格" : ` 余${r.余量}`}
                    </span>
                  </div>
                </td>
                <td>{r.钉中层数}</td>
                <td className={同位 ? "符" : "不符"}>
                  {r.册层对拍}（册{ r.已占 }·层{ r.钉中层数 }）
                </td>
                <td>{r.半写票数}</td>
                <td>{r.有拒 ? `有拒×${r.拒数}` : "无"}</td>
                <td className="票号">{r.末容证号 || "—"}</td>
                <td className={r.核对点 === "符" ? "符" : "不符"}>{r.核对点}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
