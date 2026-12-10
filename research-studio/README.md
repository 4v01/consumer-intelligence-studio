# Winnie 声量研究室
Sites 提供国内平台研究任务的配置入口、Windows 工作台和 USER.html。本机启动 Start-Windows.cmd（Python 3.10+）后，入口通过 URL fragment 将任务配置交给本机工作台；用户确认后由同源本机 API 启动采集。SQLite、平台登录态及复核数据留在本机。网页旧数据入口读取该浏览器以前的真实观测。
本机 API 绑定 127.0.0.1:8765。报告项目的 /results 响应返回 view 标识，Excel、PPT、主题分析继承项目及该视图。旧视图失效时刷新项目。数据库保留原始 hits，并在现有数据上回填平台、作品、评论及关键词命中索引。
运行 python build.py 重建下载包。运行 python test-local.py 检查导入、任务归属、多路命中、统计与导出，node test-batch.mjs 检查网页端通用查询组件。国内实时采集使用用户可见的官方网页和本机浏览器。
