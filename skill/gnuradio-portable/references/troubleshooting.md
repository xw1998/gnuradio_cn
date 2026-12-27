# 错误码与排错

## 错误码（CLI v1 冻结）

| code | 含义 | 常见处置 |
| --- | --- | --- |
| `USAGE` | 命令行参数 / MCP 参数 schema 错误（退出码 2） | 看 `message`（会指出缺的参数或多余参数）；`--help` 看用法 |
| `NOT_FOUND` | 块 key / 图文件 / 会话 / tap 名不存在，或 tap 尚无快照 | 块 key 按 `message` 里的相近 key 或 `blocks list --search` 重查；tap 等会话写出快照后重试 |
| `INVALID_PARAM` | 块未声明该参数 id | `message` 列出可用参数 id；用 `blocks show <key> --section params` 对照 |
| `INVALID_BLOCK` | 块 key 不存在或端口非法（`graph add` 未知 key 也归此类） | 用 `blocks list --search` 找 key |
| `COMPILE_ERROR` | GRC 校验/生成失败 | 读 `details`：参数表达式无法求值、端口未连接、类型不匹配等 |
| `UNSUPPORTED` | 例如对非 `no_gui` 图 `run start` | 改用 `graph new` 建 no_gui 图，或桌面打开 GRC |
| `RUN_FAILED` | 子进程启动失败或非 0 退出 | 先看 `run log <sid>` |
| `INVALID_TAP` | tap 目标块不可取样 | tap 只能指向 `blocks_vector_sink_x` 块名 |
| `INTERNAL` | 未预期异常（`details` 有 traceback 尾部） | 原样报告 |

MCP 层另有 `TIMEOUT`（工具调用超时，可设 `GRCTL_MCP_CALL_TIMEOUT`）与 `USAGE`（参数 schema 违规，结果 `isError:true`）。

## 高频坑

- **`块不存在: xxx（相近 key: ...）`**：key 写错。按提示的相近 key，或 `blocks list --search 中文标签` 重新检索。
- **`没有参数 'xxx'（可用: [...]）`**：参数 id 写错。常见：`blocks_add_const_vxx` 用 `const` 而非 `constant`；`blocks_vector_sink_x` 用 `vlen`、`type`。
- **`Value "math.cos" cannot be evaluated: name 'math' is not defined`**：枚举参数要填 `options` 中的表达式值（如 `analog.GR_COS_WAVE`），不是模块函数名。
- **`Source IO type "complex" does not match sink IO type "float"`**：连接两端数据类型不一致；用同 `type` 的节流/加法/接收器块。
- **`Port is not connected.`**：有端口悬空。`graph info` 看连接清单，补齐或 `graph rm` 去掉多余块。
- **`tap 尚无快照`**：会话刚启动还没首轮采样（runner 每 0.5 s 采样），稍等后重试；也确认 `run start` 时带了 `--tap <vector_sink 块名>`。
- **`no_gui` 限制**：`run start` 只接受 `generate_options: no_gui`（`graph new` 默认即是）。
- **`limit` 超范围**：`blocks list` limit 1..200，超过直接 `USAGE`；用 `--offset` 翻页。
- **MCP 回复被截断**：看 `saved_to` 读全文，或把 `limit`/`tail`/`max_bytes`/`sections` 调小后重查。
- **字节码首次编译**：便携包首次导入/运行略慢属正常，之后变快。
