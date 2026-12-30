AutoWheel  |  Pi 5 離線檢查  v1.0

這個資料夾只用來檢查環境。它沒有自動啟動功能，不會控制車輪、開啟相機、
探測 I²C 地址、連接網絡、安裝軟件或修改 Pi 設定。不需要 sudo。

將手指從電腦安全退出後，在 Pi 關機時插好，以現有方式啟動。
在 Pi 的終端機或 VNC 桌面內的終端機輸入

    python3 -I -B /boot/firmware/AutoWheel/diagnostics/check.py

如果手動複製到其他位置，在該資料夾輸入

    python3 -I -B check.py

要另外保存報告，可以在指令後加上「 > ~/autowheel-report.json 」。
這會在家目錄新建或覆寫同名檔案。預設只顯示結果。

核對項目
  • board、codename、userspace 和 page_bytes 用於挑選離線套件。
  • packages_installed 只列出檢查清單內已安裝的項目。
  • system_services 只看系統服務，未涵蓋使用者工作階段啟動的 VNC。
  • device_permissions 的 r/w 代表目前使用者的讀寫權限。見到 video 節點
    不代表 OV2710 已能串流。見到 i2c-1 也不代表兩顆 ToF 都正常。
  • power_flags 為 null 表示讀不到狀態。0x0 也不能證明 USB 已取得 5 A
    電源合約。供電要在實際負載及多次冷啟動下檢查。

輸出不含 Wi-Fi 名稱、網絡密碼、IP、USB 序號或帳戶名稱。只需要分享這份
檢查結果。請保留 user-data、network-config 和其他開機檔案在原處。
