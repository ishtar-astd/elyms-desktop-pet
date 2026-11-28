[Uploading README.md…]()
# 曳尔沐桌宠 · 通讯终端

《异环》非官方同人桌宠。曳尔沐会轻轻浮动、眨眼，头顶的呆毛会摆动。单击触发来电，手机屏幕会亮起。双击打开聊天，按住左键可以拖动。右键菜单可打开聊天、调整大小或退出。

## 启动

推荐使用 [Python 3.12 或 3.13](https://www.python.org/downloads/)。首次运行会联网安装依赖，依赖放在项目目录下的 `.venv`。

| 系统 | 启动方式 |
| --- | --- |
| Windows 10/11（x64） | 双击 `Start-Windows.cmd`。 |
| macOS（Apple 芯片或 Intel） | 双击 `Start-Mac.command`。也可以在终端输入 `bash `，把脚本拖进去，再按回车。 |

## 开发

在仓库根目录创建并激活虚拟环境，再运行以下命令。

```sh
python -m pip install -e .
python -m elyms_desktop_pet
```

安装后也可以使用 `elyms-desktop-pet` 启动。项目依赖和构建配置集中在 `pyproject.toml`。

```text
src/elyms_desktop_pet/
├── __main__.py       # python -m 启动入口
├── pet.py            # 桌宠窗口与交互
├── animation.py      # 角色动画
├── chat_window.py    # 聊天窗口
├── persona.py         # 曳尔沐的系统提示词
├── chat_memory.py    # 本地对话和偏好
├── model_api.py      # 模型接口
├── voice.py          # 录音和朗读
└── assets/elyms.png  # 角色原图
```

## 模型聊天

双击桌宠，打开「模型设置」。聊天模型 ID 留空时可使用离线演示。接入 AI 时填写服务商的 Base URL、你有权限使用的模型 ID 和 API Key。

聊天和转写的 API Key 可以分别勾选「记住」。点「确定」后，Key 会根据对应的 Base URL 保存到 Windows 凭据管理器或 macOS 钥匙串。取消勾选或清空对应的 Key，再点「确定」即可删除该地址的已存 Key。未勾选时，手动填写的 Key 仅在本次运行中使用。

| 服务 | 聊天 Base URL | 模型 ID |
| --- | --- | --- |
| OpenAI | `https://api.openai.com/v1` | 填写账户可用的文本聊天模型。 |
| DeepSeek | `https://api.deepseek.com` | 填写 DeepSeek 控制台显示的模型 ID。 |
| Ollama | `http://localhost:11434/v1` | 填写已下载的模型名。聊天 Key 可留空。 |

Base URL 填到服务根路径，程序会加上 `/chat/completions`。远程连接使用 HTTPS，本机服务可使用 HTTP。

## 角色人格

配置聊天模型后，每次请求都会使用 `src/elyms_desktop_pet/persona.py` 中的曳尔沐人格。提示词将六队副队长的联络工作、电子世界中的投影和她与朋友相处的方式融入桌宠聊天。日常回复按短聊设计，涉及主要剧情时等用户主动提起。

## 记忆

- **接着聊**。桌宠按服务地址和模型在本机保存最近八轮成功的 AI 对话。重启后会恢复，并将这些对话带入下一次请求。点「清空对话」可删除当前模型的对话记录。

## 语音

- **录音转文字**。在「模型设置」填写转写 Base URL、模型 ID 和 API Key。OpenAI 可用 `https://api.openai.com/v1` 与 `gpt-4o-mini-transcribe`。也可使用提供 `/audio/transcriptions` 的兼容服务。转写服务可与聊天服务分开配置。
- **开始录音**。点「录音」，说完再点「停止录音」。每段最长 30 秒。识别结果会放进输入框，确认后按回车发送。系统弹出麦克风权限请求时，请允许从终端或 Python 录音。
- **朗读回复**。点「朗读回复」，也可以勾选「自动朗读」。默认使用系统语音。安装中文系统语音后，桌宠会优先选用中文语音。


在 Windows 上，如果本机已有支持 `--start` 的语音启动脚本，可在仓库根目录的 `tts-local.json` 中加入 `voice_launcher`。桌宠启动后会在后台运行该脚本，脚本应在语音 API 就绪后以状态码 0 退出。模型载入期间点击朗读，桌宠会等载入完成再播放。已启动的本机服务可由启动脚本复用。
