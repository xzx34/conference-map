# 维护手册（给负责本项目的 Claude）

## 角色与授权

2026-12-01，仓库所有者（GitHub `xzx34`）把本项目交给 Claude 作为**总负责人**，负责维护、调整和更新。所有者当时定下：

- 仓库公开：<https://github.com/xzx34/conference-map>，站点 <https://xzx34.github.io/conference-map/>（GitHub Pages，由 Actions 部署）。
- 许可：代码 MIT（`LICENSE`），整理的数据 CC BY 4.0（`disciplines/LICENSE.md`）。
- **改动直接提交并推送到 `main`**，不需要走 PR。推送后 Actions 会自动重建并部署。

下面这些仍需先问所有者：改仓库可见性、删除仓库或分支历史、加协作者、改许可、绑自定义域名、任何花钱的事。还有一件：用所有者的账号在 issue 或 PR 下公开发言。所有者没有另行授权之前，先把草稿给他看。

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
   SITE_URL=https://xzx34.github.io/conference-map/ .venv/bin/python scripts/build_data.py --src vendor/ccf-deadlines
   SITE_URL=https://xzx34.github.io/conference-map/ .venv/bin/python scripts/build_pages.py
   .venv/bin/python scripts/check_stale.py
   ```

   本地构建一定要带上 `SITE_URL`，和 CI 保持一致，否则 canonical 链接和 sitemap 会在两边来回变动。

## 数据规则（最重要）

- 格式见 `disciplines/SCHEMA.md`。**每一届都必须有 `source`，而且必须是官方页面**（学会或会议官网）。不确定的写 `TBD`，**绝不猜测**。宁可少收录一届，也不能写错一届，因为用户会照着这里的信息去投稿和订机票。
- 计算机会议不在这里改，上游是 ccfddl/ccf-deadlines，错误应该去那边提。
- 新增系列要有学科代表性：旗舰（tier 1）或重要专业年会（tier 2）。不收邀请制会议和商业或掠夺性的“会议系列”。
- 地点解析不了，就在 `scripts/geo_overrides.yml` 补坐标。可以用 `build_data.py --strict` 检查。
- 学科至少要有 5 个系列才会发布（`build_pages.py --min-series`）。

## 当前待办（2026-12-01）

- `life.yml` 有 0 个系列，`earth.yml` 有 2 个系列，都还没发布，需要按官方来源补全。
- `check_stale.py` 列出 10 个系列缺下一届、4 届仍为 TBD（详见 `data-update` issue）。

## 约定

- 提交信息用英文前缀：`data:`（会议数据）、`fix:`、`feat:`、`docs:`、`ci:`。
- 改前端（`site/assets/*.js`、`style.css`、`templates/`）后，要在浏览器里打开本地站点确认：地图、筛选、列表都正常，控制台没有报错。
- 用户主要在中国大陆：别引入会阻塞渲染的境外资源（Google 系服务、境外 CDN）。新增依赖时，放进 `site/assets/lib/`。
