# maruko 的幻听 🌌

> 按住热键，对电脑说句话——一颗银河光球浮现，话音落下，文字已进光标。
> 完全离线的 Windows 桌面语音输入挂件：中英双语 · 阿拉伯数字 · 自动标点 · 宇宙系音效。

![四款皮肤](docs/img/orb-skins.png)

## ✨ 特性

| 能力 | 说明 |
|---|---|
| 🎙️ 语音输入 | sherpa-onnx 流式 Paraformer（中英双语），说完 ~0.3s 上屏 |
| 🌌 悬浮银河球 | 纯 CPU 渲染的螺旋星系光球（灵感源自 reactbits Galaxy）：随音量加速旋转、星核越说越亮、星点常驻微闪；无背板无边框，直接悬浮桌面 |
| 🔢 中英数字混搭 | 自研轻量 ITN：三点→3点 · 一万两千八百→12800 · 艾特→@ · 百分之七十→70% · g p t→gpt |
| 📝 自动标点 | CT-Transformer 标点恢复（int8 量化，~0.01s） |
| ⌨️ 双模式热键 | 开关（按一下开始/再按结束）· 长按（按住说/松开出），支持 `Ctrl+Shift+Space` 等组合键 |
| 🎨 皮肤×4 | 天际蓝 / 星云紫 / 青翠绿 / 落日渐橙（设置页实时预览） |
| 🔊 宇宙系音效 | 流星降临(开始) / 星核回响(完成) / 坠入虚空(取消)，numpy 合成 |
| 🗣️ 个人词库 | 错词=正确写法，逐行配置，上屏前自动替换 |
| 📋 历史记录 | 最近 20 条，托盘菜单一键复制 |
| 🔒 完全离线 | 模型全内置，本地 CPU 推理，零网络请求 |

## 📦 安装

**方式一：安装包（推荐）** — 到 [Releases](../../releases) 下载 `maruko-voice-setup.exe`：
路径可选（默认免管理员）· 桌面/开始菜单快捷方式 · 控制面板卸载入口 · 可选开机自启。

**方式二：绿色便携** — 下载 `语音挂件.exe`（单文件 ~365MB，模型内置），双击即用。

## 🚀 使用

1. 启动后托盘出现光球图标（首次约 5 秒加载模型）
2. 点击任意输入框，按一下 **F9**（可自定义）→ 银河球浮现，开始说话
3. 再按一下 **F9**（长按模式：松手）→ 文字自动打进光标
4. **Esc** 或**点一下光球** = 取消；拖动光球 = 移动位置

## 🛠️ 技术栈

PySide6 · sherpa-onnx（流式 Paraformer + CT-Transformer 标点）· numpy（ITN / 星系渲染 / 音效合成）· NSIS（安装包）

## 🙏 致谢

- 原始雏形：[Jonas-Willems/Speech_to_Text](https://github.com/Jonas-Willems/Speech_to_Text)（MIT）
- 光球灵感：[reactbits.dev](https://reactbits.dev/) Orb / Galaxy（MIT + Commons Clause，仅作产品一部分使用）
- 模型：[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) · Paraformer 中英双语 · CT-Transformer 标点（Apache 2.0）

## 📄 License

MIT — 见 [LICENSE](LICENSE)
