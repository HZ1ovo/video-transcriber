"""
视频转文字 Web UI
使用方式：python app.py
"""
import os
import gradio as gr
from core import process_video

LANG_MAP = {
    "中文": "zh",
    "英文": "en",
    "日语": "ja",
    "自动识别": None,
}


def transcribe(url: str, api_key: str, language: str,
               base_url: str, progress=gr.Progress()):
    url = url.strip()
    if not url:
        return "请输入视频链接"

    # API Key 优先用输入值，其次读环境变量
    key = api_key.strip() or os.getenv("OPENAI_API_KEY", "")
    if not key:
        return "请输入 OpenAI API Key，或设置环境变量 OPENAI_API_KEY"

    lang_code = LANG_MAP.get(language)
    status_box = ["准备中..."]

    def on_progress(msg: str):
        status_box[0] = msg
        progress(0, desc=msg)

    result, error = process_video(
        url=url,
        api_key=key,
        language=lang_code,
        base_url=base_url or None,
        on_progress=on_progress,
    )

    if error:
        return f"错误：{error}"
    return result


# ── UI ────────────────────────────────────────────────────────────────────────

with gr.Blocks(title="视频转文字", theme=gr.themes.Soft()) as app:

    gr.Markdown("""
    # 视频转文字工具
    支持 **B站**（bilibili.com）和 **小红书**（xiaohongshu.com）视频链接
    使用 OpenAI **Whisper API** 进行云端语音识别
    """)

    url_input = gr.Textbox(
        label="视频链接",
        placeholder="粘贴 B站 或 小红书 视频链接...",
        lines=1,
    )

    with gr.Row():
        api_key_input = gr.Textbox(
            label="OpenAI API Key",
            type="password",
            placeholder="sk-...（也可设置环境变量 OPENAI_API_KEY）",
            scale=3,
        )
        language_select = gr.Radio(
            list(LANG_MAP.keys()),
            label="语言",
            value="中文",
            scale=2,
        )

    with gr.Accordion("高级设置（可选）", open=False):
        base_url_input = gr.Textbox(
            label="API Base URL",
            placeholder="留空则使用 OpenAI 官方地址，国内中转填写对应地址",
            lines=1,
        )

    submit_btn = gr.Button("开始转录", variant="primary", size="lg")

    output = gr.Textbox(
        label="转录结果",
        lines=20,
        show_copy_button=True,
        placeholder="转录结果将在此显示...",
    )

    submit_btn.click(
        fn=transcribe,
        inputs=[url_input, api_key_input, language_select, base_url_input],
        outputs=output,
    )

if __name__ == "__main__":
    app.launch(inbrowser=True)
