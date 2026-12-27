# grctl CLI 速查（v1 冻结）

调用：`"<package_root>\grctl.cmd" [全局选项] <子命令...>`（在已加载包环境的 shell 中等价 `python -m grctl`）。

## 全局选项

| 选项 | 说明 |
| --- | --- |
| `--state-dir DIR` | 运行态目录（默认 `<cwd>/.grctl`，或环境变量 `GRCTL_STATE_DIR`） |
| `--compact` | JSON 单行输出（默认 2 空格缩进） |
| `--version` | 打印版本 JSON |
| `-h/--help` | 纯文本 argparse 帮助（非 JSON） |

## 输出信封

- 成功：`{"ok": true, ...payload}`，退出码 0。
- 失败：`{"ok": false, "error": {"code": "...", "message": "...", "details": [...]}}`，退出码 1；`USAGE` 退出码 2。

## 子命令

### info
`grctl info`
→ `{tool, version, title, author, callsign, gr_version, block_count(582), package_root, blocks_dir, state_dir}`（`author`/`callsign` 为 `BA4VIL`）

### blocks
- `grctl blocks list [--search 词] [--category 分类] [--flag throttle] [--limit 1..200] [--offset N]`
  → `{blocks:[{key,label,category,...}], total, limit, offset, ...}`；`--search` 同时匹配 key/中文标签/分类/中文文档；`--category` 可写任一段或完整路径 `A / B`。
- `grctl blocks show <key> [--section params|docs|asserts]`（可重复或逗号分隔）
  → `{block: {key,label,category,parameters:[{id,label,dtype,default,options,option_attributes,...}], ports(in/out), documentation, asserts}}`
  - 枚举参数的 `options` 是**生成代码表达式**，直接照抄作为 `--param` 值。
  - 端口：输入/输出各自的 id、dtype、vlen；连线用 `块名:端口id`，普通数据端口 id 即序号 `0`。

### graph（对单个 `.grc` 文件操作）
| 命令 | 说明 |
| --- | --- |
| `graph new <file> [--id ID] [--title T] [--description D] [--force]` | 新建 no_gui 图；已存在不加 `--force` 会报错 |
| `graph info <file>` | 图摘要（块、连接、options） |
| `graph add <file> --key K [--name N] [--param k=v]... [--pos X,Y]` | 加块；`--name` 缺省自动 `<key>_<n>` |
| `graph set <file> <block> --param k=v ... [k=v ...]` | 改参数（`--param` 与位置 `k=v` 均可） |
| `graph rm <file> <block>...` | 删块及其连接 |
| `graph connect <file> <src>[:port] <dst>[:port]` | 连线，重复连接 `duplicate:true` |
| `graph disconnect <file> <src> <dst>` | 断线 |
| `graph validate <file>` | GRC 编译器校验 → `{errors:[], warnings:[]}`，失败 `COMPILE_ERROR` + `details` |
| `graph generate <file> [--out DIR]` | 生成 Python → `{py, warnings}`；默认 `<state>/build/<图名>/` |

`.grc` 是 GRC 3.10 YAML（`options` / `blocks` / `connections` / `metadata`）；参数按字符串保存。图内块名唯一。

### run（后台流图会话）
| 命令 | 说明 |
| --- | --- |
| `run start <file> [--tap 块名]... [--tap-tail 1..4096] [--timeout 秒]` | 启动会话；图必须 `no_gui`；返回 `session, pid, state, session_dir, log, py, graph_id, taps, warnings` |
| `run list` | 列会话 |
| `run status <sid>` | 状态 + `log_tail` |
| `run wait <sid> [--timeout 30]` | 等结束/超时 |
| `run log <sid> [--tail 40] [--max-bytes 4000]` | 日志尾部 → `{lines, truncated, bytes_total}` |
| `run stop <sid> [--force]` | 优雅停止（写停止请求，5 s 未退或 `--force` 才结束该会话进程树） |

会话状态：`starting → running → (exited | stopped | failed)`。
会话目录：`<state_dir>/sessions/<sid>/`（`graph.grc`、生成的 `.py`、`log.txt`、`session.json`、`runner.json`、`tap_<name>.json`）。`sid` 形如 `sYYYYMMDD-HHMMSS-xxxx`。

### tap
`grctl tap <sid> [--name 块名] [--tail N]`
→ `{session, name, time, total, tail:[...], stats:{count, abs_max, abs_mean}}`
- 实数样本为 JSON 数字，复数样本为 `[实部, 虚部]`；`stats` 只基于 `tail` 计算，`total` 是累计样本数。
- 只读最新快照；会话尚未写出快照时返回 `NOT_FOUND`（消息会提示稍后重试 / 检查 `--tap`）。
