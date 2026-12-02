# 维护手册（给负责本项目的 Claude）

## 角色与授权

2026-12-01，仓库所有者（GitHub `xzx34`）把本项目交给 Claude 作为**总负责人**，负责维护、调整和更新。所有者当时定下：

- 仓库公开：<https://github.com/xzx34/conference-map>，站点 <https://xzx34.github.io/conference-map/>（GitHub Pages，由 Actions 部署）。
- 许可：代码 MIT（`LICENSE`），整理的数据 CC BY 4.0（`disciplines/LICENSE.md`）。
- **改动直接提交并推送到 `main`**，不需要走 PR。推送后 Actions 会自动重建并部署。

下面这些仍需先问所有者：改仓库可见性、删除仓库或分支历史、加协作者、改许可、绑自定义域名、任何花钱的事。还有一件：用所有者的账号在 issue 或 PR 下公开发言。所有者没有另行授权之前，先把草稿给所有者看。

## 所有者对产品的要求（2026-12-01）

- 名字只叫 **Conference Map**，不起中文名。没有首页：站点根目录直接跳到 `/cs/`。
- **文案要平实、准确，不能有“AI 味”或土味。** 不写口号式标题（例如“各学科顶会，开在世界哪里”），不用“规模最大、最具影响力”这类形容词，不加解释性的废话（例如“圆越大，会议越多”）。中文和英文都按这个标准写。
- 地图上不放图例和数据来源说明。数据来源和许可写在列表底部的一行小字里，因为 GeoNames 的 CC BY 要求署名。
- 界面必须中英双语，所有者认可现在的视觉和动画。

## 结构

- `scripts/build_data.py`：生成 `site/data/<slug>.json`。会议来自 ccf-deadlines（cs）和 `disciplines/*.yml`。地点做离线地理编码，截止时间换算成 UTC。
- ccf-deadlines 是 MIT 许可，转载要附上它的版权声明和许可原文：`build_data.py` 每次构建都把它的 LICENSE 复制到 `site/data/ccf-deadlines-LICENSE.txt`，和 `cs.json` 放在一起。上游删了许可文件或改成别的许可，构建会直接失败（网站停在上一次部署的版本）。这时先读新许可，确认还能转载，再改代码和各处许可说明。
- `scripts/build_pages.py`：用 `templates/discipline.html` 生成 `site/<slug>/index.html`，再生成跳转到 `cs/` 的 `site/index.html`。页面用中文写成，英文放在 `data-en` 里。
- `site/assets/i18n.js`：**所有界面文字都在这里**，中英各一份。语言取值顺序是 `?lang=`，然后是 localStorage，最后是浏览器语言。新增界面文字时两种语言都要写，不要在 `app.js` 或模板里硬编码文字。
- 数据里的标签（`subs`、分级名称）同样中英两份：`{zh, en}`。
- 控件的规矩：学科栏是导航，当前学科用下划线标出；单选用分段按钮（时间、分级标准），多选用带“全部”的小按钮（等级、领域），开关只用于“仍可投稿”。点地图上的城市会把列表筛到这座城市，点列表里的会议只在地图上定位，不筛列表。
- 链接预览图和 README 里的截图是同一张 `site/assets/og.jpg`，用 `scripts/screenshot.mjs` 截取（用法写在脚本开头）。界面有明显改动后重新截一张。
- 顶栏的 Star 按钮（琥珀色实心，顶栏里唯一的实心按钮）链接到本仓库，地址写在 `templates/discipline.html` 里。Star 数由 `app.js` 在浏览器里向 GitHub API 取，不阻塞渲染，缓存一小时；取不到时沿用上次的数字，为 0 或从没取到过就只显示 Star。仓库改名或迁移时，模板和 `i18n.js` 里的 `REPO` 都要改。

## 每次开始维护时

1. `git pull --rebase`：Actions 每天会提交一次 `data: daily sync from ccf-deadlines`，本地 main 经常落后。
2. 看站点和 CI 是否健康：`gh run list --limit 5`，失败了就看 `gh run view <id> --log-failed`。
3. 看待办：
   - 带 `data-update` 标签的 issue（由 `scripts/check_stale.py` 自动维护）：缺下一届、仍为 TBD、学科太薄；
   - 别人提的 issue 和 PR：`gh issue list`、`gh pr list`。
4. 本地验证：

   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git vendor/ccf-deadlines   # 已有就 git -C vendor/ccf-deadlines pull
   export SITE_URL=https://xzx34.github.io/conference-map/
   .venv/bin/python scripts/test_build.py
   .venv/bin/python scripts/build_data.py --src vendor/ccf-deadlines --strict
   .venv/bin/python scripts/build_pages.py
   .venv/bin/python scripts/check_stale.py
   python3 -m http.server -d site 8766
   ```

   本地构建一定要带上 `SITE_URL`，和 CI 保持一致，否则 canonical 链接和 sitemap 会在两边来回变动。改了前端，要在浏览器里分别用中文和英文（`?lang=en`）、桌面宽度和手机宽度看一遍，控制台不能有报错。

## 数据规则（最重要）

- 格式见 `disciplines/SCHEMA.md`。**每一届都必须有 `source`，而且必须是官方页面**（学会或会议官网）。不确定的写 `TBD`，**绝不猜测**。宁可少收录一届，也不能写错一届，因为用户会照着这里的信息去投稿和订机票。
- 计算机会议不在这里改，上游是 ccfddl/ccf-deadlines，错误应该去那边提。
- 新增系列要有学科代表性：旗舰（tier 1）或重要专业年会（tier 2）。不收邀请制会议和商业或掠夺性的“会议系列”。
- 截止时间有歧义时（两个官方页面写的时刻不同，或者只公布了日期），列更早的那个，并在 `comment` 里写明。用户照着页面投稿，不能因为我们而迟到。
- 截止时间只给了日期、没写时区的，不收录，在 YAML 注释里记一笔；只有召集征稿提案（不是摘要或论文）的截止时间也不收录，除非提案就是投稿的主要方式（如 APA、ISA）。年会只收到两年后的那一届。
- 地点解析的原则是宁可不解析，也不标错。解析不了的地点会在构建日志和 CI 注释里列出（`--strict` 下会报错），这时在 `scripts/geo_overrides.yml` 里补坐标。改地理编码逻辑时，先在 `scripts/test_build.py` 里加用例；还要把所有历史地名（ccf-deadlines 各年的数据）在改动前后各解析一遍，逐条核对差异。
- 学科至少要有 5 个系列才会发布（`build_pages.py --min-series`）。

## 当前待办（2026-12-02）

- `data-update` issue 里还剩：SIAM OP 和 FoCM 的下一届还没公布（FoCM 还在征集 2029 年的主办方）；ICBS 2027 仍为 TBD。
- 公布了截稿日期但没写时区，所以暂未收录：ICRC 2027（2 月 8 日；Indico 预计 2026-12-15 开放，到时再看）、ISMP 2027、ASBMB 2027、IUBMB 2027、ECI 2027、Goldschmidt 2027、EMS 2027、Plant Biology 2027、Evolution 2027。官方写明时区后再加。
- APS 全球物理峰会 2028：aps.org 要先过人机验证，没能核对。搜索引擎索引里写的是 2028 年 3 月 12–17 日、芝加哥。用普通浏览器在官网确认后再加。
- 需要留意的变动：
  - FENS Forum 2028 从格拉斯哥改到伦敦，2026-11-12 公布。
  - AGU 2028 的日期，两个官方页面不一致。采用 AGU28 页面上的 12 月 11–15 日。
  - ESHG 2028 的城市（赫尔辛基）只写在 2027 年会的网站上。
  - IUIS 2028 只公布了多伦多和 8 月。
  - Evolution 与 ESEB 的 2029 联合大会在比利时，城市（布鲁日还是根特）官方说法不一致，暂未收录。

## 约定

- 提交信息用英文前缀：`data:`（会议数据）、`fix:`、`feat:`、`docs:`、`ci:`。
- 用户主要在中国大陆：别引入会阻塞渲染的境外资源（Google 系服务、境外 CDN）。新增依赖时，放进 `site/assets/lib/`。
