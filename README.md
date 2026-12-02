# 程式助手 · 本機升級版
來源：gujiu502/Program-Assistant 的公開 main 原始程式（基線 commit 30e40160d7e9ce9ad89560e1c7b0b59228b38fbd）。

## 執行
Windows，Python 3.12，Pillow。以 PowerShell 執行 `python -m pip install Pillow`（若尚未安裝），然後 `python .\助手.py --data-dir .\my-shortcuts`。可指定一個舊版 apps.json/config.txt 的**備份副本**所在資料夾。程式不會自動讀取或搬動個人資料。

## 升級
依兩張 ImgGen 圖板重做原生視窗，含空白、清單、程式新增、刪除確認、剪貼簿匯入確認、無法啟動與背景設定。Windows 官方式檔案與資料夾選擇器維持原樣。新增/開啟/移除/匯入/匯出/背景使用文字加系統圖示。匯入先驗證格式再確認，且不會自動執行匯入的檔案；移除只移除一個捷徑，不會刪掉原始文件。支援工作資料夾預設值、明確的啟動和寫入錯誤；相容舊版五欄 JSON，持久化採原子替換。

## 驗收
`python -B -m unittest -v`：3 個測試通過。Windows 實際 Tk 視窗載入；驗證工具列圖示、空清單、開啟新增與背景設定、點擊開啟時正確分派、剪貼簿匯出、拒絕錯誤匯入、確認刪除及匯入後重開讀取。未在你的實際捷徑/設定上執行，也未執行真實第三方程式或製作 EXE。本包為可直接執行的 Python 程式碼。


設計稿位於 docs/ui。
