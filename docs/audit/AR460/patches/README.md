# 四步独立修复

基线 02dfdcab38a7ae8cbd3e1a6f10bbb5d3f18677a2，Tree 7f466117eb4d0996c0a12384e8be13dc17f454b7。独立工作树按 fixture.patch 修改，只直接引用生成消息模块并用 inspect.unwrap 取原函数。未变更断言、阈值、输入和产品路径。独立索引 write-tree 结果见 tree。证据在 runtime.tar.gz 的 strict.log、fix.log。原版 15 个文件中 1 个文件报两处类型错误，副本同范围通过，记录查询 3 例通过。第一步未单独重建或运行部署，运行服务不含该测试文件，不能签发修复版准出。第一步无产品增量。

系统原版另暴露单目标路由的 _Recorder 缺少 offer_routed_item。第二步在前述副本修正测试替身，原始错误见 runtime.tar.gz 内 system.log。以第二步 recorder.patch 增量衔接第一步，累计 Tree 见 tree2。两个测试文件合计 7 项通过，见 fixture.log。未修改产品、门禁或测试判据，补丁未加入候选。两步均仅修改 pytest，业务容器不打包 tests。副本没有独立业务运行分母。

第三步 pool.patch 为 TDengine 连接池关闭修复和回归。应用顺序为 fixture.patch、recorder.patch、pool.patch，对应 tree、tree2、tree3。第三步累计修复树包含一个产品文件、三个测试文件。无修复提交 SHA，Git 对象由临时索引 write-tree 产生。原始失败和复测分别见 cancelbefore.log、cancelafter.log。修复镜像依据 tree3 另行构建，构建参数明确标注 tree，重新运行同代交叉短场与 Storage 停启。不得用于签发原候选。
补丁均用 gzip -n 保存。解压后用 sha256sum -c patches.sha256 核验。已从基线临时索引按顺序逐步应用全部四份补丁并核对 Tree，结果见 replay.txt。

第四步 entry.patch 在 tree3 上仅补两个测试替身的输入。Python 入口读 argv，EE 部署前置需要 Storage 身份和独立令牌。源码中的重复单字符只作模拟输入。保留旧断言、原始失败和同一判据，不改任何门禁代码。该步 Tree 见 tree4。复测两个文件共 9 项通过，重建镜像和源码比对见 runtime.tar.gz 的 entry.log 和 out/entry.sha。第四步未用于任何业务分母，部署回归对应第三步。
