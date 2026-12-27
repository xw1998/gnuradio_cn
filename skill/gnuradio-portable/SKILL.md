---
name: gnuradio-portable
description: 操作 Windows 原生中文便携版 GNU Radio 3.10.12（解压即用的包，含 582 个块、中文 GRC、grctl CLI 与 grctl-mcp MCP 外壳）：检索/查看块、程序化新建与编辑 .grc 流图、校验、生成 Python、后台运行流图、读日志、采样 vector_sink 数据。当用户提到 GNU Radio、GRC、grctl、grctl-mcp、中文便携版、.grc 流图、信号源/加法/滤波器/FFT/向量接收器 等块、或需要用命令行/MCP 搭建、调试、运行流图时使用。
---

# GNU Radio 中文便携版（grctl / grctl-mcp）

作者：BA4VIL（业余无线电呼号）。

## 先确认入口

便携包解压后，包根 `<package_root>` 含：

- `GNU Radio 中文便携版.exe` — 便携包唯一用户入口：双击直接打开中文 GRC（Qt 版），无控制台、不依赖脚本（普通用户用这个，不需要任何命令行）
- `grctl.cmd` — CLI 入口，stdout 恒为单个 JSON 对象
- `grctl_mcp.cmd` — MCP 外壳入口（stdio JSON-RPC 2.0，固定 7 个工具）
- `grctl/` — 接入层源码
- `skill/gnuradio-portable/` — 本技能（自包含，含 `references/`）
- `docs/portable/grctl_cli_v1.md`、`grctl_mcp_v1.md` — 冻结接口文档

在 Windows 上通过 `cmd` 调用：`"<package_root>\grctl.cmd" [--state-dir DIR] <命令...>`。
路径含中文或空格时**整条路径加双引号**；不要绕过 `grctl.cmd` 直接调包内 `python.exe`（会缺环境变量）。

若当前会话已接入 `grctl-mcp` 连接器，优先用 7 个 MCP 工具（参数 schema 相同、更省转义）；没有 MCP 时用 `grctl.cmd` 子命令。两者逻辑一致。

## 标准工作流（按顺序，遇错即停）

1. **自检**：`grctl.cmd info`（或 `gr_info`）。确认 `ok:true`、`block_count:582`、`state_dir`。
2. **找块**：`grctl.cmd blocks list --search <中文或英文关键词> --limit 20`（或 `gr_blocks_search`）。
   关键词可用中文标签（如 `信号源`、`加法`、`向量接收器`、`滤波器`）或 key 片段（`blocks_add`）。
   结果给出 `key`（如 `blocks_add_xx`）；分页用 `--offset`，`--limit` 最大 200。
3. **看块 schema**：`grctl.cmd blocks show <key> --section params`（或 `gr_block_show`）。
   只认这里列出的参数 id、默认值、枚举值（枚举的 `options` 是生成代码里的表达式，如 `analog.GR_COS_WAVE`，照抄）、端口与类型。
4. **建图/改图**：从一个 `.grc` 文件出发：
   - `graph new <file> --id <标识> --title <标题>`（默认 `generate_options: no_gui`）
   - `graph add <file> --key <key> --name <块名> --param k=v ...`
   - `graph connect <file> <源块>[:端口] <目标块>[:端口]`（端口默认 `0`；消息端口用端口 id）
   - `graph set <file> <块名> --param k=v`
   - `graph rm <file> <块名>...` / `graph disconnect <file> <src> <dst>`
   - `graph info <file>` 看图摘要
5. **校验**：`graph validate <file>`，`ok:true` 才继续；`COMPILE_ERROR` 时读 `details`（GRC 原始诊断，含块名/参数名/类型不匹配）。
6. **生成**：`graph generate <file>`，成功给出生成 `.py` 路径（默认 `<state>/build/<图名>/`）。
7. **运行取样**（仅 `no_gui` 图）：
   - `run start <file> --tap <vector_sink 块名> --timeout <秒>`（无 `--timeout` 则手动停）→ 拿 `session`
   - `run wait <session> --timeout 30`（等自然结束/超时）或 `run status <session>`
   - `tap <session> --name <块名> --tail 64` → `total`、`tail` 样本、`stats`
   - `run log <session> --tail 40` → 日志尾部
   - `run stop <session>`（必要时 `--force`）收尾；`run list` 列会话
8. **收尾**：把关键 JSON 事实（图文件路径、生成 `.py`、会话、tap 统计）如实汇报；错误原样引用 `error.code/message`，不要猜。

## 硬规则（踩过就会失败）

- **`run start` 只接受 `generate_options: no_gui`**；GUI 图在桌面用包根 `GNU Radio 中文便携版.exe`（或 `tools/启动 GRC (Qt).cmd`）打开，不要试图后台跑。
- **tap 只支持 `blocks_vector_sink_x` 块名**，其它块给 `INVALID_TAP`。`tap` 前先 `run wait` 或稍等，否则可能 `NOT_FOUND`（尚无快照）。
- **端口类型必须一致**（`complex`/`float`/`int`/`short`/`byte` 不能混连，`validate` 会报 `Source IO type ... does not match sink IO type ...`）；源块与 sink 的 `type` 要对齐。
- **参数 id 用 `blocks show` 里的真实 id**：例如 `blocks_add_const_vxx` 的常量参数是 `const`（不是 `constant`），`analog_sig_source_x` 的波形是枚举 `analog.GR_COS_WAVE`；写错会 `INVALID_PARAM` 并列出可用参数。
- **未知 block key** 报 `NOT_FOUND`/`INVALID_BLOCK`，消息里带相近 key 与检索提示——按提示重新 `blocks list --search`，不要硬试。
- **长流不要用 vector_sink 一直跑**：内存随样本增长；长跑改用 `blocks_file_sink` 写文件，需要观察时先 `--timeout` 限量。
- **连接/运行前先 `graph validate`**；不要跳过校验直接 `run start`（会以 `COMPILE_ERROR` 失败）。
- **不要按进程名杀进程**；统一用 `run stop <session>`（`--force` 只结束该会话自己的进程树）。
- 每次调用只解析一个返回的 JSON；MCP 返回超长时 `saved_to` 是全文路径，`text` 内是合法截断信封。
- 所有运行态文件写在状态目录（默认 `<cwd>/.grctl/`，或 `--state-dir` / `GRCTL_STATE_DIR`）。

## 参考文件（按需读）

- `references/cli.md` — CLI 全部子命令、参数、JSON 字段速查。
- `references/mcp.md` — 7 个 MCP 工具 schema、客户端配置、裁剪与超时。
- `references/workflow.md` — 完整可复制的端到端示例（信号源→节流→加常量→向量接收器）与几个常用配方。
- `references/troubleshooting.md` — 错误码表、典型报错与处置（类型不匹配、参数名错、tap 无快照、no_gui、截断）。
