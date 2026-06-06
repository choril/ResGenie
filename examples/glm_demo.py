import os 
import sys
import tiktoken

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services.llm_service import create_llm_service, LLMProvider

services = create_llm_service(LLMProvider.GLM, model='glm-5', temperature=0.7)

generated_content = ""
for chunk in services.generate_stream("简要介绍一下大模型"):
    print(chunk, end='', flush=True)
    generated_content += chunk
print()

encoding = tiktoken.get_encoding("cl100k_base")
token_count = len(encoding.encode(generated_content))
print(f"\n生成内容的Token数: {token_count}")
