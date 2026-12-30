[简体中文](README.md) · [English](README.en.md)

<img src="icon.png" width="88" alt="快找">

# 快找 QuickFind

在 Mac 上按文件名找文件。只记得几个字、版本号或后缀也能搜，命中文字会标黄。使用 AppKit 和 SQLite，本地建立索引，无需模型或在线服务。

## 安装

从 [Releases](https://github.com/1515mamingyang-cloud/QuickFind/releases) 选择对应的 DMG。要求 macOS 14 或更高版本。在「关于本机」查看芯片。

| Mac | 文件名后缀 |
|---|---|
| Apple 芯片，M 系列 | arm64.dmg |
| Intel 处理器 | x86_64.dmg |

退出旧版，把 QuickFind 拖进「应用程序」。构建包仅本地签名，未经 Apple 公证。如果系统拦截，请保留安全检查，也可从源码运行。

## 搜索\n\n后台同步时保持阅读位置和选中项。列表显示最后修改日期和创建日期，缺失值显示为「—」。复制路径和在访达显示位于搜索框下方。

| 输入 | 结果 |
|---|---|
| AI 安全 PPT | 文件名同时出现三个片段，不区分大小写 |
| 预算 2026 ext:xlsx ext:pdf | 包含预算和年份的 Excel 或 PDF |
| ext:tar.gz | 复合扩展名 |

按 ⌥ 空格唤起窗口（注册成功时标题栏会显示），⌘F 回到搜索框，↓ 进入结果，回车打开常见文档，⌘R 在访达定位，⌘L 复制路径。⌘W 关闭窗口，⌘Q 退出。

## 范围与隐私

首次从根目录扫描可访问的本地目录，随后先加载缓存再后台核对。可开启路径匹配、点开头的隐藏文件和应用包内部搜索。跳过受限目录、部分系统挂载和符号链接目标。不搜索正文或压缩包内部。FSEvents 不可用时使用 kqueue 与定时检查，改名可能延迟出现。

文件名和路径以明文保存在本机 `~/Library/Application Support/QuickFind/Desktop03`。退出后删除该目录可重建索引。提交反馈时请遮挡私人路径。

## 开发

在 macOS 使用 Python 3.12 运行 `python3 main.py`。执行 `python3 tests.py` 测试搜索和文件变化，执行 `python3 main.py --smoke` 检查窗口和高亮。安装 uv 后运行 `bash build.sh arm64` 或 `bash build.sh x86_64`。首次构建需要联网。界面为中文。

[MIT 许可证](LICENSE) · 随包 Python 运行环境保留各自许可。
