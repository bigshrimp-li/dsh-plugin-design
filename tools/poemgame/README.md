# 画中寻诗 · poemgame

命令行生成器把古诗、画中画提示和交叉田字格打包成一个可离线游玩的 HTML 文件。玩家双击打开即可。生成器可单独使用，也可由 Agent 通过 JSON 调用。详见 [Agent 操作说明](SKILL.md)。

[无声电影版样例脚本](tests/fixtures/cinema/script.json) 包含《踏雪寻诗》的 12 题与答案。玩家点画中星光或田字格，先读「诗缘」，从作者经历、写作缘起或诗篇构思猜一句。需要时再点「第二条提示」，读「寻句」里的相邻原句，确定所求位置。

本卷 12 题围绕雪展开。7 个朱色预填字中有 5 个在交叉点，每题开局都有一个字。输入整句，点「落墨」。答对后在同一幅内画中读原诗、逐条解析与品读。交叉格自动填入，点同一处可以切换横纵。点「赏原诗」会揭晓，结算时单独列为赏读。新版完全无声。

成品无需安装 Python、服务器或 API 密钥。进度保存在当前浏览器，换设备、移动本地文件或禁用本地存储可能导致进度丢失。离线文件内有答案，适合休闲游戏。

## 第一次运行

使用 Python 3.10 以上。从仓库根目录进入 `tools/poemgame`，以下命令都在这里执行。

仅校验脚本、预览无声版交互时，使用 Python 标准库即可。先把样例复制到新目录，避免改动测试文件。预览使用占位画，完整作品的图片、生成记录和浏览器截图保留在各自的本地项目里。

```bash
cp -R tests/fixtures/cinema ./snow-demo
./poemgame validate ./snow-demo --json
./poemgame preview ./snow-demo --draft --json
```

双击 `snow-demo/dist/preview.html` 试玩。要从零生成内置绘本或运行浏览器测试，再安装 Playwright。已有 Google Chrome 时可以跳过下载 Chromium。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
./poemgame create ./trial --provider local --count 12 --json
./poemgame status ./trial --json
```

命令入口也可用 `python3 main.py`。实际作品建议放在仓库外，命令中的相对项目路径以调用时的工作目录为准。

## 两种制作方式

| 模式 | 适用场景 | 素材 | API 成本 |
| --- | --- | --- | --- |
| `local`，默认 | 测试绘本交互、田字格和打包 | 内置冬景诗库，程序绘图。使用浏览器本地中文语音，缺少语音时保留字幕 | 0 |
| `openai` | 自由主题、提示和画风 | 模型起草脚本并生成主画与内画。新版电影项目默认无声 | 由项目密钥对应的组织结算 |

两种制作模式均支持 12 至 15 句，每首只取一句。每题只有两条提示。

- `--edition cinema` 需要 `--provider openai` 创建项目。主画采用奇幻想象，内画为原创国漫三维电影镜头。新建时默认使用无声文字提示。用 `--theme-char 雪` 指定主题字，标题含「雪」时自动采用。生成器只为每题制作一幅内画，答前答后共用。素材齐全后，可以用 `build` 完全离线重建。
- `--edition classic` 是默认选项。沿用绘本布局，情境画和答后全诗配图各一张。已有的旧项目仍按原配置读取。

```bash
# 从零跑另一个无需密钥的 15 句样例
./poemgame create ./trial15 --count 15 --json
./poemgame test ./trial15 --mobile --json

# 创建新主题，以下命令会调用付费 API
./poemgame create ./jiangnan --provider openai --count 12 \
  --theme "江南烟雨" --brief "面向成年诗词爱好者，前半多选熟悉的名句，兼顾较难的写景诗" \
  --style "宋代青绿山水，江岸白墙黛瓦，远处薄雾" --json
```

CLI 从进程环境读取 `OPENAI_API_KEY`、`OPENAI_PROJECT_ID` 和可选的 `OPENAI_ORG_ID`。缺项时逐项读取用户目录下的 `~/.config/poemgame/env`，每行写成 `export 变量名=值`，文件应限本人读取。请勿把密钥写进项目、提示词、命令参数或 HTML。

自定义生成只访问 OpenAI 官方 API。使用持有赠金的项目密钥，并在[平台账单](https://platform.openai.com/settings/organization/billing)核对额度、有效期和抵扣情况。CLI 无法指定某一笔赠金，也无法阻止额度用完后按组织设置转为付费。游玩、打包、测试不扣 API 额度。

## 先审脚本，再画图

以下示例用一个新的项目目录。OpenAI 模式下，选诗、生成提示、模型盲猜复核和场景策划都会产生用量。排版、校验、草稿与打包在本地执行。

```bash
./poemgame init ./spring --provider openai --edition cinema --theme "春山行" --count 12 --json
./poemgame poems generate ./spring --json
./poemgame grid generate ./spring --seed 2 --json
./poemgame hints generate ./spring --json
./poemgame scene plan ./spring --json
./poemgame validate ./spring --json
./poemgame preview ./spring --draft --json

# 查看 script.json、校对原诗与提示，确认后再制作高成本素材
./poemgame assets generate ./spring --json
./poemgame build ./spring --json
./poemgame test ./spring --json
./poemgame test ./spring --mobile --json
./poemgame cost ./spring --total --json
```

模型先提出候选诗和答案。程序按相同汉字做横纵交叉，检查整盘连通和逐格一致。若排不满，OpenAI 模式会先在同批原诗里换句再排，不重复请求模型。仍失败时可修改 `candidates.json`，或换一个 `--seed` 重排，再生成后续阶段。重排会重建脚本，手工修改前请保留副本。

模型随后补齐画面、两条提示与场景位置。电影版在脚本中另写好两段提示解析和一段全诗品读。另一次模型调用只拿到字数、题号与提示，检查能否猜回原句。脚本校验会检查题数、原文中有无答案、提示是否泄题、邻句关系、热点间距和交叉格。模型审读无法取代版本校勘。请关注 `validate` 返回的 `warnings`，核清原文和作者，修正问题后再生成素材。

| 项目文件 | 用途 |
| --- | --- |
| `project.json`、`brief.md` | 生成配置、原始需求副本。后续读取配置以 JSON 为准 |
| `candidates.json` | 可编辑的候选诗，含完整原文和目标句 |
| `script.json` | 完整脚本。`board.rows` 是答案盘，`·` 为空白。每题有 `id`、`answer`、原诗、两条 `hints`、画面和位置 |
| `prompts/`、`assets/`、`assets.json` | 图片与朗读输入、素材、缓存和锁定状态 |
| `dist/preview.html`、`dist/主题名.html` | 用本地示意画验证交互的草稿、内嵌最终素材的成品 |
| `proof/` | 通关截图、逐题报告和所测文件的 SHA-256 |
| `usage.jsonl`、`cost.json` | 逐次用量、按阶段与题号汇总的美元估算 |
| `history/` | 本机保存的旧稿、替换素材及请求记录，不随交付包分发 |

格子坐标从左上角 `(0,0)` 开始，`H` 横向，`V` 纵向。画中 `point` 用宽、高百分比表示。第二条提示的 `quote` 必须来自目标句的上一句或下一句，并出现在提示和对应的解析里。无声版的两条提示分别标为 `context` 与 `verse`。`fixed` 只存坐标，预填字从答案盘读取，每句须恰好覆盖一格。若目标句本身不含指定主题字，相邻句必须含有该字，且 `theme_link` 须交代关联，仍需人工确认诗意。电影版每个提示有答后展示的 `explanation`，每题还有 `reflection` 品读、`alt` 画面简述和 `focus` 镜头横向焦点百分比。更改解析或品读后，可直接 `build`，不会要求重新制作图片。可用 `aliases` 列出认可的异文，落入格子的字仍取标准答案。可按题指定 `weather` 为 `snow`、`rain` 或 `clear`。

## 快速迭代

```bash
./poemgame status ./spring --json
./poemgame lock ./spring --type panorama --json
./poemgame hints regenerate ./spring --id 08 --hint 2 --instruction "说清要接上一句还是下一句" --json
./poemgame assets regenerate ./spring --type scene --id 08 --instruction "将小舟移到画面正中央" --json
./poemgame validate ./spring --json
./poemgame resume ./spring --json
./poemgame cost ./spring --by-question --json
```

- `status` 返回下一步和缺失素材。`resume` 从未完成的阶段继续。OpenAI 项目如有未完成的生成工作会产生费用。无变化时返回 `up_to_date`，不重新请求。
- `lock` 与 `unlock` 用于保留满意素材。无声电影版只生成图片。可选类型为主画 `panorama`、局部图 `scene`、全诗配图 `art`、邻句音频 `hint`、全诗音频 `voice`。主画以外均需两位数题号。电影版的 `art` 与 `scene` 指向同一幅内画。画成后只调整入口位置，可先锁主画再改 `point`。
- 电影版默认 `--voice none`，只打包图像、文字和交互。旧式有声项目可用 `--voice browser` 使用本地语音。`--voice system` 需 macOS 的 Tingting 和 ffmpeg。有声项目用 `--voice openai` 将 AI 朗读内嵌。转写与合成输入不符时会重试一次，仍不符则停止写入该段。转写一致也可能有多音字读错，建议抽听。
- `cost --last-run` 查询最近一次有请求的执行。`cost --total` 包含试错与重录，`--by-question` 中的 `shared` 是公共开销。单价在 `src/provider.py`，依据[官方价目表](https://developers.openai.com/api/docs/pricing/)。`unpriced` 是未能估价的次数，最终费用以账单为准。

## 自测

单元测试和样例校验无需 API 密钥或浏览器。

```bash
python3 -m unittest discover -s tests -v
./poemgame validate tests/fixtures/cinema --json
```

对「第一次运行」中生成的本地绘本执行桌面和移动端通关测试。

```bash
./poemgame test ./trial --json
./poemgame test ./trial --mobile --json
```

浏览器测试会在隔离的离线环境中按脚本逐题操作，不影响你自己的存档。它能验证可通关性、显示和提示展开流程，无法代替真实玩家的难度反馈。字体许可保存在 `template/OFL*.txt`，构建时一并嵌入 HTML。
