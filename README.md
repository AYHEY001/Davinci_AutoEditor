# 🎬 AI Auto Editor for DaVinci Resolve

利用 AI 自动剪掉视频中的语气词（uh, um, 啊, 那个）并根据音轨自动切换多机位角度的 DaVinci Resolve 插件。

## ✨ 功能特性

- **语气词检测**: 使用 faster-whisper 精确识别语气词并提供时间戳
- **多机位自动切换**: 根据音频质量自动选择最佳机位
- **批量标记**: 一键添加审查标记
- **GPU 加速**: 支持 CUDA 加速推理

## 📋 环境要求

- Python 3.10+
- DaVinci Resolve 18.0+
- FFmpeg (系统安装)

## 🚀 安装

### 1. 克隆项目

```bash
git clone https://github.com/AYHEY001/DaVinci-AutoEditor.git
cd daVinci_AutoEditor
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 安装 FFmpeg

**Windows:**
```powershell
choco install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

**Linux:**
```bash
sudo apt install ffmpeg
```

## 🎯 使用方法

### 方式一: 作为 Resolve 脚本运行

1. 将项目复制到 DaVinci Resolve 脚本目录:
   - Windows: `C:\Users\<username>\AppData\Roaming\Blackmagic Design\DaVinci Resolve\Support\Scripts\User\`
   - macOS: `/Users/<username>/Library/Application Support/Blackmagic Design/DaVinci Resolve/Support/Scripts/User/`

2. 在 DaVinci Resolve 中: **Workspace → Scripts → main.py**

### 方式二: 独立 GUI 模式

```bash
python main.py --gui
```

## 📁 项目结构

```
daVinci_AutoEditor/
├── main.py                 # 主入口
├── core/
│   ├── timeline_manager.py # Timeline API 封装
│   ├── audio_extractor.py  # 音频提取
│   ├── filler_detector.py # 语气词检测
│   └── multicam_switcher.py# 多机位切换
├── ui/
│   └── panel.py           # UI 面板
├── config/
│   └── filler_words.json  # 语气词词典
├── requirements.txt
└── setup.py
```

## ⚙️ 配置说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| model_size | 模型大小 (tiny/base/small/medium/large-v3) | medium |
| device | 运行设备 (cuda/cpu) | auto |
| language | 音频语言 (auto/zh/en) | auto |
| min_confidence | 最低置信度阈值 | 0.5 |

## 🔧 常见问题

### Q: 模型下载很慢怎么办？
A: 首次运行会自动下载模型，可手动下载后放到 `models/` 目录

### Q: 提示 FFmpeg 未找到？
A: 确保 FFmpeg 已安装并添加到系统 PATH

### Q: 如何更新语气词词典？
A: 编辑 `config/filler_words.json`

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 PR！
