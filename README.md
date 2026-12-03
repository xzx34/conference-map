# Conference Map

[![Sync data & deploy](https://github.com/xzx34/conference-map/actions/workflows/deploy.yml/badge.svg)](https://github.com/xzx34/conference-map/actions/workflows/deploy.yml)

<https://xzx34.github.io/conference-map/>

学术会议的举办城市、会期和投稿截止时间，标在一张世界地图上。界面有中文和英文两种。

[![Conference Map 的计算机学科页面](site/assets/og.jpg)](https://xzx34.github.io/conference-map/)

[English](#english)

## 收录范围

- 计算机：数据来自 [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)，每天同步，可按 CCF、CORE、清华 TH-CPL 分级筛选。
- 医学、生命科学、物理与天文、数学与统计、地球与环境、工程技术、经济管理、人文社科：各领域的主要学术会议，人工整理在 `disciplines/*.yml`，每一届都附官方来源。

截稿时间按浏览器所在时区显示，投稿前请以会议官网为准。

## 本地运行

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git vendor/ccf-deadlines
export SITE_URL=https://xzx34.github.io/conference-map/   # 自己部署时换成你的站点地址
.venv/bin/python scripts/test_build.py     # 构建脚本的回归测试
.venv/bin/python scripts/build_data.py     # 生成 site/data/*.json
.venv/bin/python scripts/build_pages.py    # 生成 site/<学科>/index.html
python3 -m http.server -d site 8000
```

然后打开 <http://localhost:8000>。

`SITE_URL` 用来生成 canonical 链接和 sitemap，要和线上保持一致，否则构建结果会和仓库里的不同。`build_data.py --strict`：有地点解析不出来、时区或截止时间读不懂时，报错退出。

## 目录结构

```
disciplines/<slug>.yml       各学科的会议，格式见 disciplines/SCHEMA.md
scripts/build_data.py        生成 site/data/*.json：读取 YAML 和 ccf-deadlines，离线地理编码，换算时区
scripts/build_pages.py       用模板生成各学科页面；站点根目录跳转到 /cs/
scripts/check_stale.py       找出需要更新的会议，同步到 GitHub 上的 data-update issue
scripts/test_build.py        回归测试：地点解析、时区、日期
scripts/geo_overrides.yml    地理编码解析不了的地点，在这里写坐标
templates/discipline.html    页面模板
site/                        部署的静态站点，构建结果也提交在仓库里
  assets/app.js              地图、统计和会议列表
  assets/i18n.js             界面文字（中文和英文）
  assets/lib/                MapLibre GL、topojson-client、地图字体
.github/workflows/deploy.yml 每日同步、提交数据、更新 issue、部署
```

## 自动更新

GitHub Actions 每天 02:23 UTC 运行一次，push 到 main 时也会运行。每次运行会做这些事：

1. 运行回归测试，拉取最新的 ccf-deadlines，重新生成数据和页面，有变化就提交回仓库。
2. 运行 `check_stale.py`，更新 `data-update` issue，列出需要去官网核对的会议：截止时间在前后一周内、要看有没有延期的；日期或地点仍是 TBD 的；最新一届已结束或将在 45 天内结束、还没有下一届的；一年内开幕、还没列截稿时间的。还会列出不足 5 个会议系列、暂未上线的学科。核对过的会议写上 `checked` 日期，30 天内不再列出（截稿前后的 2 天）。
3. 部署到 GitHub Pages。

另外，维护者的 Mac 上每周一 09:30（太平洋时间）运行一次 `scripts/maintain.py`：把 issue 里最紧急的至多 24 条交给 GPT（Codex 命令行），每 8 条一批，按 `scripts/maintain_prompt.md` 的规则去官网核对并修改 `disciplines/*.yml`。改动只有通过检查才会提交：只改了清单上的会议，没有删除，改过的每一届都有官方来源，测试和严格构建都通过。改了内容的每一届，还要由另一个 GPT 打开来源逐项找到原文，找不到的不采用。

想自己部署一份：fork 之后，在 Settings → Pages 里把 Source 设为 GitHub Actions，再手动运行一次“Sync data & deploy”。

## 补充或修正

- 计算机会议：请直接给 ccf-deadlines 提 PR，这里会在下一次同步后更新。
- 其他学科：修改 `disciplines/<slug>.yml`，或者[提 issue](https://github.com/xzx34/conference-map/issues/new?template=report.yml)并附上官方页面链接（网页底部的“报错”也通向这里）。每一届都要有 `source`，不确定的信息写 TBD，不要猜。
- 一个学科至少要有 5 个会议系列才会上线。

## 许可

代码采用 [MIT](LICENSE) 许可。`disciplines/` 中整理的会议数据采用 [CC BY 4.0](disciplines/LICENSE.md) 许可。

第三方来源：

- 计算机会议数据（`site/data/cs.json`）由 [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) 的数据转换而来，沿用其 MIT 许可，原文见 [`site/data/ccf-deadlines-LICENSE.txt`](site/data/ccf-deadlines-LICENSE.txt)。
- 城市坐标来自 [GeoNames](https://www.geonames.org/)（CC BY 4.0），经由 geonamescache 使用。
- 国界来自 [Natural Earth](https://www.naturalearthdata.com/)（公有领域），经由 world-atlas（ISC）使用。
- 地图渲染使用 [MapLibre GL JS](https://maplibre.org/)（BSD-3-Clause）。
- 地图字体为 Noto Sans（SIL OFL），字形文件来自 protomaps/basemaps-assets。

## English

Conference Map shows where and when academic conferences take place, with submission deadlines in your local time. The interface is available in Chinese and English.

- Computer science is synced daily from [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines) and can be filtered by the CCF, CORE and Tsinghua TH-CPL rankings.
- For medicine, the life sciences, physics and astronomy, mathematics and statistics, the earth and environmental sciences, engineering, economics and management, and the social sciences and humanities, the site lists the main meetings of each field, compiled by hand in `disciplines/*.yml`; every edition links to an official source.

The build commands are listed above under 本地运行. To report a mistake or a missing conference, open an issue or a pull request with a link to the official page (corrections to computer-science conferences go to ccfddl/ccf-deadlines). Code is MIT-licensed and the curated data is CC BY 4.0. The computer-science data keeps the MIT license of ccf-deadlines, reproduced in [`site/data/ccf-deadlines-LICENSE.txt`](site/data/ccf-deadlines-LICENSE.txt).
