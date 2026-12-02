# Mac 本機遊玩與手動同步

適用於已配對這支 iPhone、裝有 Xcode 開發工具的 Apple Silicon Mac。遊戲與存檔在各自裝置執行，遊玩時不依賴手機或 Mac 上的遠端伺服器。

桌面入口：
- **魔女兵器 Mac.app**：以滑鼠點擊或按住拖曳，對應原版觸控；Esc 返回，⌘Q 結束。
- **魔女兵器存檔同步.app**：先結束兩邊遊戲，在 iPhone 多工畫面關閉 LiveContainer，再選 iPhone → Mac 或 Mac → iPhone。切換裝置前同步，不要同時在兩台累積進度。

同步僅轉移原有主要存檔、離線設定與 Unity 玩家設定，不轉移數 GB 的遊戲資源或統計 SDK 裝置資料。目的端覆蓋前會在 `~/Library/Application Support/WitchWeaponMac/backups` 保存備份。Mac 端同步中斷會在下次啟動時還原前一份資料。傳回 iPhone 時會先建立復原記錄，再驗證寫入結果；失敗會嘗試還原備份並再次校驗。中斷後重開同步工具會先復原上一筆傳送。檔案集合不同時會拒絕覆蓋。

本機資料：`~/Library/Application Support/WitchWeaponMac/data`；記錄：同目錄上一層的 `game.log`。手機裝置與 LiveContainer 資料目錄設定放在該目錄的 `device.json`，不進 Git。更換 LiveContainer App 或遊戲資料容器後須更新設定。

重建：
```
python3 macos-port/build.py --husk /path/to/witchweapon-husk --apk /path/to/bundled.apk \
  --device DEVICE_UDID --container LIVECONTAINER_BUNDLE_ID --guest GUEST_DATA_UUID
```

使用目前 Husk Mac 相容層與打包 APK，並將已安裝 VS Code 的 ANGLE 複製進 App。APFS 採用檔案複製寫入共享，完整 App 邏輯大小約 1.9 GB；首次執行另建立原生程式庫與快取。

已驗證：Mac 啟動與滑鼠進入主畫面、讀取手機角色進度、執行中同步拒絕覆蓋；10 項存檔完整性與中斷復原測試。手機 → Mac 已實際複製並校驗。Mac → 手機尚未以真實進度覆寫驗證，未為測試強制結束手機遊戲。
