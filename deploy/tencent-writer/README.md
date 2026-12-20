# 腾讯云站主编辑器

入口为 https://nlearn.net/write/ 。Caddy 仅为该域名的写作页面、指定静态资源和写作 API 开通例外，其他请求仍重定向至原 www 站点。旧 IP 的 /write/ 和 qingyan.cc 的同一路径只负责跳转或应用户操作带入浏览器中的旧正文。旧来源不能读取登录状态和新编辑器数据。

## 使用

登录后点「栏目权限」，选择栏目，输入两次6 到 128 位的独立阅读密码。上锁和改密会更新腾讯云的访问策略。取消上锁会恢复公开阅读。文章标题、搜索索引、目录和独占的文章媒体会从腾讯云对外目录移除，栏目名及原链接保留为阅读入口。GitHub、历史下载、第三方平台、独立外部报告和视频不受此权限限制。量化栏目强制上锁，只能修改密码。缺少密码配置时拒绝阅读。验证成功后可阅读一小时，点击「重新上锁」可立即退出。

阅读会话与站主会话分开，有效期一小时，改密会使旧会话失效。专用阅读页从服务器本地的已发布快照取文，按栏目鉴权。阅读页仅支持安全的 Markdown 子集，不运行原稿内的 HTML 脚本。

首次登录用本站专用口令。浏览器使用 Secure、HttpOnly、SameSite=Strict 的站主会话，最长 7 天，服务重启会使会话失效。离开共享设备前先保存私有草稿、新建空白文章再退出。退出本身不会清空浏览器存储。

标题、摘要、栏目、章节和正文保存在当前浏览器。Ctrl+S 将草稿写入私有原稿库。点击「发布到腾讯云」后等待主站构建，量化等上锁栏目通过受保护的阅读页提供内容。

在「发布管理」搜索已上线文章，点击「发布到 GitHub」并确认后，GitHub Pages 将公开该文章、相关附件及后续更新。点击「从 GitHub 撤下」只取消公开站分发，历史提交、外部资源及已有副本仍可能公开。列表显示同步设置，实际生效时间取决于构建。已发布文章继续使用原 CMS 修改。

私有库的 tencent.yml 用固定版本的站点模板生成主站，服务器 mirror.py 按私有提交拉取并验证产物。更新模板、导出脚本或构建定义时，检查并同步更新 mirror.py 的 PINS。量化由同一提交的阅读快照提供。publish.yml 独立导出 github-pages.json 选中的已发布公开原稿及其引用的媒体。栏目和章节定义仍共享。不要使用公开站产物覆盖腾讯云。

## 维护

- 栏目锁在腾讯云服务器的 /opt/blog-writer 下实现。/var/lib/blog-views/current 指向当期视图，locks.json 和 reader.json 只允许服务端读取，Caddy 仅托管该视图的 site 子目录。备份锁策略时按秘密资料处理。禁止将原始 8088 镜像直接暴露在公网。
- 自动同步成功后，blog-mirror.service 的 ExecStartPost 执行 views.py。刷新视图和更改权限共用文件锁，并在视图生成完成后原子切换。测试使用 `rtk proxy python deploy/tencent-writer/test_access.py`。完整视图测试需在腾讯云服务器的隔离临时目录运行。
- 权限版部署包在服务器 /root/blog-mirror-50247820357/access-v1，安装脚本为 install-access.py。构建产物 .cms-build/writer-release/reader.js 在安装包中命名为 reader.min.js。更新时保留现有站主口令、栏目策略、Caddy 的 blog-public.caddy 和镜像服务 views.conf，不要重新执行旧版安装脚本。

- 在仓库根目录使用 `rtk proxy node deploy/tencent-writer/build.mjs` 构建写作入口。它复用 cms-customization/studio 的依赖和编译片段，校验共享片段一致性。更新基础编辑器时需同时重建并检查此入口。
- 仅运行 `rtk proxy python deploy/tencent-writer/test_writer.py` 即可离线测试写入参数、版本校验和分发标志。测试以模拟提交替换 GitHub 写入。
- 云端服务 blog-writer.service 绑定 127.0.0.1 的 18139 端口。后端通过服务器已有 gh 登录读取私有原稿库，提交 _posts 文件或 github-pages.json。分发变更检查分支头，开启同步时还要核对主站文章版本。
- 安装目录为 /opt/blog-writer。首次安装备份和部署脚本在 /root/blog-mirror-50247820357/writer-v1。安装输入由本目录文件及 .cms-build/writer-release 中的 editor.js、preview.js 和 owner.sha256 组成。只传输站主口令的 SHA-256 摘要，明文仅保存在本机受限文件。轮换时更新 /etc/blog-writer/owner.sha256 和部署目录里的摘要，再重启服务。
- Caddy 使用 /etc/caddy/snippets/blog-writer.caddy 和 blog-legacy.caddy。更新前检查现有路由差异，禁止用历史备份覆盖其他服务的新配置。写作入口独立于静态 release，复用当前镜像中的字体、预览纸张和第三方依赖。
