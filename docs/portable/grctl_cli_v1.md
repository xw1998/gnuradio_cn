# grctl 接口设计（v1，冻结）

> 状态：**已冻结**，实现与验收以本文为准；改动接口需升版本并回填本文。
> 项目：Windows 原生中文便携版 GNU Radio 3.10.12 的 AI 接入层（独立项目，不推送 gitee，不改上游仓库）。
> 本文档不写机器绝对路径；包内路径一律相对 `<package_root>`（即解压出来的 `GNU Radio 3.10.12 中文便携版/`）。

## 1. 目的与范围

让 AI（以及脚本、人）能够**只靠命令行 JSON**操作便携包里的 GNU Radio 全部模块能力：

- 发现/检索 582 个块及其参数 schema（中文标签、选项、端口、断言）；
- 以 `.grc` 为唯一图格式，程序化建图、改参数、连线、校验、生成 Python；
- 后台运行生成的流图，查询状态与日志，停止会话；
- 从运行中的流图取样 `vector_sink` 数据（tap）。

**非目标（v1 明确不做）**：
- 不提供 GUI 交互（`generate_options` 必须是 `no_gui` 才能 `run start`）；
- 不占用网络端口，不做远程服务（MCP 外壳为独立第二阶段，见 §8）；
- 不做硬件控制协议（UHD/Soapy 等硬件块可建图/校验/运行，但无硬件时无数据）；
- 不为 582 个块逐个生成工具；一个块的全部操作面 = 块 schema + 通用建图/运行命令。

## 2. 设计原则

1. **`.grc` 是唯一真源**：grctl 不发明第二套图格式；生成的文件 GRC 自带 `grcc.py` 与 GRC GUI 都能直接打开。
2. **CLI 是内核**：所有能力先做成 CLI 子命令；第二阶段 MCP 外壳只做子进程转发（§8），不再写第二套逻辑。
3. **stdout 只输出一个 JSON 对象**：UTF-8、`ensure_ascii=False`；诊断走 stderr 或 JSON 内字段；便于机器解析。
4. **大输出必须可裁剪**：列表有 `--limit`，日志有 `--tail/--max-bytes`，tap 只回尾样本 + 统计量。
5. **只动自己的进程**：`run stop` 只结束 grctl 自己 `Popen` 出来的会话进程（精确 PID），不按进程名杀。
6. **不写包外系统目录**：所有运行态文件在 `--state-dir`（默认当前目录下 `.grctl/`）。

## 3. 目录布局

包内目录布局（源码随 zip 分发；开发源使用相同目录结构）：

```
<package_root>/
  grctl/                  # Python 包源码
    __init__.py
    cli.py                # 参数解析与命令分发
    gblocks.py            # 块 schema 索引（GRC Platform）
    ggraph.py             # .grc 读写与图操作
    gcompiler.py          # 校验/生成（GRC 编译器，进程内）
    grunner.py            # 会话管理、进程控制、日志、tap 读取
    runner_entry.py       # 会话子进程入口（python -m grctl.runner_entry <session_dir>）
    util.py
  grctl.cmd               # 包根启动器
```

包内（解压后）：

```
GNU Radio 3.10.12 中文便携版/
  grctl.cmd               # 入口：调用 setenv.cmd 后以包内 python -m grctl 执行
  grctl/                  # 源码副本
  setenv.cmd / bin/python.exe / lib/... / share/...   # 既有便携包
```

- 启动器必须走 `setenv.cmd`（`GRROOT` 等环境变量以 UTF-8 原生传递，中文/空格路径直接可用，不再使用 ASCII 联接别名），保证 grctl 与流图看到同一套 `GRROOT/PYTHONHOME/PYTHONPATH/GR_PREFIX`。
- 运行态目录：`<cwd>/.grctl/`（可被 `--state-dir` 或环境变量 `GRCTL_STATE_DIR` 覆盖）。

## 4. 数据模型

### 4.1 图（`.grc`，YAML）

与 GRC 3.10 相同的顶层结构：`options` / `blocks` / `connections` / `metadata`（`file_format: 1`）。
`graph new` 默认写入：
- `options.parameters`: `id`（图 id，默认取文件名主干，必须合法标识符）、`title`、`description`、`generate_options: no_gui`、`run_options: run`、`output_language: python`，其余字段取 GRC 默认（与 GRC 自身写出的一致，保证 GUI 能打开）。
- `options.states` 与每个块的 `states` 固定带 `bus_sink/bus_source/bus_structure: null/false`、`coordinate`、`rotation: 0`、`state: enabled`。

### 4.2 块

- `key` = `.block.yml` 的 `id`（如 `blocks_add_xx`）。
- 图内块名 `name` 在单图内唯一；`graph add` 未给 `--name` 时自动生成 `<key>_<n>`（最小未用 n）。
- 参数以字符串键值保存（GRC 习惯）；`graph set/add --param k=v` 的值原样作为字符串写入（含 `=` 的值取第一个 `=` 切分）。
- 块的参数集合以 GRC Platform 载入后的 `parameters_data` 为准（含 GRC 自动注入的 `id/alias/affinity/minoutbuf/maxoutbuf/comment`）；`graph add/set` 写入未声明的参数 id 直接报错 `INVALID_PARAM`。
- 端口寻址：`<name>:<port_id>`，`port_id` 缺省为 `0`；消息端口用块 schema 中的端口 `id`（如 `print`、`pdus`）。
- `graph add/set` 不强制填全部参数：缺省参数由 GRC 生成器按块默认值处理（已实测）。

### 4.3 会话（session）

`run start` 在图之外创建一个会话目录：

```
<state_dir>/sessions/<sid>/
  graph.grc        # 启动时图文件的副本（之后外部改图不影响本会话）
  <graph_id>.py    # GRC 生成的 Python
  log.txt          # 子进程 stdout+stderr
  session.json     # 会话元数据（CLI 写）
  runner.json      # 子进程写的状态：{pid,state,started,exited,exit_code}
  tap_<name>.json  # --tap 指定的 vector_sink 快照
  stop_request.json # run stop 写入的停止请求（runner 轮询该文件，不依赖控制台信号）
```

- `sid` 格式：`s<YYYYMMDD>-<HHMMSS>-<4位十六进制随机>`。
- 状态机：`starting → running → (exited | stopped | failed)`；`exited` 表示流图自然结束（退出码 0），`stopped` 表示被 `run stop` 停止，`failed` 表示子进程非 0 退出或启动阶段失败。
- 子进程 = 包内 python 运行 `python -m grctl.runner_entry <session_dir>`；runner 载入生成模块、实例化 `top_block` 子类、`start()` 后每 0.5 s 循环采样 tap 并检查会话目录内是否出现 `stop_request.json`；出现该文件、收到 SIGTERM/SIGINT 或超过 `--timeout` 时 `stop()/wait()` 并以 0 退出。
- `run start` 的 `--timeout N`（秒）：可选，超时后 runner 自行停止并记为 `stopped`（`exit_code 0`，`timeout: true`）。

### 4.4 tap

- `--tap` 只接受该图中有 `.data()` 方法的块（当前即 `blocks_vector_sink_x`；其它块 `run start --tap` 报错 `INVALID_TAP`）。
- runner 每 0.5 s 读一次 `getattr(tb, name).data()`，只保留最后 `--tap-tail`（默认 64，最大 4096）个样本；写入 `tap_<name>.json`：
  `{name, time, total, tail:[...], stats:{count, abs_max, abs_mean}}`
  - `stats` 由 `tail` 这段样本计算（不是整表；整表只回 `total`）；复数取模后统计。
  - 实数样本：JSON 数字；复数样本：`[实部, 虚部]`。
- `grctl tap` 只读最新快照，不触碰运行进程。

## 5. CLI 约定

调用方式（包根）：`grctl.cmd [全局选项] <命令...>`；在包环境内等价于 `python -m grctl ...`。

全局选项：
- `--state-dir DIR`：状态目录（默认 `./.grctl`，或 `GRCTL_STATE_DIR`）。
- `--compact`：JSON 单行输出（默认 2 空格缩进）。
- `--version`：打印版本 JSON（含 `title`、`author`、`callsign`，均为 `BA4VIL` 展示信息）。

输出约定：
- 成功：`{"ok": true, ...payload}`，退出码 `0`。
- 失败：`{"ok": false, "error": {"code": "<CODE>", "message": "...", "details": [...] (可选)}}`，退出码 `1`。
- 用法错误（缺参数/未知子命令）：同样输出失败 envelope，`code: "USAGE"`，退出码 `2`。

错误码表（冻结）：

| code | 含义 |
| --- | --- |
| `USAGE` | 命令行参数错误 |
| `NOT_FOUND` | 块 key / 图文件 / 会话 / tap 名不存在 |
| `INVALID_PARAM` | 块未声明该参数 id |
| `INVALID_BLOCK` | 块 key 不存在或端口非法 |
| `COMPILE_ERROR` | GRC 校验/生成失败（`details` 为 GRC 原始诊断行） |
| `UNSUPPORTED` | 图不是 `no_gui` 却要求 `run start` 等 |
| `RUN_FAILED` | 子进程启动失败或非 0 退出 |
| `INVALID_TAP` | tap 目标块不可取样 |
| `INTERNAL` | 未预期异常 |

## 6. 命令规范（v1 冻结）

### 6.1 `grctl info`

输出：`{"ok":true,"tool":"grctl","version":"1.0.0","title":"GNU Radio 3.10.12 Windows 中文便携版（BA4VIL）","author":"BA4VIL","callsign":"BA4VIL","gr_version":"3.10.12.0","block_count":582,"package_root":"...","blocks_dir":"...","state_dir":"..."}`

### 6.2 `grctl blocks list [选项]`

选项：`--category C`（匹配分类路径中的任一段，或整段拼接 `核心 / 数学运算`）、`--search Q`（不区分大小写，匹配 key/label/分类/文档正文）、`--flag F`（要求含该 flag：`python`/`cpp`/`throttle`）、`--limit N`（默认 50，最大 200）、`--offset N`（默认 0）。

输出：`{"ok":true,"total":<过滤后总数>,"count":<返回条数>,"offset":0,"limit":50,"blocks":[{"key","label","category":"核心 / 数学运算","flags":["python","cpp"]}]}`

### 6.3 `grctl blocks show <key> [--section ...]`

`--section` 可重复（或逗号分隔）：`params`（parameters+inputs+outputs）、`docs`、`asserts`；不传=全部。
输出：`{"ok":true,"block":{"key","label","category","flags","doc_url","documentation","parameters":[...],"inputs":[...],"outputs":[...],"asserts":[...]}}`
- `parameters[i]`: `{id,label,dtype,default,options(或null),option_attributes(或null),hide,category(可选)}`
- `inputs/outputs[i]`: `{id,domain,dtype,vlen,multiplicity,optional}`（缺失字段不出现）
- `documentation`：中文文档正文（来自块定义，无则 `""`）。
- 不存在的 key → `NOT_FOUND`。
- 若图内已见 GRC 自动注入参数（id/alias/affinity/minoutbuf/maxoutbuf/comment）也一并返回，`graph add/set` 允许使用它们。

### 6.4 `grctl graph new <file> [--id ID] [--title T] [--description D]`

- 文件已存在且未给 `--force` → 失败 `USAGE`（不覆盖）。`--force` 才覆盖。
- 自动创建父目录；只写 `.grc` 模板（`generate_options: no_gui`、`run_options: run`），不调用 GRC 校验——需要校验请接着跑 `graph validate`。
输出：`{"ok":true,"file":"<abs>","id":"...","title":"..."}`

### 6.5 `grctl graph info <file>`

输出：`{"ok":true,"file":..., "options":{"id","title","description","generate_options"},"blocks":[{"name","key","label","params":{...}}],"connections":[{"src","src_port","dst","dst_port"}]}`

### 6.6 `grctl graph add <file> --key KEY [--name NAME] [--param k=v]... [--pos X,Y]`

输出：`{"ok":true,"name":"...","key":"..."}`
- `--key` 不存在 → `INVALID_BLOCK`；参数 id 未声明 → `INVALID_PARAM`；`--name` 重复 → `USAGE`。

### 6.7 `grctl graph set <file> <block> --param k=v [--param ...]`（也接受位置参数 `k=v`）

输出：`{"ok":true,"name":"...","params":{...该块当前全部参数...}}`；块不存在 → `NOT_FOUND`。

### 6.8 `grctl graph rm <file> <block> [<block>...]`

删除块及所有挂在其上的连接。输出：`{"ok":true,"removed":[...],"removed_connections":N,"count":N}`

### 6.9 `grctl graph connect <file> <src>[:port] <dst>[:port]`

- 端口均须存在于对应块 schema（数字端口：块有任一端口的 multiplicity 为表达式时允许任意数字；否则须在已声明端口 id 内）→ 否则 `INVALID_BLOCK`。
- 完全相同的连接已存在 → 幂等返回（`"duplicate":true`），不重复写。
输出：`{"ok":true,"connection":{"src","src_port","dst","dst_port"},"count":<图的连接总数>}`

### 6.10 `grctl graph disconnect <file> <src>[:port] <dst>[:port]`

输出：`{"ok":true,"removed":true/false,"count":N}`（不存在则 `removed:false`）。

### 6.11 `grctl graph validate <file>`

进程内调用 GRC 编译器（`Platform.load_and_generate_flow_graph` 到临时目录，不留下产物），捕获 GRC 诊断。
输出：`{"ok":true,"errors":[],"warnings":[...]}`；校验失败：`ok:false, error:{code:"COMPILE_ERROR",message,details:[诊断行]}`（退出码 1）。

调用 GRC 之前先做**结构预检**（实测 GRC 3.10.12 会把未知 id 的块当占位块静默丢掉，且对悬空连接只打 Python traceback 仍生成 `.py`）：块的 `id` 不在 GRC Platform、连接端点块名不在图中、或连接不是 4 元组，任一成立即直接 `COMPILE_ERROR`（`details` 为中文诊断），不再调用 GRC。

### 6.12 `grctl graph generate <file> [--out DIR]`

默认输出目录 `<state_dir>/build/<graph_id>/`。
输出：`{"ok":true,"py":"<abs>","warnings":[...]}`；失败同 6.11 的 `COMPILE_ERROR`。

### 6.13 `grctl run start <file> [--tap NAME]... [--tap-tail N=64] [--timeout N]`

1. 读图，要求 `options.generate_options == "no_gui"`，否则 `UNSUPPORTED`；
2. 建会话目录、复制 `graph.grc`、生成 `<graph_id>.py`（失败 → `COMPILE_ERROR`，不建会话）；
3. 校验 `--tap` 目标块存在且有 `.data`（vector_sink），否则 `INVALID_TAP`；
4. 用包内 python 起子进程（`CREATE_NEW_PROCESS_GROUP`，无控制台窗口），stdout/stderr 重定向到 `log.txt`；
5. 轮询 `runner.json` 直到子进程报告 `running` 或已退出（上限 15 s）；进程提前死 → `RUN_FAILED`（details 带日志尾部）。

输出：`{"ok":true,"session":"sid","pid":1234,"state":"running|exited|stopped|failed","session_dir":"...","log":"...","py":"...","graph_id":"...","taps":[...]}`

### 6.14 `grctl run list`

输出：`{"ok":true,"sessions":[{"session","graph_id","state","alive":bool,"pid","created","started","exited","exit_code"}]}`（按创建时间倒序）。

### 6.15 `grctl run status <sid>`

输出：`{"ok":true,"session","state","alive":bool,"pid","elapsed_sec","exit_code":null|int,"timeout":bool,"taps":[...],"log_tail":[...最后 20 行...],"session_dir"}`

### 6.16 `grctl run log <sid> [--tail N=40] [--max-bytes B=4000]`

从日志尾部取：先按行取最后 N 行，再截断到 B 字节（丢弃更早的行，`truncated:true`）。
输出：`{"ok":true,"session","lines":[...],"truncated":bool,"bytes_total":N}`

### 6.17 `grctl run wait <sid> [--timeout N=30]`

轮询到终态或超时。输出：`{"ok":true,"session","state","exit_code","waited_sec","timed_out":bool}`

### 6.18 `grctl run stop <sid> [--force]`

在会话目录写入 `stop_request.json`；runner 每 0.5 s 轮询到该文件后 `tb.stop(); tb.wait()` 优雅退出。CLI 等 ≤5 s，仍存活或 `--force` 时 `taskkill /PID <pid> /T /F`（仅该 PID 进程树）。更新会话状态为 `stopped`。
（不用 CTRL_BREAK：`CREATE_NO_WINDOW` 旗标下的子进程收不到控制台信号，实测不可靠。）
输出：`{"ok":true,"session","state":"stopped","alive":false}`
- 会话已是终态 → `ok:true` 且 `"already":true`。

### 6.19 `grctl tap <sid> [--name NAME] [--tail N]`

- `--name` 指定：返回单个快照（`--tail N` 覆盖快照里的默认尾长，从 `tail` 取最后 N 个，N 不得超过快照所含）。
  `{"ok":true,"session","name","time","total","tail":[...],"stats":{...}}`
- 未指定且会话有多个 tap：`{"ok":true,"session","taps":{name:{...}}}`；单 tap 时同指定行为。
- 尚未产生快照 → `NOT_FOUND`（message 提示等 0.5 s 后再取）。

## 7. 会话与进程管理细则

- grctl 顶层进程只负责“写会话文件 + 起子进程 + 读会话文件”；`run status/list/wait/tap` 在 grctl 重启后仍可用（状态从 `session.json`/`runner.json`/log 还原）。
- `alive` 判定：Windows 下用 `OpenProcess(SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION)` + `GetExitCodeProcess == STILL_ACTIVE`；拿到退出码后回填 `runner.json` 的终态（若 runner 来不及写，CLI 兜底写 `failed`/`exited`）。
- 日志只追加写入；`run log` 只读文件尾部（最多读最后 256 KiB）。
- runner 内对 tap 的 `.data()` 调用加 try/except；单次失败不影响流图。

## 8. MCP 外壳映射（第二阶段，接口已按此冻结）

只做子进程转发 + 裁剪（不引第三方 MCP SDK 也可实现 stdio JSON-RPC；工具数固定 7 个）。**详细 schema、环境变量、裁剪与 B1–B12 验收判据已单独冻结在 `grctl_mcp_v1.md`**；本表只是映射摘要：

| MCP 工具 | 映射 |
| --- | --- |
| `gr_info` | `grctl info` |
| `gr_blocks_search` | `grctl blocks list --search/--category/--limit/--offset` |
| `gr_block_show` | `grctl blocks show <key> --section ...` |
| `gr_graph` | `{file, ops:[{op:"new"|"add"|"set"|"connect"|"disconnect"|"rm"|"validate"|"generate"|"info", ...}]}` 先整体校验、再顺序执行对应 CLI，遇错即停（`new` 为第二阶段增量，用于新建 `.grc`） |
| `gr_run` | `{action:"start"|"stop"|"status"|"list"|"wait", ...}` → `grctl run ...` |
| `gr_run_log` | `grctl run log` |
| `gr_tap` | `grctl tap` |

约束：单次回复 < 48 KiB、超限截断并附路径；所有结果为 JSON；不额外暴露 582 个逐块工具。

## 9. 已知边界与限制（写明前提与失效条件）

1. **硬件块**：可建图/校验/实例化代码；无硬件或驱动不匹配时运行期失败由日志给出。实测数据依赖真实设备。
2. **tap 只覆盖 vector_sink**：连续长流用 `vector_sink` 会累积内存，每次 `.data()` 是整表拷贝；长跑建议用 `blocks_file_sink` 写文件 + 自行读取（或改用其它 sink 后从 `log.txt` 取信息）。此限制在 v1 不改。
3. **生成选项为 qt_gui 的既有示例 `.grc`**：`validate`/`generate` 可用，`run start` 报 `UNSUPPORTED`（可 `graph new` 重建，或手工改 `generate_options: no_gui`）。
4. **不做窗口/实时参数调整**：运行中改参数（`tb.set_xxx`）不在 v1 范围。
5. **Windows 路径**：含中文/空格的路径由便携包运行时原生 UTF-8 处理（GNU Radio 运行库已改为按 UTF-8 读写环境变量与文件路径，中文路径的 `blocks_dir` 直接返回原生路径，不再建 ASCII 联接）；grctl 仍须经 `grctl.cmd` 启动以继承 `setenv.cmd` 设定的环境。
6. **GRC 校验诊断**：`errors/warnings` 为 GRC 原始文本（可能是英文），不保证中文；GRC 处理非法端口等情形时可能在 stderr 打 Python traceback，stdout 仍是单 JSON。
7. **GRC 3.10 的宽松处**：未知块 id 被静默丢弃（不报错）、悬空连接只打 traceback 仍产出 `.py`、缺失参数按块默认值补齐。grctl 对前两者在 `validate/generate` 前预检并报 `COMPILE_ERROR`（§6.11）；缺参数仍按 GRC 行为通过（与 GRC GUI 一致）。

## 10. 验收判据（冻结，实现后逐条实测）

| # | 判据 | 通过标准 |
| --- | --- | --- |
| A1 | `info` + `blocks list` | `block_count==582`；`--search 加法` 命中 `blocks_add_xx`；`--limit 5` 返回 5 条且 `total>=582`（无过滤） |
| A2 | `blocks show` | `blocks_add_xx` 的 parameters 含 `type/num_inputs/vlen`，`type.options` 为四类型；`uhd_usrp_source` 的 documentation 非空且含中文；不存在 key → `NOT_FOUND` 退出码 1 |
| A3 | 建图闭环 | `graph new` → `add sig`(`analog_sig_source_x`) → `add head`(`blocks_head`) → `add snk`(`blocks_vector_sink_x`) → `set` → `connect ×2` → `validate` 返回 `ok:true, errors:[]` |
| A4 | 生成 + 兼容 | `graph generate` 产出 `.py` 存在且含 `class <id>(gr.top_block)`；同一 `.grc` 用包内 `bin/grcc.py` 也能生成成功（.grc 与 GRC 二进制兼容） |
| A5 | 有限流图运行 + tap | `run start --tap snk` → `run wait --timeout 60` 得 `state:exited, exit_code:0`；`tap --name snk` 得 `total==1000`，`stats.abs_max` ∈ [0.9, 1.1]，`tail` 长度 ≤ 64 |
| A6 | 无限流图运行 + stop | 测 `sig → throttle → null_sink`：`run status` `state:running, alive:true`；`run stop` 后 `state:stopped, alive:false`；`run log` 可读 |
| A7 | 会话隔离 | 同时跑 A5 与 A6 两个会话，`stop` 其一后另一会话仍 `alive:true`；`run list` 两个都在 |
| A8 | 校验失败路径 | 未知块 key 的 `.grc`（手工构造）→ `graph validate` 返回 `ok:false, code:COMPILE_ERROR, details 非空`（结构预检给出），退出码 1；GRC 本身拒绝的坏图（类型不匹配连接、非法图 id）同样 `COMPILE_ERROR`；`graph add --key nope` → `INVALID_BLOCK`；`graph set blk --param nope=1` → `INVALID_PARAM` |
| A9 | JSON 纯净 | 上述每条命令 stdout 能被 `json.loads` 整体解析，恰为一个 JSON 对象 |
| A10 | 大输出裁剪 | `run log --tail 5 --max-bytes 200` 返回行数 ≤5 且字节 ≤200 左右上限并标 `truncated`；`blocks list --limit 999` 被钳到 200 |

## 11. 实施顺序

1. `util.py`（JSON 输出/错误、state dir、sid）
2. `gblocks.py`（GRC Platform 索引 + 查询/展示）
3. `ggraph.py`（读/写 .grc 模板、add/set/rm/connect/disconnect/info/new）
4. `gcompiler.py`（validate/generate，捕获 Messages）
5. `grunner.py` + `runner_entry.py`（会话、进程、log、tap）
6. `cli.py`（argparse + 分发）
7. 把 `grctl/` 与 `grctl.cmd` 同步进 stage；跑 A1–A10；更新文档。

---

## 回填记录（实现期校正，不改变接口）

- §4.3 / §6.18：`run stop` 的停止机制由「发 CTRL_BREAK」改为「写 `stop_request.json` 文件轮询 + 兜底 `taskkill`」，原因见 §6.18。
- §4.4：补充 `stats` 基于 `tail` 样本计算。
- §6.4：`graph new` 不做 GRC 自检，只写模板。
- §6.11 / §9 / §10 A8：新增结构预检（未知块 id、悬空连接端点），补记 GRC 3.10.12 实测行为。
- 验收实测（`tests/acceptance_v1.py`，A1–A10 共 37 条断言）：37 PASS / 0 FAIL。
- 路径机制更新（同步便携包原生 UTF-8 改造）：`setenv.cmd` 不再调用 `etc/portable_root.py` 建 ASCII 联接；中文+空格路径下 `info.block_count==582` 且 `blocks_dir` 为原生中文路径。
- AI 可用性增强（不改变冻结接口与错误码）：未知块 key 的 `NOT_FOUND`/`INVALID_BLOCK` 消息追加相近 key（`difflib` 匹配）与 `grctl blocks list --search` 提示；`--help` 末尾增加 9 步典型流程与硬规则（仍为纯文本，非 JSON）；配套技能文件夹见仓库 `skill/gnuradio-portable/`（包内同名 `skill/gnuradio-portable/`）。
- 作者展示信息（不改变冻结接口与错误码）：`info` 与 `--version` 增加 `title`、`author`、`callsign`（`BA4VIL`）；`--help` 末尾追加作者行。
- 加作者信息后复跑 A1–A10：37 PASS / 0 FAIL。

---

## English Summary

`grctl` is the command-line AI-access layer for the Windows portable GNU Radio 3.10.12 package (a standalone project, not pushed to any upstream repository). It exposes block discovery (582 blocks with Chinese labels, parameter schemas, ports, asserts), programmatic `.grc` graph editing, GRC-based validation/code generation, background flowgraph sessions with logs and stop control, and `vector_sink` tapping — all as single-JSON stdout with frozen error codes. The design keeps CLI as the single core; the MCP wrapper (7 tools) is a thin subprocess forwarder added in phase 2. Acceptance criteria A1–A10 are frozen in §10. Implementation backfills (recorded above the English summary): stop is file-polled via `stop_request.json` instead of console signals, tap `stats` are computed over the returned `tail` samples, and `validate/generate` add a structural pre-check for unknown block ids and dangling connection endpoints that GRC 3.10.12 itself tolerates; all 37 assertions pass.
