# grctl-mcp 速查（v1 冻结）

纯标准库 stdio JSON-RPC 2.0 外壳，固定 7 个工具，转发到同一套 grctl 逻辑。

## 客户端配置

```json
{
  "mcpServers": {
    "gnuradio": {
      "command": "<解压后的包根>\\grctl_mcp.cmd",
      "args": [],
      "cwd": "<项目工作目录>"
    }
  }
}
```

- `cwd` 是相对路径解析与会话状态目录（默认 `<cwd>/.grctl`）的基准。
- 环境变量：`GRCTL_STATE_DIR`、`GRCTL_MCP_MAX_BYTES`（默认 49152=48 KiB，1 KiB..1 MiB）、`GRCTL_MCP_CALL_TIMEOUT`（默认 120 s）、`GRCTL_MCP_CMD`。
- 协议：一行一条 JSON-RPC 消息，UTF-8，`ensure_ascii=False`，立即 flush；stdout 只有协议消息，诊断在 stderr。
- 支持协议版本：`2024-11-05 / 2025-03-26 / 2025-06-18`。

## 7 个工具

| 工具 | 对应 CLI | 参数 | 用途 |
| --- | --- | --- | --- |
| `gr_info` | `info` | 无 | 环境自检（版本、块数、包根、状态目录、回复上限）|
| `gr_blocks_search` | `blocks list` | `search?, category?, flag?, limit(1..200, 默认50), offset?` | 检索块（key/中文标签/分类/中文文档）|
| `gr_block_show` | `blocks show` | `key`（必填）, `sections?` (`params`/`docs`/`asserts` 数组) | 块 schema、端口、文档、断言 |
| `gr_graph` | `graph <op>` | `file`（必填）, `ops`（必填，数组） | 对 `.grc` 顺序执行多步图操作，遇错即停 |
| `gr_run` | `run ...` | `action`（必填：`start/stop/status/list/wait`）；`file? tap? tap_tail? timeout? session? force?` | 后台会话控制 |
| `gr_run_log` | `run log` | `session`（必填）, `tail?(默认40, ≤2000)`, `max_bytes?(默认4000, 100..262144)` | 日志尾部 |
| `gr_tap` | `tap` | `session`（必填）, `name?`, `tail?(≤4096)` | vector_sink 快照 |

## gr_graph 的 ops

每个 op 是对象，`op` 字段取值：

- `{"op":"new","id?":"...","title?":"...","description?":"...","force?":false}`
- `{"op":"info"}`
- `{"op":"add","key":"blocks_add_xx","name?":"...","params?":{"k":"v"},"pos?":[x,y]}`
- `{"op":"set","block":"名字","params":{"k":"v"}}`
- `{"op":"rm","blocks":["名字",...]}`
- `{"op":"connect","src":"a:0","dst":"b:0"}`
- `{"op":"disconnect","src":"a:0","dst":"b:0"}`
- `{"op":"validate"}`
- `{"op":"generate","out?":"目录"}`

整个 `ops` 先做结构校验再顺序执行；某步失败立即停止，返回 `failed_op`（下标）与 `results`（已成功步骤的结果）。`params` 里的数字/布尔会转成 GRC 字符串写入。

## 返回与裁剪

- 每次 `tools/call` 的 `text` 恰好是一个 JSON 对象（紧凑、无缩进）；CLI 的 `ok/error` 信封原样透传。
- 超过 `GRCTL_MCP_MAX_BYTES` 时，全文写入状态目录，返回合法截断信封，字段 `saved_to` 给出全文路径、`preview`/截断标志说明已裁剪。读到 `saved_to` 时可改小 `limit`/`tail`/`sections` 重查，或分页取。
- MCP 层新增错误码：`USAGE`（参数/schema 违规，结果 `isError:true`）、`TIMEOUT`、`INTERNAL`。
- 首次加载 GRC 块库约 1 秒，每次工具调用会起一个 CLI 子进程。

## 典型调用序列（MCP）

1. `gr_info {}`
2. `gr_blocks_search {"search":"信号源","limit":10}`
3. `gr_block_show {"key":"analog_sig_source_x","sections":["params"]}`
4. `gr_graph {"file":"demo.grc","ops":[{"op":"new","id":"demo"},{"op":"add","key":"analog_sig_source_x","name":"src","params":{"type":"float","samp_rate":"32000","waveform":"analog.GR_COS_WAVE"}},{"op":"add","key":"blocks_throttle","name":"thr","params":{"type":"float","samples_per_second":"32000"}},{"op":"add","key":"blocks_vector_sink_x","name":"sink","params":{"type":"float","vlen":"1"}},{"op":"connect","src":"src:0","dst":"thr:0"},{"op":"connect","src":"thr:0","dst":"sink:0"},{"op":"validate"},{"op":"generate"}]}`
5. `gr_run {"action":"start","file":"demo.grc","tap":"sink","timeout":5}`
6. `gr_run {"action":"wait","session":"<sid>","timeout":15}`
7. `gr_tap {"session":"<sid>","name":"sink","tail":16}`
8. `gr_run_log {"session":"<sid>","tail":20}` / `gr_run {"action":"stop","session":"<sid>"}`
