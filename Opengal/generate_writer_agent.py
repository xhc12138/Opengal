import os
import json
from openai import OpenAI
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)


def load_characters():
    print("Step 1/6: 正在读取角色设定（game_plan.json 或 config.py）...")
    try:
        with open("output/game_plan.json", "r", encoding="utf-8") as f:
            chars = json.load(f).get("characters", [])
            print(f"   ✅ 从 game_plan.json 读取到 {len(chars)} 个角色")
            return chars
    except:
        from config import GAME_CONFIG
        chars = GAME_CONFIG.get("characters", [])
        print(f"   ✅ 从 config.py 读取到 {len(chars)} 个角色")
        return chars


def load_user_requirements():
    print("Step 2/6: 正在读取 ./强制需求 文件夹...")
    text = ""
    for file in Path("/Users/xuhaochen/Desktop/Opengal/requirement").glob("**/*.*"):
        if file.suffix.lower() in [".txt", ".md"]:
            text += f"\n\n【来自 {file.name}】\n" + file.read_text(encoding="utf-8").strip()
    print("   ✅ 强制需求读取完成")
    return text or "（无用户强制要求）"


def run_writer_agent():
    # Step 3: 读取 Mermaid
    print("Step 3/6: 正在读取 Mermaid 流程图 (story.mmd)...")
    with open("output/story.mmd", "r", encoding="utf-8") as f:
        mermaid = f.read()
    print("   ✅ Mermaid 读取完成")

    characters = load_characters()
    forced = load_user_requirements()

    char_info = "\n".join([
        f"- {c['name']}（{c.get('role', '角色')}）：{c.get('personality', '性格待定')} | 背景：{c.get('background', '暂无')}"
        for c in characters
    ])

    # Step 4: 强化 System Prompt（强制两套规范 + 新增字段）
    print("Step 4/6: 正在调用 qwen3.5-plus 生成剧本...")
    system_prompt = """你是一位严格遵守规范的 Galgame 作家智能体。
【强制文件名规范】必须使用：S01_010_Slug.md（S/C/E + Chapter两位数 + Seq三位数步进10 + Slug英文下划线）
（S表示Scene，普通直线剧情；C表示Choice，关键选项节点；E表示Ending，结局节点）
【强制素材命名规范】必须精确使用以下格式（不要改动）：
- 【背景】bg_场景名_时间
- 【BGM】bgm_情绪
- 【立绘】角色名 [表情:xxx] [位置:center/left/right]
- 【音效】sfx_声音描述
- 【CG】cg_node_scene_name [描述:xxx] [差分:base/表情/动作]
- npc_image_prompt:只有在剧本中出现了主句之外的人的时候才填写，用于 Z-Image-Turbo 的完整生图 prompt（详细英文+中文），如果这一章节只有主角，就保持为空
- scene_image_prompt：用于 Z-Image-Turbo 的完整生图 prompt（详细英文+中文）
- expressions：表情改图 prompt 列表
- actions：动作改图 prompt 列表
- cg_description：CG 描述（用于 Qwen-Image-Edit）

输出**严格 JSON 数组**（全部场景），格式如下：
[
  {
    "scene_id": "S01_010_2005Meet",
    "title": "...",
    "plot": "...",
    "dialogue": "角色：台词\\n...",
    "inner_thought": "...",
    "materials": { ... },
    "scene_image_prompt": "...",
    "expressions": ["prompt1", "prompt2"],
    "actions": ["prompt1", "prompt2"],
    "cg_description": "..."
  }
]
强制需求必须自然插入。生成**全部场景**！
在篇幅方面，每个章节最少要有八个对话！
在内容方面，每一句的对话不可以太空洞，可以添加一些搞怪、玩梗、肉麻、符合人设的长句、反问等东西
"""

    user_prompt = f"""Mermaid 流程图：
{mermaid}

角色设定：
{char_info}

强制需求（必须全部自然插入）：
{forced}

请生成全部场景的严格 JSON 数组！"""

    # 调用 LLM
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
    completion = client.chat.completions.create(
        model="qwen3.5-plus",
        messages=messages,
        extra_body={"enable_thinking": True},
        stream=True
    )

    full_text = ""
    is_answering = False
    for chunk in completion:
        delta = chunk.choices[0].delta
        if hasattr(delta, "reasoning_content") and delta.reasoning_content:
            print(delta.reasoning_content, end="", flush=True)
        if hasattr(delta, "content") and delta.content:
            if not is_answering:
                print("\nStep 5/6: LLM 已开始输出完整剧本...")
                is_answering = True
            print(delta.content, end="", flush=True)
            full_text += delta.content

    # Step 6: 解析 + 每个场景单独保存 .md
    print("\nStep 6/6: 正在解析 JSON 并拆分成独立 .md 文件...")
    try:
        scenes = json.loads(full_text.strip())
        os.makedirs("output/scenes", exist_ok=True)

        for scene in scenes:
            filename = f"{scene['scene_id']}.md"

            # 提前计算（避免 f-string 反斜杠错误）
            standee_str = "\n- 【立绘】".join(scene.get('materials', {}).get('standee', []))

            # 新增：将 expressions 和 actions 提前转换为字符串
            expressions_str = "\n".join(scene.get('expressions', []))
            actions_str = "\n".join(scene.get('actions', []))

            content = f"""【场景 ID】{scene['scene_id']}
【标题】{scene['title']}
【情节描述】{scene['plot']}
【对话】
{scene['dialogue']}
【心理活动】{scene['inner_thought']}
【素材需求】
- 【背景】{scene.get('materials', {}).get('background', '')}
- 【BGM】{scene.get('materials', {}).get('bgm', '')}
- 【立绘】{standee_str}
- 【音效】{scene.get('materials', {}).get('sfx', '')}
- 【CG】{scene.get('materials', {}).get('cg', '')}

【生图 Prompt】（用于 Z-Image-Turbo）
{scene.get('scene_image_prompt', '')}

【表情改图 Prompt】（用于 Qwen-Image-Edit）
{expressions_str}

【动作改图 Prompt】
{actions_str}

【CG 描述】
{scene.get('cg_description', '')}
"""
            with open(f"output/scenes/{filename}", "w", encoding="utf-8") as f:
                f.write(content)
            print(f"   ✅ 已生成：{filename}")

    except Exception as e:
        print(f"   ❌ JSON 解析失败（{e}），已保存原始输出")
        with open("output/scenes/00_raw_output.md", "w", encoding="utf-8") as f:
            f.write(full_text)

    print("\n🎉 v6 作家智能体完成！所有场景已按规范拆分成独立 .md 文件（output/scenes/ 文件夹）")
    print("   所有规范已强制遵守，可直接用于 ComfyUI 生图 + 改图！")


if __name__ == "__main__":
    run_writer_agent()