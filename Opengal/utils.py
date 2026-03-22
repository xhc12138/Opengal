# utils.py （完整替换成这个）
import os
from pathlib import Path
import base64  # ← 新增 import


def read_all_text(folder_path: str) -> str:
    text = ""
    for file in Path(folder_path).glob("**/*.*"):
        if file.suffix.lower() in [".txt", ".md"]:
            text += f"\n\n=== {file.name} ===\n" + file.read_text(encoding="utf-8")
    return text.strip() or "（未找到文本素材）"


def get_image_base64(folder_path: str, character_name: str) -> list:
    images = []
    for ext in [".jpg", ".jpeg", ".png"]:
        path = Path(folder_path) / f"{character_name}{ext}"
        if path.exists():
            print(f"✅ 找到图片：{path.name}，正在转为 base64...")
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")

            # Dashscope 推荐使用 jpeg 格式
            mime = "jpeg" if ext.lower() in [".jpg", ".jpeg"] else "png"
            images.append(f"data:image/{mime};base64,{b64}")
    return images