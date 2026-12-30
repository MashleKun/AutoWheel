"""Build the offline bench report from the saved comparison and ROS measurements."""
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
CASES = {
    "vision": "視覺結果停止發布",
    "scan": "雷達掃描停止發布",
    "mux": "仲裁程式中止",
    "heartbeat": "心跳訊號中斷",
    "left": "左 ToF 停止更新",
    "right": "右 ToF 停止更新",
    "invalid_right": "右 ToF 傳回無效值",
    "drop_left": "左 ToF 距離突增",
}


def read(name):
    return [json.loads(line) for line in (ROOT / name).read_text(encoding="utf-8-sig").splitlines()]


def report():
    rows = []
    for label, stamp in [("原線", "20261230-203908"), ("新線", "new-20261230-205144")]:
        ids = read(f"id-{stamp}.jsonl")[-1]
        data = read("range-" + stamp.replace("203908", "204052") + ".jsonl")[-1]
        if ids["pairs"] != 6000 or data["seconds"] != 120:
            raise ValueError("Incomplete test")
        for side, name in [("1", "左"), ("2", "右")]:
            valid = sum(ids["counts"][side + "-" + method].get("ok", 0)
                        for method in ("split", "combined"))
            stats = data["stats"][side]
            rows.append(f'<tr><th>{label} · {name}</th><td>{valid:,} / 12,000</td>'
                        f'<td>{stats["valid"]:,}</td><td>{stats.get("invalid", 0)}</td>'
                        f'<td>{data["maxgap"][side] * 1000:.0f} ms</td></tr>')
    live = read("live-20261230-210213.jsonl")[-1]
    cards = []
    for key, label in [("left", "左 ToF"), ("right", "右 ToF"), ("scan", "雷達 C1"), ("raw", "USB 相機")]:
        s = live["stats"][key]
        hz = (s["last"] - s["first"]) / live["seconds"]
        cards.append(f'<div>{label}<strong>{hz:.1f} Hz</strong>'
                     f'逾時 {s["stale"]}　無效 {s["invalid"]}</div>')
    timings = {key: [] for key in CASES}
    for i in (1, 2, 3):
        trials = read(f"ros-mock-20261230-{i}.jsonl")
        if len(trials) != len(CASES) or {t["fault"] for t in trials} != set(CASES):
            raise ValueError("Incomplete mock cases")
        for t in trials:
            if t["backend"] != "mock" or (t["fault"] != "mux" and not t["latched"]):
                raise ValueError("Check fault feedback")
            timings[t["fault"]].append(t["first_zero_ms"])
    bars = []
    for key, name in CASES.items():
        values = timings[key]
        med = median(values)
        bars.append(f'<div class="row"><span>{name}</span><span class="track">'
                    f'<i style="width:{med/7:.3f}%"></i></span><b>{med:.1f}</b>'
                    f'<small>{min(values):.1f} – {max(values):.1f}</small></div>')
    return f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoWheel | 2026-12-30 桌面驗證</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eff3f6;color:#152f40;font:15px/1.55
"Segoe UI","Microsoft JhengHei",sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:920px;margin:auto;padding:4%;background:white}}header,.cards,.row{{display:grid;align-items:center}}
header{{grid-template-columns:1fr auto;color:#08665e;font-weight:700;letter-spacing:1px}}
h1{{font-size:clamp(23px,4vw,32px);margin:.4em 0}}h2{{font-size:18px;margin:1.2em 0 .5em;border-top:1px solid #d7e1e5;padding-top:.6em}}
p{{margin:.5em 0;color:#425c6c}}.cards{{grid-template-columns:repeat(4,1fr);gap:8px}}
.cards div{{padding:12px;background:#ebf6f4;color:#12554f;border-radius:8px;font-size:13px}}
strong{{display:block;font-size:23px}}table{{border-collapse:collapse;width:100%;text-align:right}}
td,th{{padding:5px;border-bottom:1px solid #e1e9ef}}th:first-child{{text-align:left}}
thead,.row:first-child{{color:#486577;font-size:13px}}
.row{{grid-template-columns:170px 1fr 68px 132px;text-align:right;gap:8px;padding:3px 0}}
.row span:first-child{{text-align:left}}.track{{background:#eef3f7}}
i{{display:block;height:10px;background:#107d75;min-width:2px}}small{{color:#486577}}
aside{{background:#fff4df;color:#70470e;padding:10px;margin-top:12px;border-left:3px solid #c8841b}}
@media(max-width:640px){{body{{font-size:12px}}.cards{{grid-template-columns:1fr 1fr}}
.row{{grid-template-columns:113px 1fr 42px 84px;gap:3px}}.row:first-child,thead{{font-size:11px}}td,th{{padding:3px}}}}
@page{{size:A4;margin:12mm}}@media print{{body{{font-size:12px;background:white;print-color-adjust:exact}}
main{{padding:0}}h2{{margin-top:.75em}}.row{{padding:2px 0}}}}
</style><main><header>AutoWheel　/　BENCH TEST <span>2026.12.30</span></header>
<h1>雙 ToF 換線對照與模擬停車測試</h1>
<p>左側更換四條杜邦線，兩顆 VL53L1X 分別直連 Pi 5 的 I²C-1 和 I²C-2。裝置放在桌面，沒有接入輪椅動力系統。</p>
<h2>01　實物同時運行 · {live["seconds"]:.0f} 秒</h2>
<section class="cards">{''.join(cards)}</section>
<p>監測頁共取樣 {live["samples"]:,} 次。平均頻率按訊息計數差計算。逾時及無效欄統計取樣時的狀態，不能排除兩次取樣間的短暫異常。</p>
<h2>02　獨立測距 · 每輪 120 秒</h2>
<table><thead><tr><th>線組</th><th>型號正確次數</th><th>有效距離</th><th>無效距離</th><th>最長更新間隔</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p>換線前另有一次故障，左側兩種讀法均回傳 EA AA 10，正常為 EA CC 10。兩輪短測都通過，仍無法單獨判定原線損壞或接頭未插穩。</p>
<h2>03　ROS 2 模擬故障 · 每項三輪</h2>
<section><div class="row"><span>模擬情境</span><span>中位數 · 0 至 700 ms</span><b>ms</b><small>最小至最大 · ms</small></div>
{''.join(bars)}</section>
<p>WSL2 本機測試由注入故障開始計時，到第一次收到模擬左右輪同時為零為止。停止發布需等候超時判斷。七項輸入故障在訊號恢復後仍保持停止，仲裁程式中止則由底盤看門狗歸零。</p>
<aside>以上數據只反映桌面通訊及模擬軟件反應。實車防跌落、物理制動時間與停止距離均未驗證。</aside>
</main></html>"""


if __name__ == "__main__":
    (ROOT / "bench-20261230.html").write_text(report(), encoding="utf-8")
