"""
测试 OpenRouter 连接的脚本
用于验证 OpenRouter API 配置是否正确
"""
import asyncio
import sys
import os
from pathlib import Path

# 添加项目路径到 sys.path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from backend.config import settings
from backend.app.services.llm_service import llm_service


async def test_openrouter_connection():
    """测试 OpenRouter 连接"""
    print("=" * 60)
    print("OpenRouter 连接测试")
    print("=" * 60)
    
    # 1. 检查配置
    print("\n[1] 检查配置...")
    print(f"  当前 LLM 提供商: {settings.LLM_PROVIDER}")
    print(f"  OpenRouter API Key: {'已配置 ✓' if settings.OPENROUTER_API_KEY else '未配置 ✗'}")
    print(f"  OpenRouter Base URL: {settings.OPENROUTER_BASE_URL}")
    print(f"  OpenRouter Model: {settings.OPENROUTER_MODEL}")
    
    if settings.LLM_PROVIDER != "openrouter":
        print("\n⚠️  警告: 当前 LLM_PROVIDER 不是 openrouter")
        print(f"  请在 .env 文件中设置: LLM_PROVIDER=openrouter")
        return False
    
    if not settings.OPENROUTER_API_KEY:
        print("\n❌ 错误: OPENROUTER_API_KEY 未配置")
        print("  请在 .env 文件中配置 OpenRouter API Key")
        return False
    
    # 2. 检查服务初始化
    print("\n[2] 检查 LLM 服务初始化...")
    provider_info = llm_service.get_current_provider()
    print(f"  服务提供商: {provider_info['provider']}")
    print(f"  使用模型: {provider_info['model']}")
    print(f"  客户端可用: {'是 ✓' if provider_info['available'] else '否 ✗'}")
    
    if not provider_info['available']:
        print("\n❌ 错误: LLM 客户端未初始化")
        return False
    
    # 3. 测试简单的 API 调用
    print("\n[3] 测试 API 调用...")
    try:
        print("  发送测试请求到 OpenRouter...")
        
        # 使用一个简单的测试提示
        test_prompt = "请用一句话介绍一下你自己。"
        
        # 构建请求参数
        request_params = {
            "model": llm_service.model,
            "messages": [
                {"role": "user", "content": test_prompt}
            ],
            "max_tokens": 100,
            "temperature": 0.7
        }
        
        # 发送请求
        response = await llm_service.client.chat.completions.create(**request_params)
        
        # 获取响应
        result = response.choices[0].message.content
        
        print(f"\n✓ API 调用成功!")
        print(f"  模型响应: {result[:200]}{'...' if len(result) > 200 else ''}")
        
        # 4. 测试 JSON 格式响应
        print("\n[4] 测试 JSON 格式响应...")
        json_prompt = """请返回一个 JSON 格式的响应，包含以下字段：
{
    "status": "success",
    "message": "这是一个测试消息"
}
只输出 JSON，不要包含其他内容。"""
        
        request_params = {
            "model": llm_service.model,
            "messages": [
                {"role": "user", "content": json_prompt}
            ],
            "max_tokens": 100,
            "temperature": 0.3
        }
        
        response = await llm_service.client.chat.completions.create(**request_params)
        json_result = response.choices[0].message.content
        
        print(f"  模型响应: {json_result}")
        
        # 尝试解析 JSON
        import json
        try:
            parsed = json.loads(json_result)
            print(f"✓ JSON 解析成功: {parsed}")
        except json.JSONDecodeError as e:
            print(f"⚠️  JSON 解析失败: {e}")
            print(f"  原始响应: {json_result}")
        
        print("\n" + "=" * 60)
        print("✓ 测试完成！OpenRouter 配置正常。")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\n❌ API 调用失败: {e}")
        print(f"  错误类型: {type(e).__name__}")
        import traceback
        print(f"  详细错误:\n{traceback.format_exc()}")
        return False


async def main():
    """主函数"""
    success = await test_openrouter_connection()
    
    if success:
        print("\n🎉 恭喜！OpenRouter 配置测试通过！")
        print("   你现在可以使用 OpenRouter 生成剧本了。")
    else:
        print("\n❌ OpenRouter 配置测试失败，请检查配置后重试。")
        print("\n配置指南:")
        print("1. 在项目根目录的 backend/.env 文件中设置:")
        print("   LLM_PROVIDER=openrouter")
        print("   OPENROUTER_API_KEY=你的API密钥")
        print("   OPENROUTER_MODEL=anthropic/claude-3.5-sonnet")
        print("\n2. 获取 API Key:")
        print("   访问 https://openrouter.ai")
        print("   注册账号后在 Keys 页面创建 API Key")
    
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
