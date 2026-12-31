# MagicPrompt Assets

[MagicPrompt Android](https://github.com/hienao/MagicPrompt) 的独立公共图库。首版含 300 个沿用原编号的模板和 6 个 EvoLink 主题练习。应用只读本仓库 main。更新图库不需重编 APK。

[版本索引](index.json) · [完整目录](catalog.json) · [缩略图](thumbs) · [预览图](previews)

| [巡护员三视图](https://evolink.ai/zh/gpt-image-2-prompts/adventure-character-design-sheet) | [数据看板](https://evolink.ai/zh/gpt-image-2-prompts/saas-dashboard-laptop-mockup) | [产品摄影构图](https://evolink.ai/zh/gpt-image-2-prompts/strawberry-soft-serve-product-photo) |
|---|---|---|
| ![巡护员](thumbs/evo-adventure-character-design-sheet.webp) | ![看板](thumbs/evo-saas-dashboard-laptop-mockup.webp) | ![冰淇淋](thumbs/evo-strawberry-soft-serve-product-photo.webp) |

## 权利边界

- MagicPrompt 自制提示词、27 张设计示意和 6 张新增示意由项目提供，标记 MagicPrompt，保留权利，未另授通用开放许可。新增 6 组仅借鉴 [EvoLink 画廊](https://evolink.ai/zh/gpt-image-2-prompts) 选题，逐条链接相应页面。所有图文独立编写和绘制。[官方仓库](https://github.com/Evolink-AI/awesome-gpt-image-2-API-Prompts) 标注 CC0，但其收录的社交平台案例存在第三方归属问题，未复制收录。
- 273 张克利夫兰艺术博物馆馆藏图来自 [Open Access](https://www.clevelandart.org/open-access)，按 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 缩放转码。每条保留作者、原作名和馆方链接。图片许可不覆盖另行编写的提示词、商标及肖像等其他权利。博物馆与来源平台未背书。
- [freestylefly](https://github.com/freestylefly/awesome-gpt-image-2) 的项目许可 MIT 不代表第三方图文获准再分发，请查看[来源声明](https://github.com/freestylefly/awesome-gpt-image-2/blob/main/docs/disclaimer.md)。采集数据始终留在运行者私有目录。缺少明确权利依据的条目禁止加入 approved.json。发现错误请提交 Issue，注明公开 ID，勿上传私人资料。

## Orca 每日一次

使用 macOS、Python 3.9+ 和 requirements.txt 指定的 Pillow。已有环境可直接在仓库根目录执行以下命令。调度由 Orca 负责。

```sh
python3 tools/build.py --daily
```

读取 GitHub main 文件树和固定提交的 data/cases.json。按 case ID 匹配 data/images/caseN，核对 Git blob 和大小，只在本机保存完整元数据和近期图片缩略图。首批最多 8 张、12 MiB，按编号降序。没有变动的图片不再下载，回填旧图可单独执行 `python3 tools/sync_cases.py --backfill`。缓存位于 `~/Library/Application Support/MagicPrompt/awesome-gpt-image-2/`，index.json 列出已匹配的图文。私有目录不得入库。失败时命令返回非零，重跑同一命令即可。

每日输出含候选数和去重计数。规范化文本、图片 Git blob 或相同非空来源链接任一重复均暂缓（同一作者主页可能涵盖不同作品，需人工复核）。脚本只构建已审核集，不会将私有候选自动晋升、提交或推送。若无授权变化，应显示 changed_files=0。发布前核对 `git status --short`，仅提交已明确批准的文件。

## 发布更新

1. 人工审核图文对应关系、版权与安全。保留稳定 ID，维护 approved.json 和 previews/<id>.webp。仅允许现有自制、馆藏 CC0 两类，新增许可类别需先扩展审核规则。图片单帧 WebP，单边 ≤ 2048、单张 ≤ 1 MiB，移除元数据。
2. 运行 `python3 tools/build.py` 再运行 `python3 tools/build.py --check`。工具验证来源、尺寸比例、完整解码和去重，生成 240 px 缩略图、相对路径和 SHA-256。目录变化才提升 index.json 的版本。重复执行必须无差异。
3. 核查 diff 和新增文件，按项目授权流程正常提交并发布到 main，匿名复验索引、目录和图片。不要更改已发布的版本号或改写历史。下架时从 approved.json 移除条目及对应两种图片并重新构建。
4. 客户端用独立 schema 1 索引，先核对目录摘要，再按需读取变动图片。索引≤16 KiB，目录≤2 MiB、≤1500 条，缩略图≤64 KiB。哈希检测损坏，不能代替仓库访问控制。
