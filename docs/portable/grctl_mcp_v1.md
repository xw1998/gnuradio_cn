# grctl MCP 外壳接口设计（v1，冻结）

> 状态：**已冻结**（已实现并通过 B1–B12 验收，见 §10）。实现与验收以本文为准；改动接口需升版本并回填本文。
> 前置：`grctl_cli_v1.md`（grctl CLI 内核 v1，已验收 37/37）。本层**只做子进程转发 + 裁剪**，不写第二套业务逻辑，不引第三方 MCP SDK（纯标准库实现 stdio JSON-RPC 2.0）。
> 本文档不写机器绝对路径；包内路径一律相对 `<package_root>`（解压出来的便携包根目录，内含 `grctl.cmd`）。

## 1. 目的与非目标

让支持 MCP（Model Context Protocol）的 AI 客户端以 **固定 7 个工具** 操作便携包里的全部 GNU Radio 能力：

- 查块（检索 582 个块 / 看单个块 schema 与中文文档）
- 编辑/校验/生成 `.grc` 图（多步操作打包成一次调用）
- 后台起停流图会话、查状态与日志、读 vector_sink 快照（tap）

**非目标（v1 明确不做）**：

- 不暴露 582 个逐块工具；不提供 resources / prompts / sampling / roots 等其它 MCP 能力（`capabilities` 只声明 `tools`）；
- 不做常驻服务/网络端口/HTTP 传输（只做 stdio）；
- 不新增 grctl 之外的功能；工具参数超出 CLI 能力时直接报 `USAGE`；
- 不做并发请求处理（单线程顺序处理，见 §3.5）。

## 2. 进程与启动

- 包内新增启动器 `<package_root>\grctl_mcp.cmd`（纯 ASCII，与 `grctl.cmd` 同一套 `setenv.cmd` 环境初始化），执行 `python -m grctl.mcp_server`，把 `%*` 透传给模块。
- 源码：`<package_root>/grctl/mcp_server.py` 与启动器 `<package_root>/grctl_mcp.cmd`（随 zip 分发）；`grctl` 包本身无需新增依赖。
- **工作目录**：服务进程的 cwd 就是所有相对路径的基准，也是 grctl 会话状态目录的基准（默认 `<cwd>\.grctl`，可被环境变量 `GRCTL_STATE_DIR` 覆盖，与 CLI 规则完全一致）。`gr_info` 会回显 `cwd` 与 `state_dir`，客户端首次调用应核对。
- **环境变量（MCP 层专用，均有默认值）**：

| 变量 | 默认 | 含义 |
| --- | --- | --- |
| `GRCTL_STATE_DIR` | `<cwd>\.grctl` | 会话状态目录（同时用于 MCP 层超大响应落盘，见 §5） |
| `GRCTL_MCP_MAX_BYTES` | `49152` | 单次 `tools/call` 返回正文 UTF-8 字节上限（48 KiB；范围 1024–1048576，超界按边界钳制） |
| `GRCTL_MCP_CALL_TIMEOUT` | `120` | 单次 CLI 子进程超时秒数（`gr_run` 的 `wait` 自动放宽为 `max(该值, wait.timeout+30)`） |
| `GRCTL_MCP_CMD` | 未设置 | 设了则改经 `cmd.exe /c <该 .cmd 路径> <args...>` 转发；默认不设 |

- **stdout 只允许 JSON-RPC 消息**；日志/诊断一律走 stderr（可静默）。CLI 子进程的 stdout 被管道捕获、stderr 不转发（仅在转成 `INTERNAL`/`TIMEOUT` 时截取尾部进 `details`）。

## 3. 传输与协议

### 3.1 帧格式

- stdio：**一行一条 JSON-RPC 2.0 消息**，UTF-8，`ensure_ascii=False`，消息内不得含裸换行（由 JSON 转义保证），每条以 `\n` 结尾，立即 flush。
- 读取端按行切分；空行忽略；非法 JSON 行 → 回 `{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"Parse error"}}` 并继续服务。
- JSON 数组（JSON-RPC batch）**不支持** → 回 `-32600 Invalid Request`（id 取 `null`）。

### 3.2 方法支持

| 方法 | 类型 | 行为 |
| --- | --- | --- |
| `initialize` | request | 返回 `{protocolVersion, capabilities:{tools:{listChanged:false}}, serverInfo:{name:"grctl-mcp", version:"<grctl 版本>", title:"<包标题>", author:"BA4VIL", callsign:"BA4VIL"}, instructions:"<简短中文使用提示>"}`。`protocolVersion`：客户端给的版本在 `["2024-11-05","2025-03-26","2025-06-18"]` 中原样回显，否则回 `"2025-06-18"` |
| `notifications/initialized` | notification | 无响应（不输出任何行） |
| `ping` | request | 返回 `{}` |
| `tools/list` | request | 返回 `{tools:[...7 个按固定顺序...]}`（§4） |
| `tools/call` | request | 执行工具（§5）；缺 `params.name` 或工具名未知 → JSON-RPC `-32602`；`params.arguments` 非对象 → `-32602` |
| `notifications/cancelled` | notification | 忽略（无响应；当前不中断进行中的调用） |
| 其它任何方法 | request | JSON-RPC `-32601 Method not found`；其它 notification 一律忽略 |

- 无 `id` 字段的消息一律视为 notification，**绝不回包**。有 `id` 则原样回显（字符串或数字）。
- 所有协议层错误用 JSON-RPC error 对象：`{code, message, data?}`；工具执行结果（含参数校验失败、CLI 失败）不占用 JSON-RPC error，统一走 `tools/call` 的 result（§5）。

### 3.3 工具结果格式

`tools/call` 的 `result`：

```
{
  "content": [ {"type": "text", "text": "<单个 JSON 对象字符串>"} ],
  "isError": true | false
}
```

- `text` 恒为**恰好一个 JSON 对象**（UTF-8 紧凑序列化，`ensure_ascii=False`，无缩进）。
- 成功：`text` 是该工具的结果对象（顶层 `ok:true`），`isError:false`。
- 失败：`text` 是 `{"ok":false,"error":{"code","message","details"?}}`，`isError:true`。CLI 的失败信封**原样透传**（`code` 保持 CLI 错误码表：`USAGE / NOT_FOUND / INVALID_PARAM / INVALID_BLOCK / COMPILE_ERROR / UNSUPPORTED / RUN_FAILED / INVALID_TAP / INTERNAL`）。
- MCP 层新增的错误码（仅在 `text` 信封内出现）：

| code | 含义 |
| --- | --- |
| `USAGE` | 工具名对但参数不符合 `inputSchema`，或某 op/action 缺必填字段、带了无关字段、字段类型/取值不合法（`message` 写明哪个字段） |
| `TIMEOUT` | CLI 子进程超过调用超时被结束（`details` 含 `timeout_sec` 与 stderr 尾行） |
| `INTERNAL` | 子进程无法启动 / stdout 不是合法 JSON / MCP 层未预期异常（`details` 含 stderr 尾 ≤2 KiB） |

> 说明：`USAGE` 在 CLI 层表示"命令行用法错"（退出码 2），在 MCP 层表示"工具参数错"；两者语义一致、均为调用方输入问题，故复用同一 code。协议级错误（方法/工具名不存在、帧非法）仍用 JSON-RPC error。

### 3.4 CLI 转发细则

- 默认转发方式：`[sys.executable, "-m", "grctl", <args...>]`（`sys.executable` 就是服务自身的包内 python；`grctl_mcp.cmd` 已通过 `setenv.cmd` 把 `GRROOT/PYTHONHOME/PYTHONPATH/GR_PREFIX` 带入服务进程并被继承，省掉每次再走 `cmd.exe + setenv.cmd` 的开销）。若设置了 `GRCTL_MCP_CMD`，则改为 `[cmd.exe, "/c", <GRCTL_MCP_CMD>, <args...>]`。两者都带 `CREATE_NO_WINDOW`、`stdin=DEVNULL`、捕获 stdout/stderr，cwd 继承服务进程 cwd。
- 退出码非 0 且 stdout 可解析为 `{"ok":false,...}` → 按失败信封透传（**不是** `INTERNAL`）。
- 退出码非 0 且 stdout 不可解析 → `INTERNAL`（`details` 含退出码与 stderr 尾行，≤2 KiB）。
- 单次调用只转发**一次** CLI 进程；`gr_graph` 的多 op 是逐 op 各起一次 CLI（顺序，遇错即停）。
- CLI 子进程的 stderr 不进入结果正文；不让 CLI 的 stderr traceback 污染协议 stdout。

### 3.5 并发与生命周期

- 单线程顺序处理：读完一行、处理完、写回一行，再读下一行；不并发执行多个 `tools/call`（避免多会话/多编译争同一状态目录）。
- 服务进程常驻直到 stdin EOF；EOF 后正常退出码 0。**不**在退出时结束任何流图会话（会话由 grctl 管理、可跨 MCP 服务重连存活）。
- 服务自身不写业务状态；唯一写入是 §5 的超大响应落盘文件（`<state_dir>/mcp/` 下）。

## 4. 工具清单（固定 7 个，顺序固定）

`tools/list` 按此顺序返回；`name`、参数名、必填项、枚举值全部冻结。每个工具 `inputSchema` 均为 `{"type":"object", ...}`，未列出的顶层字段一律拒绝（相当于 `additionalProperties:false`）。

### 4.1 `gr_info`

- 作用：工具/包/环境自检（对应 `grctl info`）。
- `inputSchema`：`{"type":"object","properties":{},"additionalProperties":false}`（无参数）。
- 结果：CLI `info` 的 payload 外加 MCP 层补充：`cwd`（服务进程当前目录，绝对路径）、`state_dir`（服务解析出的状态目录，绝对路径）、`max_bytes`（生效的单次回复上限）。
- 提示：AI 首次接入先调它确认 `block_count==582`、`cwd`、`state_dir`。

### 4.2 `gr_blocks_search`

- 作用：检索块（对应 `grctl blocks list`）。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"properties":{
  "search":   {"type":"string","description":"关键词，不区分大小写，匹配块 key、中文标签、分类、中文文档"},
  "category": {"type":"string","description":"分类（匹配任一段，或完整路径 “A / B”）"},
  "flag":     {"type":"string","description":"要求块带该 flag：python / cpp / throttle 等"},
  "limit":    {"type":"integer","minimum":1,"maximum":200,"default":50},
  "offset":   {"type":"integer","minimum":0,"default":0}
}}
```

- 结果：CLI payload 原样（`{ok:true,total,count,offset,limit,blocks:[{key,label,category,flags}]}`）。
- 注意：`limit` 超过 200 在此层直接 `USAGE`（CLI 侧则是钳到 200，MCP 层不静默改值）。

### 4.3 `gr_block_show`

- 作用：看单个块 schema / 中文文档 / 断言（对应 `grctl blocks show`）。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"required":["key"],"properties":{
  "key":      {"type":"string","description":"块 key，如 blocks_add_xx"},
  "sections": {"type":"array","minItems":1,"items":{"type":"string","enum":["params","docs","asserts"]},
               "description":"可选：只返回指定节（params=参数+输入输出端口；docs=中文文档；asserts=断言）；省略=全部"}
}}
```

- 结果：CLI payload 原样（`{ok:true,block:{...}}`）；未知 key → `NOT_FOUND`。

### 4.4 `gr_graph`

- 作用：对一个 `.grc` 文件顺序执行多步图操作（对应 `grctl graph <op>`），遇错即停。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"required":["file","ops"],"properties":{
  "file": {"type":"string","description":".grc 路径（绝对路径，或相对服务进程 cwd）"},
  "ops": {"type":"array","minItems":1,"items":{"type":"object","additionalProperties":false,"required":["op"],"properties":{
    "op":         {"type":"string","enum":["new","info","add","set","rm","connect","disconnect","validate","generate"]},
    "id":         {"type":"string"},
    "title":      {"type":"string"},
    "description":{"type":"string"},
    "force":      {"type":"boolean"},
    "key":        {"type":"string"},
    "name":       {"type":"string"},
    "params":     {"type":"object","additionalProperties":{"type":["string","number","boolean"]},
                   "description":"参数键值；数字/布尔会转成 GRC 字符串（布尔→\"True\"/\"False\"）"},
    "pos":        {"oneOf":[{"type":"string"},{"type":"array","items":{"type":"number"},"minItems":2,"maxItems":2}],
                   "description":"块坐标：\"X,Y\" 或 [X,Y]"},
    "block":      {"type":"string"},
    "blocks":     {"type":"array","minItems":1,"items":{"type":"string"}},
    "src":        {"type":"string"},
    "dst":        {"type":"string"},
    "out":        {"type":"string"}
  }}}
}}
```

- 每个 op 只允许下表的字段，带无关字段 → `USAGE`（在第 i 个 op 处停，见下）：

| op | 必填 | 可选 | 转发的 CLI |
| --- | --- | --- | --- |
| `new` | （无） | `id` `title` `description` `force` | `graph new <file> [--id ID] [--title T] [--description D] [--force]` |
| `info` | （无） | （无） | `graph info <file>` |
| `add` | `key` | `name` `params` `pos` | `graph add <file> --key K [--name N] [--param k=v]... [--pos X,Y]` |
| `set` | `block` `params` | （无） | `graph set <file> <block> --param k=v ...` |
| `rm` | `blocks` | （无） | `graph rm <file> <blk>...` |
| `connect` | `src` `dst` | （无） | `graph connect <file> <src> <dst>` |
| `disconnect` | `src` `dst` | （无） | `graph disconnect <file> <src> <dst>` |
| `validate` | （无） | （无） | `graph validate <file>` |
| `generate` | （无） | `out` | `graph generate <file> [--out DIR]` |

- 执行规则：
  1. 先校验 `ops` 每一项的 op 名与字段集合/类型（任何一项不合法 → 整体 `USAGE`，**一个 op 都不执行**，避免半执行状态）；
  2. 再按顺序逐 op 起 CLI；某 op 失败（CLI 返回 `ok:false` 或非 0/不可解析）→ **立即停止**，不再执行后续 op；
  3. 结果里保留每步的 CLI payload（去掉顶层 `ok`，字段放进 `data`）。
- 成功结果：`{"ok":true,"file":"<入参 file 原样>","count":N,"results":[{"op":"new","ok":true,"data":{...}}, ...]}`。
- 失败结果：`{"ok":false,"file":"<入参 file>","failed_op":i,"error":{...失败的 CLI/MCP 信封里的 error 原样...},"results":[{"op":"<成功的>","ok":true,"data":{...}}, {"op":"<失败 op>","ok":false,"error":{...}}]}`（`failed_op` 为 0 起始下标；`results[i]` 就是失败项）。
- 说明：`new` 是对 §8 原表的**增量**（原表列了 add/set/connect/disconnect/rm/validate/generate/info，缺建新图入口），已并入 v1 冻结集；原 8 个 op 语义不变。

### 4.5 `gr_run`

- 作用：会话生命周期（对应 `grctl run ...`）。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"required":["action"],"properties":{
  "action":  {"type":"string","enum":["start","stop","status","list","wait"]},
  "file":    {"type":"string","description":"start：.grc 路径"},
  "tap":     {"oneOf":[{"type":"string"},{"type":"array","minItems":1,"items":{"type":"string"}}],
              "description":"start：要取样的 vector_sink 块名（一个或多个）"},
  "tap_tail":{"type":"integer","minimum":1,"maximum":4096,"default":64,"description":"start：tap 快照保留的尾样本数"},
  "timeout": {"type":"integer","minimum":1,"maximum":600,
              "description":"start：会话自动停止秒数（可选）；wait：等待超时秒数（默认 30）"},
  "session": {"type":"string","description":"stop/status/wait：会话 id（sYYYYMMDD-HHMMSS-xxxx）"},
  "force":   {"type":"boolean","description":"stop：强制结束（不等优雅停止）"}
}}
```

- 每个 action 允许的字段（出现无关字段 → `USAGE`）：

| action | 必填 | 可选 | 转发 |
| --- | --- | --- | --- |
| `start` | `file` | `tap` `tap_tail` `timeout` | `run start <file> [--tap T]... [--tap-tail N] [--timeout N]` |
| `stop` | `session` | `force` | `run stop <sid> [--force]` |
| `status` | `session` | （无） | `run status <sid>` |
| `list` | （无） | （无） | `run list` |
| `wait` | `session` | `timeout`（默认 30） | `run wait <sid> [--timeout N]` |

- 结果：`{"ok":true,"action":"<action>", ...CLI payload 去掉 ok 后的字段...}`；失败（含参数/CLI 报错）返回 §3.3/§6 定义的失败信封（CLI 失败为原样透传，不带 `action`）。
- `wait` 时 CLI 子进程超时自动取 `max(GRCTL_MCP_CALL_TIMEOUT, timeout+30)`。
- 注意：`tap` 只接受 `blocks_vector_sink_x` 块名；`start` 对 `generate_options` 非 `no_gui` 的图报 `UNSUPPORTED`（CLI 行为）。

### 4.6 `gr_run_log`

- 作用：读会话日志尾部（对应 `grctl run log`）。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"required":["session"],"properties":{
  "session":   {"type":"string"},
  "tail":      {"type":"integer","minimum":1,"maximum":2000,"default":40,"description":"最多返回的行数"},
  "max_bytes": {"type":"integer","minimum":100,"maximum":262144,"default":4000,"description":"返回行的 UTF-8 总字节上限"}
}}
```

- 结果：CLI payload 原样（`{ok:true,session,lines,truncated,bytes_total}`）。

### 4.7 `gr_tap`

- 作用：读会话的 vector_sink 快照（对应 `grctl tap`）。
- `inputSchema`：

```json
{"type":"object","additionalProperties":false,"required":["session"],"properties":{
  "session":{"type":"string"},
  "name":   {"type":"string","description":"tap 块名；会话只有一个 tap 时可省略"},
  "tail":   {"type":"integer","minimum":1,"maximum":4096,"description":"只取快照 tail 的最后 N 个样本"}
}}
```

- 结果：CLI payload 原样（`{ok:true,session,name,time,total,tail,stats}` 或 `{ok:true,session,taps:{...}}`）；尚未产生快照 → `NOT_FOUND`。

### 4.8 工具描述（`description`）要求

每个工具 `description` ≥1 句中文，写清“做什么 + 关键限制 + 对应 CLI 子命令”；`gr_graph`/`gr_run` 要列出可用 `op`/`action` 及“遇错即停 / 字段限制见 inputSchema”。工具内部逻辑不读 `description`，二者都改需回填本文。

## 5. 输出裁剪（单次回复 ≤ 上限）

- 上限 `cap` = `GRCTL_MCP_MAX_BYTES`（默认 49152 字节；按 UTF-8 编码长度计）。
- 对**每个** `tools/call` 的结果正文 `text` 生效（成功与失败都算）：
  - `len(text.encode("utf-8")) <= cap` → 原样返回；
  - 超过 → 先把完整 `text` 写入 `<state_dir>/mcp/out_<YYYYMMDD-HHMMSS>-<4位hex>.json`（UTF-8 无 BOM），再把返回 `text` 换成一个**恒 ≤ cap 的合法 JSON 对象**：

```json
{"ok": <底层 payload 的 ok>, "truncated": true, "bytes_total": N, "bytes_returned": M,
 "saved_to": "<落盘文件绝对路径>", "preview": "<完整 JSON 文本的前缀>"}
```

    - `preview` 是完整 JSON 文本的**纯字符串前缀**（可能断在 token 中间，不是合法 JSON）；客户端要看全文请读 `saved_to`。
    - 调 `preview` 长度使整个 `text` 的 UTF-8 字节数严格 `<= cap`（先按 `cap` 估，再二分/回退字符直到满足；`cap` 最小 1024，留足元数据空间）。
    - 落盘失败时仍返回同结构：`saved_to: null`，并把 `save_error` 写成一行原因字符串。
  - `isError` 保持底层语义（底层失败且超长 → `isError:true`）。
- **截断必须真变短**：验收要求 `bytes_returned == len(text) <= cap`，且 `bytes_returned < bytes_total`，且 `saved_to` 指向的文件内容 == 完整原始 payload 文本（可 `json.loads`）。
- 落盘文件**只增不删**（v1 不自动清理；用户可自行清理 `<state_dir>/mcp/`）。

## 6. 错误与诊断对照

| 场景 | 返回形态 | 内容 |
| --- | --- | --- |
| 参数不符合 `inputSchema`（类型/枚举/范围/必顶层额外字段/缺必填） | result `isError:true` | `{"ok":false,"error":{"code":"USAGE","message":"参数校验失败: <字段路径> <原因>"}}` |
| `gr_graph` 某 op 字段不合法 | result `isError:true` | 同上，`message` 带 `ops[i].<字段>`；**不执行任何 op** |
| `gr_graph` 某 op 的 CLI 失败 | result `isError:true` | 顶层 `failed_op` + `results`（§4.4） |
| CLI 业务失败（块不存在、校验失败、UNSUPPORTED 等） | result `isError:true` | CLI 信封原样（`code` 不变） |
| CLI 子进程超时 | result `isError:true` | `{"ok":false,"error":{"code":"TIMEOUT","message":"CLI 调用超时（N s）","details":[...stderr 尾...]}}` |
| CLI 子进程无法启动 / stdout 非 JSON | result `isError:true` | `{"ok":false,"error":{"code":"INTERNAL",...}}` |
| 未知工具名 / 缺 `params.name` | JSON-RPC error `-32602` | `Invalid params: unknown tool '<name>'` |
| 未知方法 | JSON-RPC error `-32601` | `Method not found` |
| 非法 JSON 行 | JSON-RPC error `-32700` | `Parse error`（`id:null`） |
| JSON 数组 batch | JSON-RPC error `-32600` | `Invalid Request`（`id:null`） |

**schema 校验实现范围（冻结）**：`type`（含数组形式如 `["string","number"]`）、`required`、`properties`、`additionalProperties:false`、`items`、`enum`、`minimum`、`maximum`、`minItems`、`maxItems`、`oneOf`、`default`。`default` 由代码在缺失时补（不进 `inputSchema` 的 required）。校验失败一次只报第一处，`message` 给出字面路径如 `ops[2].params`。

## 7. 验收判据（冻结，实现后逐条实测；脚本 `tests/acceptance_mcp_v1.py`）

统一通过 stdio 起服务（经 `grctl_mcp.cmd` 包装器），每条请求发一行、读一行（notification 不读），`tools/call` 的结果把 `content[0].text` 再 `json.loads`。

| # | 判据 | 通过标准 |
| --- | --- | --- |
| B1 | 握手与基础方法 | `initialize` 返回 `protocolVersion`（回显受支持版本）、`capabilities.tools.listChanged===false`、`serverInfo.name==="grctl-mcp"`、`instructions` 非空；`notifications/initialized` 无响应行；`ping` 返回 `{}` |
| B2 | 工具清单 | `tools/list` 恰好 7 个，名字与顺序为 `gr_info, gr_blocks_search, gr_block_show, gr_graph, gr_run, gr_run_log, gr_tap`；每个 `description` 非空、`inputSchema.type==="object"` |
| B3 | `gr_info` | `isError:false`；payload `ok:true`、`block_count==582`、`gr_version=="3.10.12.0"`、含 `cwd/state_dir/max_bytes`（绝对路径） |
| B4 | `gr_blocks_search` | `search:"加法", limit:5` → 命中 `blocks_add_xx` 且 `count<=5`；`limit:201` → `isError:true, code=="USAGE"` |
| B5 | `gr_block_show` | `blocks_add_xx, sections:["params"]` → 有 `parameters` 无 `documentation`；`uhd_usrp_source, sections:["docs"]` 文档含中文；`no_such_block` → `isError:true, code=="NOT_FOUND"` |
| B6 | `gr_graph` 多 op + 遇错即停 | 一次调用 `ops=[new, add×4, set, connect×2, validate, generate]` → `ok:true`、`results` 长度 10、生成 `.py` 存在且含 `class <id>(gr.top_block)`；另起一次 `ops=[new, add(nope_block_xyz), add(variable,...)]` → `ok:false`、`failed_op==1`、`results` 长度 2（`new` 已执行、坏 `add` 失败）、`error.code=="INVALID_BLOCK"`，之后 `info` 确认后续 `add(variable)` 未生效（`blocks==[]`） |
| B7 | `gr_run` + `gr_tap` | 有限流图 `start --tap snk0` → `wait` 得 `state:exited, exit_code:0`；`gr_tap` 得 `total==1000`、`stats.abs_max∈[0.9,1.1]`、`tail` 长度 ≤64；无限流图 `start` → `status` 为 `running/alive:true` → `stop` 为 `stopped` → `status` 为 `stopped/alive:false`；`list` 含两会话 |
| B8 | `gr_run_log` | `tail:5, max_bytes:200` → `lines` ≤5、UTF-8 字节 ≤210、`truncated===true` |
| B9 | 超大响应裁剪 | 以 `GRCTL_MCP_MAX_BYTES=6000` 起服务，调 `gr_blocks_search limit:200`（原始正文 >6000）→ `isError:false`；`text` 字节 ≤6000；payload `ok:true, truncated:true, bytes_returned==len(text)<=6000 < bytes_total`；`saved_to` 存在，内容 `json.loads` 成功且与 `bytes_total` 一致；`preview` 是落盘文本的前缀 |
| B10 | 参数校验与协议错误 | 未知方法 → `-32601`；未知工具 → `-32602`；`gr_graph` 多给顶层字段 / `ops[0]` 无关字段 / `limit:0` → `isError:true, code=="USAGE"`；JSON 数组 batch → `-32600`；非法 JSON 行 → `-32700`；之后 `ping` 仍正常（服务不崩） |
| B11 | stdout 纯净 | 整个会话（含上面所有请求）逐行 `json.loads` 均为单个 JSON-RPC 对象；每个 request 恰好一行响应、notification 无响应、无杂散输出 |
| B12 | CLI 错误透传 | 坏图 `validate` → `isError:true, error.code=="COMPILE_ERROR"` 且 `details` 非空；`gr_tap` 不存在会话 → `isError:true, error.code=="NOT_FOUND"`；`gr_run status` 不存在会话 → 同 `NOT_FOUND` |

## 8. 实施顺序

1. 本文档冻结（先于代码）。
2. `grctl/mcp_server.py`：参数校验器 → 工具定义与转发 → 裁剪 → JSON-RPC 循环。
3. `grctl_mcp.cmd`（包根启动器）+ `sync_grctl.py` 同步进 stage。
4. `tests/acceptance_mcp_v1.py`（B1–B12，自带 wrapper .cmd，按 mbcs+CRLF 写）。
5. 在 stage 跑通 B1–B12；重打 zip，在中文+空格新解压目录复测 MCP 验收 + CLI 验收抽检；回填文档。

## 9. 已知边界

1. 每次 `tools/call` 至少起 1 个 CLI 子进程（`gr_blocks_*`/`graph validate` 需 ~1 s 加载 GRC Platform），无长驻索引缓存；`gr_graph` 多 op 是 N 个进程。
2. 不能中断正在执行的调用（`notifications/cancelled` 仅忽略）；`run stop` 可另行调用停止流图会话。
3. 裁剪后的 `preview` 不是合法 JSON；全文在 `saved_to`。
4. MCP 层不缓存 `tools/list` 文案；改描述需重启客户端会话。
5. 依赖 stdio 行协议与客户端对 `tools` 能力的支持；HTTP/SSE 传输不在 v1。

---

## 10. 回填记录与验收结果（实现期校正，不改变接口）

### 10.1 实现期澄清

1. **`tap_tail` 仅在 `action=start` 生效**：`gr_run` 的顶层 schema 为 `tap_tail` 声明了 `default: 64`，但默认值只在 `action=="start"` 时注入；`stop/status/list/wait` 携带 `tap_tail`（包括由默认值带入而非调用方显式提供的情况）按无关字段报 `USAGE`。
2. **截断裁剪按 JSON 转义后的长度二分**：`preview` 嵌回 JSON 字符串时引号/反斜杠会转义膨胀，二分搜索以 `json.dumps(preview)` 的转义长度为准，并以 `cap` 位数的 `bytes_returned` 估算最坏开销；最终固定点迭代保证 `bytes_returned == len(text)` 且 `len(text.encode("utf-8")) <= cap`。极端情况下逐渐缩短 `preview`，最后退到 `preview:""`。
3. **`gr_info` 的 `state_dir`** 使用与 CLI 相同的解析（`GRCTL_STATE_DIR` 或 `<cwd>\.grctl`），并回显服务进程的绝对 `cwd` 与当前 `max_bytes`。
4. **验收用 wrap 脚本**：`tests/acceptance_mcp_v1.py` 通过 `cmd.exe /c <grctl_mcp.cmd>` 启动，环境变量中剔除 `PYTHONHOME`/`PYTHONPATH`；启动器为纯 ASCII + CRLF；中文/空格路径由服务 cwd 与启动器 `%~dp0` 处理。
5. **会话不随 MCP 退出**：stdin EOF 时服务直接退出 0，不结束已启动的流图会话（会话由 grctl 状态目录管理，可被新 MCP 进程 `gr_run status/stop` 接管）。
6. **AI 可用性增强（不改变工具数、schema 与错误码）**：`initialize` 的 `instructions` 改写为带顺序的典型流程（gr_info → gr_blocks_search/gr_block_show → gr_graph new/add/connect/set/validate/generate → gr_run start --tap → gr_tap/gr_run_log → gr_run stop），并提示 no_gui 限制、端口类型匹配、未知 key 相近提示与 `saved_to` 截断路径；包内新增技能文件夹 `skill/gnuradio-portable/`（SKILL.md + references）与 `docs/portable/` 接口文档，供 AI 客户端直接阅读。

### 10.2 验收结果

- 脚本：`tests/acceptance_mcp_v1.py`（开发工程内，B1–B12，54 个断言）。
- 命令（在开发工程目录，宿主 Python 3.10）：
  ```text
  env -u PYTHONHOME -u PYTHONPATH <python3.10> tests/acceptance_mcp_v1.py "<包根>\grctl_mcp.cmd" "<工作目录>"
  ```
- 实测（stage 目录）：`SUMMARY pass=54 fail=0`（2026-12-27，约 1 分钟）；最终改动 `instructions` 措辞后在 stage 复跑仍为 `pass=54 fail=0`。
- 解压复测（中文+空格新解压路径，`mcp 复测 四`）：同一脚本对解压包 `grctl_mcp.cmd` 复跑，`SUMMARY pass=54 fail=0`；同时 CLI 回归 37/37、包内 Python 探测 PROBE_OK / FLOW_OK / BLOCKS_OK（8/8）。详见 `portable_package.md` §6。
- 作者展示信息（不改变工具数、schema 与错误码）：`initialize` 的 `serverInfo` 增加 `title`/`author`/`callsign`（`BA4VIL`），`instructions` 首句注明作者；加作者信息后在 stage 复跑仍为 `SUMMARY pass=54 fail=0`。
- 修复记录（首次运行 43/54）：`gr_run` 非 `start` 动作误带 `tap_tail` 默认值导致 `USAGE`（改按动作注入）；截断结尾 `bytes_returned` 与实际正文长度差 3 字节（重写二分与固定点）；B9 断言误读截断信封的 `count` 字段（改为核对落盘 JSON 自身的 `count` 与 `blocks` 长度）。

---

## English Summary

`grctl-mcp` is a stdlib-only stdio MCP server (JSON-RPC 2.0, newline-delimited) that wraps the `grctl` CLI kernel as exactly 7 fixed tools: `gr_info`, `gr_blocks_search`, `gr_block_show`, `gr_graph` (multi-op, stop on first error), `gr_run`, `gr_run_log`, `gr_tap`. Every `tools/call` returns one JSON object as text; `isError` mirrors success/failure and CLI error codes pass through unchanged. Responses are capped at 48 KiB (env `GRCTL_MCP_MAX_BYTES`); oversized payloads are saved under `<state_dir>/mcp/` and replaced by a valid truncated JSON envelope with `saved_to` and a `preview` prefix. Protocol errors use JSON-RPC codes (-32601/-32602/-32600/-32700). Acceptance criteria B1–B12 are frozen in §7. Frozen with the base CLI spec v1 (`grctl_cli_v1.md`); no third-party MCP SDK is required.
