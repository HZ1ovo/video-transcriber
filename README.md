# 视频转文字工具

支持 B站、小红书视频链接，使用 OpenAI Whisper API 转录。

## 前置准备

### 1. 安装 ffmpeg（必须）

下载地址：https://www.gyan.dev/ffmpeg/builds/
选择 `ffmpeg-release-essentials.zip`，解压后将 `bin` 目录加入系统 PATH。

验证安装：
```
ffmpeg -version
```

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

## 使用方式

```bash
python app.py
```

浏览器会自动打开，填入视频链接和 API Key 即可。

## API Key

- 获取 OpenAI API Key：https://platform.openai.com/api-keys
- 国内用户可使用中转服务，在"高级设置"中填写对应 Base URL

也可设置环境变量避免每次输入：
```bash
set OPENAI_API_KEY=sk-...
```

## 注意事项

- **小红书**：部分视频需要登录才能下载，若失败可尝试添加 cookies
- **B站**：大部分视频无需登录，付费/大会员内容不支持
- **文件大小**：Whisper API 单次限制 25MB，长视频会自动分片处理
