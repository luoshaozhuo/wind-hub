# WindHub original_db

Release-owned, read-only SQLite baseline. Schema 2.1.0, pinned to the release qualification configuration file listed in the manifest.

- Includes all rows from the release protocol, data type, IEC 104, quantity/unit and business-point dictionaries; no rows were renamed or hand-curated.
- Keeps the complete release schema and a neutral Config Service self-record required by the schema consumer. All 39 other non-dictionary tables are empty, including farms, device models and instances, point tables and bindings, brokers, outputs, deployed services and tasks.
- Device categories remain application choices; schema 2.1.0 does not have a standalone device-category table. Do not create dummy device models.
- Treat the file as immutable. Copy it for a new farm or a new installation; do not replace a user's previously imported active DB on release upgrade.
- To regenerate from a trusted release checkout:

      python build_original_db.py /path/to/deploy/windhub_configuration.sqlite3 original_db.sqlite3 \
        --source-revision "$(git -C /path/to/release-checkout rev-parse HEAD)" \
        --manifest original_db.manifest.json

Check the manifest's input and output SHA-256 and review the contents on each release. The builder refuses unknown schema versions rather than guessing which data is safe to seed. Web Admin bundles this exact binary and verifies its size and digest before using a copy for a new 2.1.0 DB. Import, reopen and adding a farm to an existing DB do not load the baseline or replace existing records. The compatibility drawer may fetch a separate read-only IEC 104 reference; it never writes it back. The imported source was checked byte-for-byte against the qualification snapshot at the manifest revision before building. Web Server packaging can consume this same file and manifest.

## 发布用两份 SQLite

| 文件 | 发布政策 | 用途 |
| --- | --- | --- |
| original_db.sqlite3 | 必带 | 未带预载库时的启动基线，也是新建空白数据库的只读基线；只含字典及最小配置服务自身记录。 |
| default_db.sqlite3 | 可选 | 合成的「海岬风光储示例场」；仅供离线查阅和演示，不是站点交付配置。 |

- 示例库由本目录的 build_default_db.py 从已校验的原始库重新生成；包含 18 台模拟风光储设备、ADS / Modbus / IEC 104、测点及分组、输出目标和 5 类任务模板。设备、代理、输出、业务服务和任务全部停用，只启用供 UI 选择的示例风场。所有网络地址为保留文档地址、回环地址或 .invalid 域名。不会自动推送或下发。

- 真实 Web 发布使用同一静态 dist 目录部署到 Web Server，不另起运行服务。常规 npm run build 始终提供 config-presets/original_db.sqlite3 和其清单。给 Web 发布加示例库时运行 WINDHUB_INCLUDE_DEFAULT_DB=1 npm run build（PowerShell 先设 $env:WINDHUB_INCLUDE_DEFAULT_DB='1'）。私有 Mock 构建默认含示例库。首次启动且未打开 DB 时优先加载该预载库，选择按 ID 排序后的首个启用风场；构建未带预载库时自动打开 original_db，当前风场为空。已有 DB 不变，可在项目设定明确确认后替换或手动导入。实时 API 模式继续以服务返回的配置为准，不把本地预载库下发到服务。

- 离线发布工具 deploy/build_release.py 同样把 original_db 与清单放到 deploy/config-presets/。需要可选库时加 --include-default-db；现有 deploy/windhub_configuration.sqlite3 启动配置及线上选择逻辑保持原样。
