"""LLM服务使用示例

演示如何使用LLMService类调用Ollama和OpenAI模型
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services import LLMProvider, create_llm_service

def example_basic_usage():
    """基本使用示例"""
    print("=" * 60)
    print("示例1: 基本使用")
    print("=" * 60)
    
    service = create_llm_service()
    
    try:
        response = service.generate("你好，请用一句话介绍你自己")
        print(f"响应: {response}")
    except Exception as e:
        print(f"错误: {e}")
    
    print()


def example_with_system_prompt():
    """带系统提示词的示例"""
    print("=" * 60)
    print("示例2: 带系统提示词")
    print("=" * 60)
    
    service = create_llm_service()
    
    try:
        response = service.generate(
            "什么是人工智能？",
            system_prompt="你是一个专业的AI助手，请用简洁明了的语言回答问题。"
        )
        print(f"响应: {response}")
    except Exception as e:
        print(f"错误: {e}")
    
    print()


def example_with_messages():
    """使用消息列表的示例"""
    print("=" * 60)
    print("示例3: 使用消息列表")
    print("=" * 60)
    
    from langchain_core.messages import HumanMessage, SystemMessage
    
    service = create_llm_service()
    
    messages = [
        SystemMessage(content="你是一个专业的学术研究助手。"),
        HumanMessage(content="请简要介绍机器学习的基本概念。")
    ]
    
    try:
        response = service.generate_messages(messages)
        print(f"响应: {response}")
    except Exception as e:
        print(f"错误: {e}")
    
    print()


def example_stream():
    """流式生成示例"""
    print("=" * 60)
    print("示例4: 流式生成")
    print("=" * 60)
    
    service = create_llm_service()
    
    try:
        for chunk in service.generate_stream("请详细描述人工智能的发展历程"):
            print(chunk, end="", flush=True)
        print()
    except Exception as e:
        print(f"\n错误: {e}")
    
    print()


def example_temperature():
    """调整温度参数示例"""
    print("=" * 60)
    print("示例5: 调整温度参数")
    print("=" * 60)
    
    service = create_llm_service()
    
    print("低温度 (0.2):")
    service.set_temperature(0.2)
    try:
        response = service.generate("生成一个随机的句子")
        print(f"  {response}")
    except Exception as e:
        print(f"  错误: {e}")
    
    print("高温度 (0.9):")
    service.set_temperature(0.9)
    try:
        response = service.generate("生成一个随机的句子")
        print(f"  {response}")
    except Exception as e:
        print(f"  错误: {e}")
    
    print()


def example_health_check():
    """健康检查示例"""
    print("=" * 60)
    print("示例6: 健康检查")
    print("=" * 60)
    
    service = create_llm_service()
    
    is_healthy = service.health_check()
    print(f"Ollama服务状态: {'✓ 正常' if is_healthy else '✗ 异常'}")
    
    print()


def example_glm_fallback():
    """GLM降级示例"""
    print("=" * 60)
    print("示例7: GLM降级（需要配置GLM_API_KEY）")
    print("=" * 60)
    
    from src.core.config import settings
    
    if not settings.glm_api_key:
        print("未配置GLM_API_KEY，跳过此示例")
        print()
        return
    
    service = create_llm_service(
        provider=LLMProvider.OLLAMA,
        model="glm-5",
        fallback_to_glm=True
    )
    
    try:
        response = service.generate("你好")
        print(f"响应: {response}")
        print(f"使用的提供商: {service.provider.value}")
    except Exception as e: 
        print(f"错误: {e}")
    
    print()


def main():
    """运行所有示例"""
    print("\n" + "=" * 60)
    print("LLM服务使用示例")
    print("=" * 60 + "\n")
    
    example_basic_usage()
    example_with_system_prompt()
    example_with_messages()
    example_stream()
    example_temperature()
    example_health_check()
    example_glm_fallback()
    
    print("=" * 60)
    print("示例运行完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
