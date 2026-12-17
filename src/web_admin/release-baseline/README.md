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
| working_db.sqlite3 | 可选 | 首次启动用的工作库。当前随包版本为合成的「海岬风光储示例场」，不是站点交付配置。 |

- 示例库由本目录的 build_default_db.py 从已校验的原始库重新生成；包含 18 台模拟风光储设备、ADS / Modbus / IEC 104、测点及分组、输出目标和 5 类任务模板。设备、代理、输出、业务服务和任务全部停用，只启用供 UI 选择的示例风场。所有网络地址为保留文档地址、回环地址或 .invalid 域名。不会自动推送或下发。

- 发布静态目录 `config-presets/` 必带 `original_db.sqlite3` 及其清单。Mock 默认携带 `working_db.sqlite3`。其他 Web 构建可用 `WINDHUB_INCLUDE_WORKING_DB=1 npm run build` 携带它（兼容原 `WINDHUB_INCLUDE_DEFAULT_DB`）。离线发布同样支持 `--include-working-db`（兼容原 `--include-default-db`）。生成器仍使用 `default_db.sqlite3` 作为输入产物名。
- Mock 启动直接打开已持久化的工作库；只有不存在时才以随包工作库初始化，或复制必带原始库作工作库。原始库不选风场，随包工作库选第一个启用风场。项目设定只保留「上传 DB」的整库替换入口，修改及导出均使用同一工作库，不改发布文件。
- Web Server 接入时应把工作库放在持久可写目录，已有文件不覆盖；部署资产只作初始化输入。当前分支没有该 Web Server 的 HTTP 工作库写入接口，生产 API 和独立 Configuration Service 的启动配置不由 Mock 改写，上传也不会自动下发。
