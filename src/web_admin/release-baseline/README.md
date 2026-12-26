# Web Admin 配置库测试样本

本目录的 SQLite 文件和清单用于空库录入、示例数据与结构回归测试，不进入启动流程和发布包。

Web App 以 `deploy/windhub_configuration.sqlite3` 为唯一初始化来源。Mock 构建校验文件摘要并提供本地副本，正式环境从 Web Server 的工作库接口读取。已有工作库时不会因重启、刷新或升级被覆盖。新建风场复用当前工作库的基础定义。
