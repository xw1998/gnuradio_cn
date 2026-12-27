# 端到端示例与常用配方

以下命令统一写作 `grctl`，实际调用为 `"<package_root>\grctl.cmd"`（Windows cmd 下路径带引号）。`--state-dir` 可换成任意工作目录下的状态目录。所有实测输出字段均来自 v1 实现。

## 示例：信号源 → 节流 → 加常量 → 向量接收器（float）

```text
grctl --state-dir work\state graph new work\demo.grc --id demo --title 演示
grctl --state-dir work\state graph add work\demo.grc --key analog_sig_source_x --name src --param type=float --param samp_rate=32000 --param waveform=analog.GR_COS_WAVE --param freq=1000 --param amp=1
grctl --state-dir work\state graph add work\demo.grc --key blocks_throttle --name thr --param type=float --param samples_per_second=32000
grctl --state-dir work\state graph add work\demo.grc --key blocks_add_const_vxx --name addc --param type=float --param const=0.5
grctl --state-dir work\state graph add work\demo.grc --key blocks_vector_sink_x --name sink --param type=float --param vlen=1
grctl --state-dir work\state graph connect work\demo.grc src:0 thr:0
grctl --state-dir work\state graph connect work\demo.grc thr:0 addc:0
grctl --state-dir work\state graph connect work\demo.grc addc:0 sink:0
grctl --state-dir work\state graph validate work\demo.grc
grctl --state-dir work\state graph generate work\demo.grc
grctl --state-dir work\state run start work\demo.grc --tap sink --timeout 3
grctl --state-dir work\state run wait <session> --timeout 15
grctl --state-dir work\state tap <session> --name sink --tail 8
grctl --state-dir work\state run log <session> --tail 10
```

实测要点：
- `graph validate` 返回 `{"ok":true,"errors":[],"warnings":[...]}`；`blocks_throttle` 会给一条 deprecated 警告，不影响运行。
- `run start` 返回 `session`（形如 `s20261227-112856-a0e2`）、`pid`、`state`、`session_dir`、`log`、`py`、`taps`。
- `tap` 返回 `total`（累计样本数）、`tail`（最后 N 个样本）、`stats:{count, abs_max, abs_mean}`（只基于 tail）。
- 日志里 `thread :error: function set_thread_name(...) not implemented` 是上游在 Windows 上的常规提示，不是失败。
- `run wait` 自然结束后 `state:"exited"`；`--timeout` 到点停止为 `stopped` 且 `timeout:true`。

## 配方：读取文件并统计（file_source → 流图）

1. `blocks list --search 文件源` 找到 `blocks_file_source`；`blocks show blocks_file_source --section params` 确认参数 id（`file`、`type`、`repeat` 等）。
2. 用 `blocks_vector_sink_x`（同 `type`）接收，`run start --tap sink --timeout 5`，再 `tap` 取尾样本。
3. 更长的数据落盘：改用 `blocks_file_sink` 写文件，结束后直接读该文件。

## 配方：复数（complex）链路

- 信号源 `--param type=complex`，节流 `--param type=complex`，接收器 `--param type=complex`。
- `tap` 的样本是 `[实部, 虚部]` 数组；`stats` 按模计算。
- 类型不一致会被 `validate` 拒绝并给出 `Source IO type "complex" does not match sink IO type "float"`。

## 配方：在已有 GRC 图上改参数再跑

```text
grctl graph info existing.grc
grctl graph set existing.grc src --param freq=2000
grctl graph validate existing.grc
grctl run start existing.grc --tap sink --timeout 3
```

## 配方：清理会话

`run stop <sid>`（必要时 `--force`）停止；旧会话目录保留在 `<state_dir>/sessions/`，不要手动删正在运行会话的目录。
