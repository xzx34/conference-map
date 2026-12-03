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
- 顶栏的 Star 按钮（琥珀色实心，顶栏里唯一的实心按钮）链接到本仓库，地址写在 `templates/discipline.html` 里。Star 数由 `app.js` 在浏览器里向 GitHub API 取，不阻塞渲染：先显示上次的数字，每次打开页面、切回这个标签页时再取一次（最多一分钟一次；点过 Star 再回来时立即取，让新的 Star 马上显示）。取不到时沿用上次的数字，为 0 或从没取到过就只显示 Star。仓库改名或迁移时，模板和 `i18n.js` 里的 `REPO` 都要改。

## 每次开始维护时

1. `git pull --rebase`：Actions 每天会提交一次 `data: daily sync from ccf-deadlines`，本地 main 经常落后。
2. 看站点和 CI 是否健康：`gh run list --limit 5`，失败了就看 `gh run view <id> --log-failed`。
3. 看待办：
   - 带 `data-update` 标签的 issue（由 `scripts/check_stale.py` 自动维护）：截稿前后查延期、仍为 TBD、缺下一届、还没列截稿时间、学科太薄；
   - 别人提的 issue 和 PR：`gh issue list`、`gh pr list`。访客从网页底部“报错”提的 issue 带 `report` 标签。
4. 抽查 GPT 自动核对的提交（见下面“自动核对”）：`git log --grep "GPT checked" --since "2 weeks ago"`，挑几条改动打开 `source` 对一下。发现改错了，就改回来，并想想要不要收紧 `scripts/maintain_prompt.md` 或 `maintain.py` 的检查。
5. 本地验证：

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

## 自动核对（GPT）

2026-12-02，所有者要求人工整理的会议改由 GPT 自动核对，用所有者的 codex-lab（Codex 命令行，`CODEX_HOME=~/.codex-lab`）。做法：

- 所有者的 Mac 上有一个 LaunchAgent `io.github.xzx34.conference-map.maintain`，每周一 09:30（太平洋时间）运行 `scripts/maintain.py`；所有者 2026-12-02 定为每周一次。Mac 睡着时会在醒来后补跑，关机则跳到下周。它在单独的克隆 `~/.local/share/conference-map-maintain` 里工作，每次先重置到 origin/main，不碰任何人正在编辑的工作区。日志在 `~/Library/Logs/conference-map-maintain.log`，失败时会弹 macOS 通知。
- 每次从 `check_stale.scan()` 取最紧急的至多 24 条，每 8 条开一个 GPT 会话（`gpt-6.2-astra`，开网页搜索，只能写这个克隆，命令不能联网，所以推不了代码），每批单独提交，最后一起推送；某一批出错只撤销那一批。截稿前后的提醒覆盖前后各一周，所以每个截止时间在截止前一周和截止后一周各核对一次，能赶上大多数延期。GPT 按 `scripts/maintain_prompt.md` 去官网核对，改 `disciplines/*.yml`，每核对一条就写上 `checked` 日期。没有条目时不调用 GPT。
- `maintain.py` 只在这些条件都满足时才提交并推送：只改了清单上的那几届和系列（系列上只能写 `checked`，另外可以改 `scripts/geo_overrides.yml`），没有删除，改了内容的每一届都有 `source`，测试和 `--strict` 构建都通过。否则全部撤销并发通知。
- GPT 改了某一届的内容（不只是写 `checked`）时，再开一个没看过前面过程的 GPT（只读，`scripts/maintain_verify_prompt.md`），打开 `source` 逐项找原文。它要照抄原句，脚本再打开现在的页面逐字查找。PDF、靠脚本渲染的页面、拦截脚本访问的网站（例如 historians.org 的 Cloudflare 返回 403）查不了，就以它的判断为准，提交说明里会写明哪些页面没能查；人机验证一律不绕过。找不到的那一届会被改回原样，保留 `checked`，上方加一行注释说明原因。起因：第一次试跑时，GPT 给 AHA 2027 加了“2026-02-15 23:59 太平洋时间”的截止时间，所引的官方页面现在只写着 2028 年会的截止日期；第二个 GPT 引用的原句也只在搜索引擎的旧缓存里，现行页面上没有。
- 提交说明是两个 GPT 的报告（复核通过的附原文，没通过的附原因），标题以 “data: GPT checked” 开头。
- 访客提的 issue 不交给 GPT：那是外人写的文字，交给能推代码的自动任务不安全，由维护会话处理。
- 安装或重装：`.venv/bin/python scripts/maintain.py --install`；立即运行一次：`launchctl kickstart gui/$(id -u)/io.github.xzx34.conference-map.maintain`；停用：`--uninstall`。改了提示词或检查规则，推送到 main 后下一次运行自动生效。

## 数据规则（最重要）

- 格式见 `disciplines/SCHEMA.md`。**每一届都必须有 `source`，而且必须是官方页面**（学会或会议官网）。不确定的写 `TBD`，**绝不猜测**。宁可少收录一届，也不能写错一届，因为用户会照着这里的信息去投稿和订机票。
- 计算机会议不在这里改，上游是 ccfddl/ccf-deadlines，错误应该去那边提。
- 新增系列要有学科代表性：旗舰（tier 1）或重要专业年会（tier 2）。不收邀请制会议和商业或掠夺性的“会议系列”。
- 截止时间有歧义时（两个官方页面写的时刻不同，或者只公布了日期），列更早的那个，并在 `comment` 里写明。用户照着页面投稿，不能因为我们而迟到。
- 截止时间只给了日期、没写时区的，不收录，在 YAML 注释里记一笔；只有召集征稿提案（不是摘要或论文）的截止时间也不收录，除非提案就是投稿的主要方式（如 APA、ISA）。年会只收到两年后的那一届。
- 地点解析的原则是宁可不解析，也不标错。解析不了的地点会在构建日志和 CI 注释里列出（`--strict` 下会报错），这时在 `scripts/geo_overrides.yml` 里补坐标。改地理编码逻辑时，先在 `scripts/test_build.py` 里加用例；还要把所有历史地名（ccf-deadlines 各年的数据）在改动前后各解析一遍，逐条核对差异。
- 学科至少要有 5 个系列才会发布（`build_pages.py --min-series`）。

## 当前待办（2026-12-03）

- `data-update` issue 里还剩：SIAM OP 和 FoCM 的下一届还没公布（FoCM 还在征集 2029 年的主办方）；ICBS 2027 仍为 TBD。
- 公布了截稿日期但没写时区，所以暂未收录：ICRC 2027（2 月 8 日；Indico 预计 2026-12-15 开放，到时再看）、ISMP 2027、ASBMB 2027、IUBMB 2027、ECI 2027、Goldschmidt 2027、EMS 2027、Plant Biology 2027、Evolution 2027；经济管理的 NASM 2027、AAA 2027、SMS 2027、AMA Summer 2027、PACIS 2027、EFA 2028。官方写明时区后再加。AIB 2027 的截止时间按投稿人各自的当地时间算，网站没法表示，也没收。
- 经济管理 2026-12-03 上线，27 个系列，由 GPT 查官网、另一个 GPT 引原文复核，脚本再在现行页面上逐字查找原文。没收的：CICF（2027 年还没公布）、计量经济学会世界大会（下一届还没公布，学会网站拒绝脚本访问）。SMS 官网要先过人机验证，SMS 2027 的会期和会场只由两个 GPT 读到，没能用脚本或浏览器核对。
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
