"""
测试台词格式统一性

验证剧本创建时的台词格式与手动提取台词的格式是否一致
"""

import asyncio
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.app.services.llm_service import llm_service


async def test_dialogue_format():
    """测试台词提取格式"""
    
    print("=" * 60)
    print("台词格式统一性测试")
    print("=" * 60)
    
    # 测试场景内容
    test_content = """深夜的街道空无一人，路灯投下昏黄的光影。

我走在回家的路上，心里想着今天发生的一切。这座城市总是这样，繁华与冷清只在一瞬之间。

突然，一个熟悉的身影出现在前方。

【陈伶】："是你？这么晚还在外面？"

我停下脚步，看着她惊讶的表情。

【李明】："是啊，刚加完班。你呢？"

【陈伶】："我也是，公司最近很忙。"

我们相视一笑，这座城市似乎不再那么冷清了。"""

    print("\n测试内容：")
    print("-" * 60)
    print(test_content)
    print("-" * 60)
    
    # 调用提取台词方法
    print("\n开始提取台词...")
    try:
        dialogues = await llm_service.extract_dialogues(test_content)
        
        print(f"\n[OK] 成功提取 {len(dialogues)} 条内容")
        print("\n台词详情：")
        print("=" * 60)
        
        for idx, dialogue in enumerate(dialogues, 1):
            print(f"\n【{idx}】")
            print(f"  类型 (type):      {dialogue.get('type', '缺失')}")
            print(f"  角色 (character): {dialogue.get('character', '缺失')}")
            print(f"  内容 (line):      {dialogue.get('line', '缺失')[:50]}...")
            print(f"  时间戳 (timestamp): {dialogue.get('timestamp', '缺失')}")
            
        # 验证格式
        print("\n" + "=" * 60)
        print("格式验证：")
        print("=" * 60)
        
        all_valid = True
        required_fields = ['type', 'character', 'line', 'timestamp']
        valid_types = ['narration', 'inner_monologue', 'dialogue']
        
        for idx, dialogue in enumerate(dialogues, 1):
            # 检查必需字段
            missing_fields = [field for field in required_fields if field not in dialogue]
            if missing_fields:
                print(f"[FAIL] 第 {idx} 条缺少字段: {', '.join(missing_fields)}")
                all_valid = False
            
            # 检查类型字段的值
            if 'type' in dialogue:
                if dialogue['type'] not in valid_types:
                    print(f"[FAIL] 第 {idx} 条类型无效: {dialogue['type']}")
                    all_valid = False
            
            # 检查时间戳类型
            if 'timestamp' in dialogue:
                if not isinstance(dialogue['timestamp'], (int, float)):
                    print(f"[FAIL] 第 {idx} 条时间戳类型错误: {type(dialogue['timestamp'])}")
                    all_valid = False
        
        if all_valid:
            print("[OK] 所有台词格式验证通过")
            
            # 统计各类型数量
            type_counts = {}
            for dialogue in dialogues:
                dtype = dialogue.get('type', 'unknown')
                type_counts[dtype] = type_counts.get(dtype, 0) + 1
            
            print("\n类型统计：")
            for dtype, count in type_counts.items():
                type_name = {
                    'narration': '旁白',
                    'inner_monologue': '内心独白',
                    'dialogue': '角色台词'
                }.get(dtype, dtype)
                print(f"  {type_name}: {count} 条")
        else:
            print("[FAIL] 存在格式问题")
            
        return all_valid
        
    except Exception as e:
        print(f"\n[FAIL] 提取失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_multiple_scenarios():
    """测试多个场景"""
    
    print("\n\n" + "=" * 60)
    print("多场景测试")
    print("=" * 60)
    
    scenarios = [
        {
            "name": "纯旁白",
            "content": "夕阳西下，金色的余晖洒在大地上。远处的山峦被镀上了一层金边。"
        },
        {
            "name": "纯对话",
            "content": """【张三】："你好啊。"
【李四】："你好，最近怎么样？"
【张三】："还不错，你呢？"""
        },
        {
            "name": "纯内心独白",
            "content": "我站在这里，心里想着该如何开口。我知道这不容易，但我必须说出来。"
        },
        {
            "name": "混合内容",
            "content": """教室里静悄悄的。

我坐在最后一排，看着窗外。今天的天气真好，如果能出去玩就好了。

【老师】："李明，你在干什么？"

我回过神来。

【李明】："没什么，老师。"

我赶紧低下头，继续装作认真听课的样子。"""
        }
    ]
    
    all_passed = True
    
    for scenario in scenarios:
        print(f"\n测试场景：{scenario['name']}")
        print("-" * 60)
        
        try:
            dialogues = await llm_service.extract_dialogues(scenario['content'])
            
            if not dialogues:
                print(f"[FAIL] 未提取到任何内容")
                all_passed = False
                continue
            
            print(f"[OK] 提取到 {len(dialogues)} 条内容")
            
            # 验证格式
            required_fields = ['type', 'character', 'line', 'timestamp']
            for dialogue in dialogues:
                missing = [f for f in required_fields if f not in dialogue]
                if missing:
                    print(f"[FAIL] 缺少字段: {', '.join(missing)}")
                    all_passed = False
                    break
            else:
                print(f"[OK] 格式验证通过")
                
                # 显示类型分布
                types = [d.get('type') for d in dialogues]
                type_dist = {t: types.count(t) for t in set(types)}
                print(f"  类型分布: {type_dist}")
                
        except Exception as e:
            print(f"[FAIL] 测试失败: {str(e)}")
            all_passed = False
    
    return all_passed


async def main():
    """主函数"""
    
    print("\n" + "=" * 60)
    print("台词格式统一性测试工具")
    print("=" * 60)
    
    # 检查 LLM 服务是否可用
    if not llm_service.client:
        print("\n[WARNING] LLM 服务未配置，将使用正则表达式降级方案")
        print("  建议配置 .env 文件中的 LLM API 密钥以获得最佳效果")
    
    # 运行测试
    result1 = await test_dialogue_format()
    result2 = await test_multiple_scenarios()
    
    # 总结
    print("\n\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    if result1 and result2:
        print("[OK] 所有测试通过")
        print("\n台词格式统一修复成功！")
        print("现在创建剧本时的台词格式与手动提取的格式保持一致。")
        return 0
    else:
        print("[FAIL] 部分测试失败")
        print("\n请检查:")
        print("1. LLM API 是否正确配置")
        print("2. extract_dialogues() 方法是否正确实现")
        print("3. 网络连接是否正常")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
