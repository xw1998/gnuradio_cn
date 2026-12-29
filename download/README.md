# 便携包下载（分卷）

`GNU Radio 3.10.12 中文便携版.zip`（约 236.8 MB）超过 Gitee 单文件 100 MB 限制，
也无法作为发行版附件上传（超过 200 MB 上限），因此按 80 MiB 分卷放在本目录（`download/`）。

| 分卷文件 | 大小（字节） |
| --- | --- |
| `GNU Radio 3.10.12 中文便携版.zip.001` | 83,886,080 |
| `GNU Radio 3.10.12 中文便携版.zip.002` | 83,886,080 |
| `GNU Radio 3.10.12 中文便携版.zip.003` | 68,988,169 |

三个分卷按顺序拼接后即为完整的便携包 zip：

- 合并后大小：236,760,329 字节
- 合并后 SHA-256：`ad123cde26b1bc9851193de1f8f5373be1a8db5a531c8058b998a6be54d50d93`

## 合并方法

在 Gitee 页面逐个点开分卷下载到同一目录后，任选一种：

**7-Zip（推荐，无需先合并）**：只下载 `.zip.001` 三个分卷放同一目录，右键 `GNU Radio 3.10.12 中文便携版.zip.001` → 「7-Zip → 提取到当前文件夹」，直接得到 `GNU Radio 3.10.12 中文便携版/` 目录。

**Windows 命令行合并**（命令提示符或 PowerShell 中）：

```bat
copy /b "GNU Radio 3.10.12 中文便携版.zip.001"+"GNU Radio 3.10.12 中文便携版.zip.002"+"GNU Radio 3.10.12 中文便携版.zip.003" "GNU Radio 3.10.12 中文便携版.zip"
```

```powershell
cmd /c copy /b "GNU Radio 3.10.12 中文便携版.zip.001"+"GNU Radio 3.10.12 中文便携版.zip.002"+"GNU Radio 3.10.12 中文便携版.zip.003" "GNU Radio 3.10.12 中文便携版.zip"
```

**Linux / macOS**：

```bash
cat "GNU Radio 3.10.12 中文便携版.zip.001" "GNU Radio 3.10.12 中文便携版.zip.002" "GNU Radio 3.10.12 中文便携版.zip.003" > "GNU Radio 3.10.12 中文便携版.zip"
```

合并后先核对 SHA-256，再解压到任意目录（中文与空格路径均可），双击包根 `GNU Radio 中文便携版.exe` 即可。

## English Summary

The portable package `GNU Radio 3.10.12 中文便携版.zip` (~236.8 MB) exceeds Gitee's 100 MB per-file limit and cannot be attached to a release (over the 200 MB cap), so it is stored here in three 80-MiB volumes (`download/…zip.001/.002/.003`). Extract directly with 7-Zip on the `.001` part, or concatenate the three parts in order (`copy /b` on Windows, `cat` on Linux/macOS) to obtain the original zip (236,760,329 bytes, SHA-256 `ad123cde26b1bc9851193de1f8f5373be1a8db5a531c8058b998a6be54d50d93`). Unzip anywhere (Chinese and spaces in paths are supported) and double-click `GNU Radio 中文便携版.exe`.
