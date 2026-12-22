# FMT Atlas · Streamlit 部署

此目录专供部署，原电脑的计划任务与云端同步相互独立。发布前请确认团队同意公开本站文献题录、机制摘要和项目归属。浏览器可以读取展示的数据，不要在网页或仓库里放内部材料。

## 方式一　Streamlit Community Cloud

1. 将此目录内的文件放在同一个 GitHub 仓库根目录，保留 .github/workflows/update.yml 所在层级。解压再上传，不能直接上传 ZIP。只有 streamlit_app.py、requirements.txt、index.html 三个文件也能运行固定快照。
2. 访问 [Community Cloud](https://share.streamlit.io/)，选择 Create app，从 GitHub 选择仓库与分支，将 Main file path 设为 streamlit_app.py。建议 Python 3.12。应用地址使用平台可用的子域名。
3. 部署后在 Share 中核对可见范围。用未登录浏览器和手机移动数据验证能否打开、查看文献、跳转试验，然后再把正式地址转成二维码。私有仓库与应用分享范围是分别控制的。
4. 在仓库 Actions 页面查找 Daily FMT metadata。启用工作流后可用 Run workflow 首次试跑。检查绿色完成标识及 index.html 数据同步日期。若没有任务，先检查 .github 隐藏目录是否上传。工作流应放在默认分支，部署分支与之相同。仓库策略须允许任务写入该分支，否则保留上次快照。
5. 定时任务配置为每天 00:30 UTC（北京时间 08:30），队列可能延迟。更新失败不会发布半成品，需关注 Actions 运行记录。首次无缓存时会从公共接口重新构建数据。仓库可能有运行额度或付费规则。需要暂停时，在 Actions 中停用该工作流即可。

## 方式二　固定快照

将 index.html 单独放到静态网站根目录，例如 GitHub Pages。图表和数据已内嵌，无须后端。这个方式适合校赛演示。单纯上传该文件不包含定时同步。重新部署时使用此目录内新版 index.html。原电脑的 FMT-Atlas-Offline.html 仍可作现场离线备份。

## 本地自测

在此目录执行 python -m streamlit run streamlit_app.py。用 requirements.txt 的 Streamlit 版本。手动执行 refresh.py 时另外安装 requests，更新脚本只替换 index.html 的题录和注册数据。云端缓存是可重建的临时文件。若要改版面和精选条目，维护 index.html 中的嵌入脚本，不要直接用原本机离线版覆盖此文件，嵌入窗口的导航逻辑不同。

## 使用边界

题录及注册研究来自美国国家医学图书馆的 PubMed、ClinicalTrials.gov。具体数据源时间戳、检索式和字段处理方式见应用的“关于平台”。上线前核对[源库使用条款](https://clinicaltrials.gov/about-site/terms-conditions)与[NCBI 政策](https://www.ncbi.nlm.nih.gov/home/about/policies/)。机制专题的人工解读不随云端数据一起改写。

[部署文档](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [分享设置](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) · [定时任务](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

