---
name: poemgame
description: 用 poemgame CLI 制作或迭代 12 至 15 句的画中画古诗交叉田字格，输出离线单文件 HTML、用量估算和浏览器通关证据。
---

# 画中寻诗生成器

使用已安装的 `poemgame`，或从生成器根目录调用 `./poemgame`。始终传项目路径和 `--json`。命令在标准输出返回一个 JSON 对象，含 `schema_version`、`command`、`ok`。成功读 `data`，失败读 `error.code` 与 `error.message`。退出码 0 为成功，1 为执行失败，2 为参数错误。

1. 新项目用 `poemgame init DIR --provider openai --edition cinema --count 12 --theme "主题" --brief "需求" --json`。本地免费样例用 `poemgame create DIR --provider local --count 12 --json`，不传自定义主题。电影版默认全程无声，答前答后共用同一幅内画。用 `--theme-char 雪` 要求每首都以雪扣题，校验含义时兼顾比喻和背景。需要两幅独立配图时指定 `--edition classic`。已有项目先执行 `poemgame status DIR --json`，避免覆盖原稿。
2. 依次调用 `poems generate`、`grid generate`、`hints generate`、`scene plan`，每条命令后加 `DIR --json`。先看 `script.json` 与 `validate DIR --json`。核对原文、答案、两种提示、邻句的方向、交叉格及提示盲猜结果。无声电影版先从作者生平与篇章缘起写「诗缘」，再用相邻原句和准确位置写「寻句」。核对 `fixed` 的交叉覆盖，确保每句恰好有一个预填字。逐条检查 `hints[].explanation` 和 `reflection`，校对时把配图联想与诗中实景分清。盲猜只发送提示，不发送解析。若有错误，修订对应内容或运行 `hints regenerate DIR --id 08 --hint 2 --instruction "修改要求" --json`。不要直接删掉校验警告。
3. `preview DIR --draft --json` 可先看界面。执行 `assets generate DIR --json` 后对照主画检查落点。若只改位置，先 `lock DIR --type panorama --json` 再编辑 `point`。改解析、品读或镜头焦点后可直接运行 `build`。局部重绘用 `assets regenerate DIR --type scene --id 08 --instruction "修改要求" --json`。
4. `build DIR --json` 只打包。`resume DIR --json` 会补齐缺失阶段，OpenAI 项目可能产生 API 费用。中断后先查 `status` 和 `cost`，避免整卷重做。充分授权的一次性制作也可以直接 `create DIR --provider openai --edition cinema --theme "主题" --count 12 --json`。
5. 执行 `test DIR --json` 和 `test DIR --mobile --json`。要求两份报告与交付文件的哈希一致，完成全部题目、零揭晓、无错误和外部请求。检查主画、提示、诗画卡及通关截图，说明测试是按已知答案自动输入。
6. 用 `cost DIR --total --json` 和 `cost DIR --last-run --json` 区分累计与最近一次调用。每次交付说明估算金额、未返回用量的次数、游戏路径和测试证据。保留密钥在环境变量中，禁止写入提示、HTML 或交付包。

详见同目录 README.md。可将 tests/fixtures/cinema 复制到新目录做离线校验与草稿预览。样例不含图片，请保留原有作品的素材和锁定状态。
