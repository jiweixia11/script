#!/usr/bin/env python3
"""测试台词提取功能"""

import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.services.llm_service import llm_service

async def test_extraction():
    """测试台词提取"""
    
    # 测试文本
    test_content = """深夜的街道空无一人，路灯投下昏黄的光影。

我走在回家的路上，心里想着今天发生的一切。这座城市总是这样，繁华与冷清只在一瞬之间。

突然，一个熟悉的身影出现在前方。

【陈伶】："是你？这么晚还在外面？"

我停下脚步，看着她惊讶的表情。

【主角】："是啊，刚加完班。你呢？"

【陈伶】："我也是，公司最近很忙。"

我们相视一笑，这座城市似乎不再那么冷清了。"""

    print("=" * 60)
    print("测试文本：")
    print(test_content)
    print("=" * 60)
    print("\n开始提取...\n")
    
    # 调用提取函数
    result = await llm_service.extract_dialogues(test_content)
    
    print("提取结果：")
    print("-" * 60)
    
    for i, item in enumerate(result):
        type_name = {
            "narration": "旁白",
            "inner_monologue": "内心独白",
            "dialogue": "角色台词"
        }.get(item.get("type", "dialogue"), "未知")
        
        print(f"\n{i+1}. [{type_name}] {item.get('character', '')} (时间戳: {item.get('timestamp', 0):.1f}s)")
        print(f"   内容: {item.get('line', '')}")
    
    print("\n" + "=" * 60)
    print(f"共提取 {len(result)} 项")
    
    # 统计各类型数量
    type_counts = {}
    for item in result:
        t = item.get("type", "dialogue")
        type_counts[t] = type_counts.get(t, 0) + 1
    
    print("\n类型统计：")
    for t, count in type_counts.items():
        type_name = {
            "narration": "旁白",
            "inner_monologue": "内心独白",
            "dialogue": "角色台词"
        }.get(t, t)
        print(f"  {type_name}: {count} 项")

if __name__ == "__main__":
    asyncio.run(test_extraction())
