# 腾讯云杂志版

腾讯云 /write/ 通过 proof.js 将已清洗的 Markdown 预览复制到独立的 proof.html 内页，共用线上 folio.css。首个一级标题用于试排题头。「题头」中的预览字段单独存在浏览器，不会写入正文。阅读时间为估算值。实际发布使用 CMS 字段和 Jekyll，扩展语法可能有差异。

文章页使用 press/folio.css 和 folio.js。在服务器主题的 press/serif 中保留 @fontsource-variable/noto-serif-sc 5.3.2 的 index.css、files 和 LICENSE，下载副本在 /root/blog-mirror-50247820357/folio-v2/serif.tgz。字体文件未放进项目，本地预览没有安装字体时使用系统宋体。

仅作用于腾讯云服务器。站点原稿、公开仓库和 GitHub Pages 模板保持原样。

- 服务器主题位于 /usr/local/lib/blog-mirror/issue，包含 magazine.py、press 下的插图、样式和脚本。
- blog-mirror.service 校验并筛选腾讯云构建包后，在临时目录运行 magazine.apply，再比较内容和切换版本。发布过程中不执行构建包内的代码。mirror.patch 是对 2026-12-18 服务器同步程序的差异。
- 封面选文由 FEATURES 中的文章路径末段指定，缺失时跳过。最新文章和搜索数据从筛选后的 /blog/ 静态目录生成。
- 在项目根目录运行 `rtk proxy python -X utf8 deploy/tencent-magazine/preview.py`，使用本机已验证的腾讯云 50247820357 构建包预览。附加站点根地址可检查线上版本。截图保存在 .cms-build。
- 手动刷新主题时，先确认当前版本和自动同步状态，备份主题，更新服务器主题文件，再备份并移走 /var/lib/blog-mirror/last-success，运行 blog-mirror.service。若构建包已过期，等待下一次文章发布。不要重复处理已应用主题的 HTML。
