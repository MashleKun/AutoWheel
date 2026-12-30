# AutoWheel v2　離線台架及虛擬底盤

這支已更新的 Pi 5 啟動盤支援 `aw-campus`。在 Pi 桌面或 VNC 瀏覽器開啟 http://127.0.0.1:18083/ 。這部 Windows 電腦也可直接執行 [AutoWheel-Campus.cmd](../hardware/pc/pi/AutoWheel-Campus.cmd)，透過 SSH 啟動同一示範。原始唯讀映像的 `aw demo` 仍保留舊版，使用 8080。 [手指使用指南](../hardware/pi5/README.md) · [雙人分工、時間表及證據欄](docs/team.md)

## 先試一次

選升降機大堂，按「開始導航」，觀察直行速度約 0.40 m/s。在「模擬情境」選行人減速後約 0.20 m/s，再選左側落差，兩輪歸零。選正常通行，按解除鎖定，確認沒有自動恢復。切換手動控制，拖動搖桿後放手。再選一次站點，途中關閉頁面，重新連接確認已鎖定。單一瀏覽器工作階段，另一個分頁可能被拒絕。

新版使用 10 樓 PGM 佔用格和走廊轉角規劃虛擬路線，根據仲裁後輪速推算位置，直接注入分級感知結果。模擬的圓形邊界只供介面聯調，沒有驗證實車輪廓、動態避障或 ONNX 辨識。虛擬底盤沒有操作 LYDC-03、DAC、繼電器、馬達或燈帶。Webots 模式接收實際模擬器提供的路徑與位置，在「即時數據」可返回舊版進階控制台。

介面原始碼在 [frontend](frontend/)。從完整 realSim 專案執行 `python autowheel_ws/frontend/build.py` 會重新核對兩份地圖，輸出兩個工作區的離線 HTML。更改後要重建相應 ROS 套件。房間外觀和花園植栽為示意，走廊、碰撞牆體和入口按專案座標繪製。自訂實測地圖不會套用校園底圖。

## 如何一起開發

本目錄是獨立 Git 工作區。原有 Webots 與 `ros2_ws` 可繼續使用。勿將兩個 launch 放進同一 ROS domain。新程序以 Python 寫資料流、規則、測試、介面及虛擬底盤。RF2O、C1、Cartographer、Nav2 和 OpenCV 的重運算沿用 C++ 實作。先理解 Python 的輸入、輸出及測試，暫時不需自己管理指標或再引入 Rust 工具鏈。

| 套件 | 契約與責任 |
|---|---|
| autowheel_bringup | 靜態 TF、相機、雙 ToF 或 TCA、C1 啟動、前方掃描檢查。/scan 為 LaserScan，主影像 /camera/image_raw 及按需別名 /image_raw 為 Image。相機請求 640×480 @ 30 FPS |
| autowheel_slam | RF2O 從 /scan 估計 /odom 及 odom → base_link。手推建圖時由 Cartographer 發佈 map → odom，提供 map_capture。沒有使用模擬器真值。遇無效解或重複時間戳，略過該筆輸出 |
| autowheel_nav2 | 已知地圖用 AMCL 提供 map → odom。需新定位資料、協方差及新鮮 TF 才接受站點。Nav2 的 /aw/nav_raw 經平滑後為 /cmd_vel_nav。地圖與站點要成對換。重新定位時間和成功率待測 |
| autowheel_safety | YOLO11n 行人框與梯級線條啟發式判斷提供 Float32 /vision_speed_scale。/tof/cliff_left、/tof/cliff_right 為 Range 米。左右各自與實測地面基準比較，預設差值超過 0.12 m 或讀數失效時發出 Bool /cliff_estop。僅 safety_mux_node 發佈 Twist /cmd_vel_safe |
| autowheel_chassis | 只接收 /cmd_vel_safe。MockChassisBackend 計算左右速度 v ∓ ω × 輪距 / 2。/aw/wheels 顯示模擬結果，硬件後端一律拒絕。300 ms 未收到命令，下次 20 ms 回調歸零。作業系統調度可能再延遲 |
| autowheel_webui | 單一控制工作階段。/cmd_vel_web、/aw/station、/aw/heartbeat、/aw/control。讀取 /aw/status、/aw/wheels、/aw/ground、/aw/route、/aw/vision，預覽 /aw/lights 及 /status_led_color。只記數據，不儲存畫面 |

仲裁模式分為 idle、web 及 nav。兩個來源互斥。上限 0.50 m/s、0.85 rad/s。指令過期 250 ms、心跳過期 300 ms、任一 ToF 過期 300 ms、掃描過期 400 ms、視覺過期 650 ms 時，操作中的仲裁器鎖定。解除故障後要重新確認及發指令。每個時間均為軟件判斷閾值，不能當作實車剎車時間。相機、ToF 與前向雷達未覆蓋後方和所有轉向風險。此版本只供台架使用。

## WSL2 或 Ubuntu 22.04 + Humble

這部 Windows 電腦可雙擊 [AutoWheel-Demo.cmd](AutoWheel-Demo.cmd)，啟動後打開 http://127.0.0.1:18080/ 。只啟動模擬流程，結束按 Ctrl+C。手指上的 Pi 版仍用 8080。使用 WSL 內原本的普通用戶，勿以 sudo 啟動。命令列的 `AutoWheel-Demo.cmd --check` 可重跑單元測試。

交接時請先載入 Humble，再核對 Python 環境。Ubuntu 的 OpenCV 4.5.4 無法載入此 ONNX，這部 WSL 使用 OpenCV 4.11.0、NumPy 1.26.4，Pi 獨立映像用 OpenCV 4.10.0。新電腦使用 ROS 2 的 Python 3.10，避免同時裝多個 OpenCV 發行包。壓縮包包含原始碼及模型，沒有附上 Windows、WSL、ROS 安裝環境。第三方來源見 [upstream.md](docs/upstream.md)。

在有 Humble、colcon、Cartographer ROS、Nav2、tf2_ros、Eigen3、FastAPI、uvicorn、websockets、PyYAML、NumPy 及能讀取模型的 OpenCV 的電腦執行。C1 需要另裝 sllidar_ros2，實體 ToF 需要 smbus2 與 VL53L1X 驅動。上述實機依賴已放進 Pi 映像。WSL 不需要裝 ARM64 映像。

```bash
cd autowheel_ws
bash scripts/build.sh
bash scripts/start.sh
# 另一個終端，在 autowheel_ws 執行
source /opt/ros/humble/setup.bash
python3 tests/unit/test_core.py -v
bash tests/ros/run.sh
# 有 Chrome、Python Playwright 的電腦，確認連到本示範頁後執行
python3 tests/web/test_panel.py http://127.0.0.1:8080
```

`tests/ros/run.sh` 使用本機獨立 domain 103、104，生成靜止房間掃描，驗證里程計、地圖輸出及 Nav2 生命週期。測試會給 AMCL 一個初始位置，沒有驗證全局重定位精度。電腦啟動其他模式可用 `bash scripts/start.sh profile:=mapping port:=18081`。資料由對應 domain 的另一個節點提供。完整參數在 `src/autowheel_bringup/launch/autowheel_all.launch.py`。雙 ToF 在命令列用 `topology:=dual` 或 `topology:=tca`。

## 實驗證據

用 `python3 scripts/metrics.py 路徑/bench_....csv` 顯示峰值指令、狀態轉換和觀測到的落差訊息至零速狀態時間。跨 topic 收件次序會有偏差。不能由模擬輪速計算真實制動距離。正式報告要記錄失敗試次、分母及獨立地面真值，並區分合成、手推、靜止與真車。

Pi 使用實體安裝候選值，原點為後輪軸中點的地面投影。舊仿真座標與雷達安裝側不同，沿用其原始設定。請核實 `src/autowheel_bringup/config/bench.yaml`。不得用舊地圖和未核實站點作實車導航。RF2O 原始授權見 `src/rf2o_laser_odometry/LICENSE`。模型取自本專案離線匯出，對外發佈前須核實各第三方授權。
