import os
import json
import base64
from openai import OpenAI
from dotenv import load_dotenv
from config import GAME_CONFIG
from prompts import SYSTEM_PROMPT
from utils import read_all_text, get_image_base64

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

def generate_game_plan():
    # 1. 读取素材
    materials_text = read_all_text(GAME_CONFIG["text_folder"])
    
    # 2. 准备图像（多模态）
    image_contents = []
    for char in GAME_CONFIG["characters"]:
        for img_data in get_image_base64(GAME_CONFIG["image_folder"], char["name"]):
            image_contents.append({"type": "image_url", "image_url": {"url": img_data}})

    # 3. User Prompt
    user_prompt = f"""游戏类型：{GAME_CONFIG['game_type']}
    角色设定（优先级最高）：
    {json.dumps(GAME_CONFIG['characters'], ensure_ascii=False, indent=2)}

    目标章节数：{GAME_CONFIG['scene_count']}（现实线和IF线各生成此数量场景，请确保剧情足够丰富、长度合适视觉小说）

    主线结局描述：{GAME_CONFIG.get('mainline_ending_desc') or '根据原始素材自然生成'}
    IF线结局提示：{GAME_CONFIG.get('ifline_ending_desc') or '让LLM自由发挥创意'}

    原始素材文本（仅作为故事引子，请大量扩展创作）：
    {materials_text}

    请严格按照 System Prompt 的 JSON 格式输出！"""
    # 4. 调用 qwen3.5-plus（按你官方示例 + 多模态 + 思考模式）
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": [{"type": "text", "text": user_prompt}] + image_contents}
    ]

    completion = client.chat.completions.create(
        model="qwen3.5-plus",
        messages=messages,
        extra_body={"enable_thinking": True},
        stream=True
    )

    # 5. 处理流式输出（思考过程 + 最终回复）
    full_content = ""
    is_answering = False
    print("\n" + "=" * 20 + "思考过程（LLM 正在深度推理）" + "=" * 20)
    
    for chunk in completion:
        delta = chunk.choices[0].delta
        if hasattr(delta, "reasoning_content") and delta.reasoning_content:
            print(delta.reasoning_content, end="", flush=True)
        if hasattr(delta, "content") and delta.content:
            if not is_answering:
                print("\n" + "=" * 20 + "完整回复（最终 JSON）" + "=" * 20)
                is_answering = True
            print(delta.content, end="", flush=True)
            full_content += delta.content

    # 6. 解析并保存 JSON
    try:
        result = json.loads(full_content.strip())
        os.makedirs("output", exist_ok=True)
        with open("output/game_plan.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n✅ 生成完成！文件已保存至：output/game_plan.json")
        return result
    except json.JSONDecodeError:
        print("\n❌ JSON 解析失败，请检查输出或稍后重试")
        return None

if __name__ == "__main__":
    generate_game_plan()
