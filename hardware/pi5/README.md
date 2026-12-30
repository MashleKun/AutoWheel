# AutoWheel v2　離線台架與虛擬底盤

保留原 Pi OS、VNC、SSH 及網絡。Pi 5 開機後可以不用外網，從原有桌面或 VNC 的終端執行 `aw test`，亦可在應用程式選單選 AutoWheel Offline Test。桌面捷徑若有信任提示，可改用終端。沒有設定任何自動駕駛、開鏡頭、雷達旋轉或上傳行為。桌面登入時若載入 XDG 自動啟動，只更新 `~/AutoWheel/reports/host.json`。

## 第一次開機

1. 先在輪椅驅動斷開的台架上，用已驗證的 Pi 5 電源測試手指冷啟動。首次先不接 GPIO 及額外 USB 設備。原有登入和 VNC 方式不變，沒有新增熱點或更改密碼。
2. `aw check` 顯示硬件及系統盤點，`aw devices` 列出設備。I²C 只列出控制器，沒有掃地址。核實匯流排和 USB 裝置，不要猜編號。
3. `aw test` 使用模擬 ToF 資料、合成影像及本機 ROS 2 收發，第一次啟動需載入映像。沒有安裝步驟，也不會打開硬件。要核對檔案可另執行 `aw verify`。
4. 之後才逐一接上已確認的感測器，斷電接線，確認訊號均為 3.3 V 相容。請勿把任何測試線接到原車搖桿、制動或馬達。

## 台架測試

每個命令分開一個終端，按 Ctrl+C 停止。下表的裝置號碼是示例。相機兩個模式只選其一。鏡頭及雷達要先用 `aw devices` 核對，雷達被啟動時會轉動。

| 命令 | 功能 |
|---|---|
| `aw camera /dev/video0` | V4L2 相機，請求 640×480 及 15 fps，實際幀率依硬件而定。發佈 /camera/image_raw |
| `aw person /dev/video0` | 同一相機加 YOLO11n 320 × 320 OpenCV 推理，另發佈 /vision/hud_image。只顯示偵測，沒有制動功能 |
| `aw lidar /dev/ttyUSB0` | 已確認的 C1 USB 串口，460800，/scan，lidar_link。不要接到其他串口 |
| `aw tof left 1` | 獨立 I²C 1 左側，/tof/cliff_left，單位 m |
| `aw tof right 2` | 獨立 I²C 2 右側，/tof/cliff_right，單位 m |
| `aw ros` | 進入 ROS 2 Humble 終端。可用 ros2 topic list、ros2 topic hz /scan 或 ros2 topic hz /camera/image_raw，exit 離開 |

## 開啟系統

在 Pi 桌面或 VNC 輸入 `aw demo`。待終端顯示節點啟動後，在同一台 Pi 的瀏覽器開啟 http://127.0.0.1:8080 。無需接任何感測器。選升降機、行人、左側落差、正常、解除鎖定，觀察模擬輪速及燈效。只開一個操作頁面。切換模式時先 Ctrl+C 停掉原本那一組。

| 命令 | 場景與限制 |
|---|---|
| `aw demo` 或 `aw demo lan` | 虛擬場景，無任何裝置映射。另開 `aw demo-ros` 查看 domain 83 |
| `aw pair tca` | 實物 TCA9548A 預設 0x70，I²C 1 的 CH0 左、CH1 右，兩個地址均為 0x29。不要同時跑單顆工具 |
| `aw pair dual` | 實物左右各一條匯流排，1 左 2 右，無 TCA。接線前確認裝置編號和 GPIO 功能 |
| `aw bench` | 只起處理節點，接收同一 domain 另開的獨立感測命令。沒有完整資料時顯示停止 |
| `aw bench tca /dev/ttyUSB0 /dev/video0` | 一次開啟攝像頭、C1 和雙 ToF。將 tca 換成 dual 可改用獨立匯流排。相機請求 30 FPS，視覺推理頻率另計 |
| `aw mapping laser /dev/ttyUSB0` | 手推建圖，會啟動 C1。確認 TF 與安裝一致。另一終端用 `aw save-map` 儲存至 ~/AutoWheel/maps/。缺相機和 ToF 時儀表保持停止 |
| `aw navigation tca /dev/ttyUSB0 /dev/video0` | 使用自己的地圖、站點及 AMCL。可換成 dual。提供 Nav2 的模擬速度，不驅動底盤。啟動後按重新定位，沒有可靠位置時站點操作停用 |
| `aw ros` | 實物感測 domain 82。用 `ros2 topic echo /tof/cliff_left --once --qos-reliability best_effort` 或 `ros2 topic hz /scan` 檢查。需要查看示範才用 aw demo-ros |

### 手機

Pi 和手機在同一個可信任的局域網，允許客戶端互通即可。示範用 `aw demo lan`，其餘整組命令也可在結尾加 lan。只限可信網絡，HTTP 未加密，切勿做外網轉發。另開終端執行 `aw announce` 查看 IP 及臨時發佈 http://wheelchair.local:8080 。Avahi 不可用、名稱撞車或熱點不支援多播時，用列出的 IP 或回到 Pi 本機。輸入啟動終端本次顯示的 LAN key。每次重新啟動會更換。沒有改動主機名稱、密碼、Wi-Fi 或 VNC 設定。

### 接線與校準

斷電後接線，GPIO 必須是 3.3 V 相容，先確認黑色模組的供電、上拉和接腳。TCA 接 GP2、GP3，僅選通一個通道。雙路直連或無 TCA 的 Rev C 接 GP2、GP3 及 GP4、GP5。兩顆同地址模組不要並接同一條線。上電後先用 aw devices 確認匯流排。兩芯 Type-C 線無法證明 Pi 會識別 5 A，請用已驗證電源測試。

將 ~/AutoWheel/examples/bench.yaml 複製到 ~/AutoWheel/config/bench.yaml 再改。核實後輪軸原點、實際雷達安裝側、相機和雙 ToF 位置與角度，量度腳踏及外輪輪廓和左右平地距離。預設皆是假設。mapping 與 navigation 讀這份設定。儲存地圖後，保留原 .pgm 檔名，複製對應 YAML 成 maps/current.yaml，確認 image 欄指向該 pgm。按 examples/stations.yaml 的 campus 欄格式寫 maps/stations.yaml，值是自己地圖中的 x、y 米及 yaw 弧度。範例座標不能套用到實際走廊。

已辨識雷達串口後，可在 Pi 主機執行 `bash /opt/autowheel/scripts/bind_c1.sh /dev/ttyUSB0` 預覽規則。確認轉接器序號唯一後才用 `sudo bash /opt/autowheel/scripts/bind_c1.sh /dev/ttyUSB0 --install`，重接後改用 /dev/aw-c1。無唯一序號時每次重新確認。沒有自動掃描或綁定原車控制器。

### 資料與復原

CSV 位於 ~/AutoWheel/reports。用 `python3 /opt/autowheel/scripts/metrics.py ~/AutoWheel/reports/bench_*.csv` 摘要。量的是軟件事件順序，無法證明真車已制動。工作區說明和分工見 ~/AutoWheel/examples/。

Pi OS 使用 Bubblewrap，按需唯讀掛載 /opt/autowheel/humble.sqfs 至 /opt/autowheel/ros。內含 Ubuntu 22.04 ARM64、Humble、C1、RF2O、Cartographer、Nav2、OpenCV 和模型。/work 映射 ~/AutoWheel，程式源碼在映像內 /aw/src。Fast DDS 只用共享記憶體。各 ROS 終端共用主機網絡命名空間，讓不同終端能互相發現。面板預設只聽 127.0.0.1。aw test 獨立測試時隔離網絡。沒有實作實物底盤、繼電器、硬急停或 WS2812B 輸出。

`aw verify` 校驗離線檔案。第一版完整副本保留於 /opt/autowheel-v1。若要回退，先退出所有 aw 程式，停用該次 automount 及 mount，確認掛載已解除，再由管理員保留新版並將舊目錄換回 /opt/autowheel。不要在掛載中移動目錄。

如需檢查掛載，使用 `systemctl status opt-autowheel-ros.automount opt-autowheel-ros.mount`。若自動掛載未生效，可在 Pi 上使用 `sudo systemctl start opt-autowheel-ros.mount` 再執行 `aw test`。日常使用不需 sudo。原裝 config.txt 副本在 /opt/autowheel/backup/config.txt.before 以及手指開機分區 AutoWheel/backup/。手動回復 GPIO 設定可刪除 config.txt 內 AutoWheel 的起止註解和兩者之間新增的內容，然後重啟。請保留原有的 [all] 區段。
