import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

def generate_mermaid():
    with open("output/game_plan.json", "r", encoding="utf-8") as f:
        plan = json.load(f)

    system_prompt = """你是一位专业的 Galgame 流程图设计师。
请严格参考用户提供的复杂分支结构，生成**多次交织**的 Mermaid 代码。
要求：
- subgraph 标签如果包含中文或冒号，必须用 ["标签内容"] 双引号包裹，例如：subgraph RealityLine ["现实线：遗憾与错过"]
- 使用 flowchart TD
- 节点命名严格按规范：S01_010_Slug、C01_030_Sync_Request、E01_050_Ending
- 在现实线和IF线之间设置4-6个关键 Choice 节点 + BranchA/B + Merge
- 允许现实线和IF线多次交叉切换（增加交集）
- 最后只输出完整的 Mermaid 代码，不要任何解释。"""

    user_prompt = f"""根据以下双线大纲生成复杂交织 Mermaid 代码：

现实线大纲：
{json.dumps(plan.get('reality_outline', []), ensure_ascii=False, indent=2)}

IF线大纲：
{json.dumps(plan.get('if_outline', []), ensure_ascii=False, indent=2)}

严格按 System Prompt 生成！"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    completion = client.chat.completions.create(
        model="qwen3.5-plus",
        messages=messages,
        extra_body={"enable_thinking": True},
        stream=True
    )

    full_code = ""
    is_answering = False
    print("\n" + "=" * 20 + "思考过程" + "=" * 20)

    for chunk in completion:
        delta = chunk.choices[0].delta
        if hasattr(delta, "reasoning_content") and delta.reasoning_content:
            print(delta.reasoning_content, end="", flush=True)
        if hasattr(delta, "content") and delta.content:
            if not is_answering:
                print("\n" + "=" * 20 + "完整 Mermaid 代码" + "=" * 20)
                is_answering = True
            print(delta.content, end="", flush=True)
            full_code += delta.content

    os.makedirs("output", exist_ok=True)
    with open("output/story.mmd", "w", encoding="utf-8") as f:
        f.write(full_code.strip())
    print(f"\n✅ 多分支 Mermaid 生成完成！文件：output/story.mmd")
    print("   打开 mermaid.live 粘贴即可看到多次选择点和 Merge")

if __name__ == "__main__":
    generate_mermaid()