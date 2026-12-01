# 顶会地图 · Conference Map

**在线使用：<https://xzx34.github.io/conference-map/>**

[![Sync data & deploy](https://github.com/xzx34/conference-map/actions/workflows/deploy.yml/badge.svg)](https://github.com/xzx34/conference-map/actions/workflows/deploy.yml)
[![Code: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](disciplines/LICENSE.md)

在世界地图上查看各学科重要学术会议**在哪个城市举办**、**什么时候开**、**还有多久截稿**。每个学科有自己的页面，例如 `/cs/`、`/medicine/`、`/physics/`。

- **计算机**：数据每天自动同步自 [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)。默认按 CCF 分级，也可以切换成 CORE 或清华 TH-CPL。
- **其他学科**：收录各领域的旗舰年会，分为“旗舰”和“重要”两级。每一届都附有官方来源（见 `disciplines/*.yml`）。
- **地图**：可以在平面和地球两种视图之间切换。城市圆点越大，会议越多；颜色表示等级；两周内截稿的城市会有脉冲光环。
- **统计**：按大洲、按举办月份统计，点击即可筛选。
- **截稿看板**：按最近的截稿时间排序，时间已换算成浏览器的本地时间。
- **筛选**：时间窗口、仍可投稿、等级、领域、搜索。筛选偏好保存在浏览器本地。

## 目录

```
disciplines/<slug>.yml     各学科精选会议（人工整理，格式见 disciplines/SCHEMA.md）
scripts/build_data.py      生成 site/data/<slug>.json 与 manifest.json：解析 YAML、离线地理编码、时区换算
scripts/build_pages.py     从 templates/ 生成首页和各学科页面（每页有独立标题与描述，便于检索）
scripts/check_stale.py     找出需要人工更新的会议，在 GitHub 上维护一个提醒 issue
scripts/geo_overrides.yml  离线地理编码解析不了的地点，在这里手动写坐标
templates/                 页面模板
site/                      可直接部署的静态站点（构建产物也一并提交）
  assets/app.js            学科页：地图（MapLibre GL）、统计、截稿看板
  assets/hub.js            首页：城市灯光世界图与学科卡片
  assets/lib/              MapLibre GL 5.24.1、topojson-client 3.1.0、Noto Sans 字形
  assets/geo/              Natural Earth 国界（world-atlas）
.github/workflows/deploy.yml   每日同步、提交数据、更新 issue、部署 GitHub Pages
```

整个站点都是静态文件，地图库、地图字体和国界数据都放在仓库里，运行时不依赖任何第三方瓦片或 API。唯一的外部资源是 Google Fonts 上的西文字体 Hanken Grotesk，它是异步加载的；访问不到时页面照常显示，只是改用系统字体。

## 本地运行

```bash
pip install -r requirements.txt
git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git vendor/ccf-deadlines
python scripts/build_data.py     # 生成 site/data/*.json
python scripts/build_pages.py    # 生成 site/index.html 与 site/<学科>/index.html
python -m http.server -d site 8000
```

然后打开 http://localhost:8000 。

常用参数：

- `build_data.py --min-year`：只收录不早于这一年的会议，默认是今年。
- `build_data.py --strict`：有地点没解析出来时，以失败退出。
- `build_pages.py --min-series`：一个学科至少要有几个会议系列才会发布，默认 5。
- `build_pages.py --site-url`：设置后会生成 canonical 链接和 sitemap.xml。

## 部署与自动更新（GitHub Pages）

本仓库已经按下面的方式部署在 <https://xzx34.github.io/conference-map/>。想自己部署一份时：

1. Fork 本仓库，或把它推到你自己的 GitHub。
2. 在 **Settings → Pages → Build and deployment → Source** 里选择 **GitHub Actions**。只需要设置这一次。
3. 在 Actions 里手动运行一次 “Sync data & deploy”，之后它会每天 02:23 UTC（北京时间 10:23）自动运行，并在每次 push 到 `main` 时运行。

每次运行依次做这些事：

1. 拉取最新的 ccf-deadlines，重新生成数据和页面。
2. 如果数据有变化，就提交回仓库。数据没变时，构建结果和上次逐字节相同，不会产生空提交。
3. 用 `check_stale.py` 检查人工整理的会议，在仓库里维护一个带 `data-update` 标签的 issue，列出这些情况：
   - 最新一届已经结束，还没有填下一届；
   - 日期或地点仍是 TBD；
   - 学科收录的会议还太少，暂不发布。

   全部处理完后，这个 issue 会自动关闭。
4. 部署到 GitHub Pages。

公开仓库超过 60 天没有任何提交时，GitHub 会暂停定时任务。ccf-deadlines 几乎每天都有更新，数据提交本身就让仓库保持活跃。

可选：在仓库变量里设置 `SITE_URL`（例如自定义域名），用于生成 canonical 链接和 sitemap。不设置时，默认使用 `https://<用户名>.github.io/<仓库名>/`。

## 补充或修正会议

欢迎任何人参与。发现会议信息有误、缺了重要会议，或者想新增一个学科，都可以[提 issue](https://github.com/xzx34/conference-map/issues/new)（附上官方页面链接即可），也可以直接提 PR。

- **计算机**：直接给 [ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) 提 PR，修改会在下一次每日同步后出现在这里。
- **其他学科**：修改 `disciplines/<slug>.yml`，格式见 `disciplines/SCHEMA.md`。规则如下：
  - 每一届都要写 `source`（官方页面），不确定的信息写 `TBD`，不要猜。
  - 新增学科时，新建一个 YAML 文件即可。学科至少要有 5 个会议系列才会出现在网站上。
- **地点没标到地图上**：构建日志里会列出未解析的地点，把它们加进 `scripts/geo_overrides.yml`。

## 致谢与许可

本项目的代码按 [MIT](LICENSE) 许可发布；人工整理的会议数据（`disciplines/*.yml` 及由它生成的数据文件）按 [CC BY 4.0](disciplines/LICENSE.md) 发布，转载请注明出处。

- 计算机会议数据：[ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)，MIT
- 城市坐标：[GeoNames](https://www.geonames.org/)，CC BY 4.0，经由 [geonamescache](https://github.com/yaph/geonamescache) 使用
- 国界：[Natural Earth](https://www.naturalearthdata.com/)，公有领域，经由 [world-atlas](https://github.com/topojson/world-atlas)（ISC）使用
- 地图渲染：[MapLibre GL JS](https://maplibre.org/)，BSD-3-Clause
- 地图字体：Noto Sans，SIL Open Font License，字形文件来自 [protomaps/basemaps-assets](https://github.com/protomaps/basemaps-assets)
