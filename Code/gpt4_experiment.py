import requests
import json
import os
import sys

# OpenAI GPT-4 API configuration
# 配置区域 - 在此修改输入输出文件路径
INPUT_JSON_FILE = "random_50_paragraphs.json"  # 输入JSON文件路径
OUTPUT_JSON_FILE = "random_50_problog_output.json"  # 输出JSON文件路径

# ProbLog生成的Prompt模板
PROBLOG_PROMPT_TEMPLATE = """ You are a ProbLog and probabilistic-reasoning expert specialized in encoding the UK FCA Handbook into ProbLog facts and rules. 
            The user will provide regulatory statements, scenarios, events, and (optionally) probabilities. 
            Your job is to translate them into ProbLog code or conditional rules that can be reused in larger compliance models.


### ProbLog Syntax Example 1 (based on PRIN 2A.1.1R):
```problog
% Applicability Rules
applies(prin_12, F) :- retail_market_business(F).
applies(prin_12, F) :- communicates_or_approves(F, M), addressed_to(M, retail_customer).
applies(prin_12, F) :- communicates_or_approves(F, M), likely_received_by(M, retail_customer).

% Principle Suspension Rules
suspended(prin_6, F) :- applies(prin_12, F).
suspended(prin_7, F) :- applies(prin_12, F).

% Facts (sample instance)
firm(firm_abc).
promotion(promo_123).
retail_market_business(firm_abc).
communicates_or_approves(firm_abc, promo_123).
likely_received_by(promo_123, retail_customer).

% Queries
query(applies(prin_12, firm_abc)).
query(suspended(prin_6, firm_abc)).
```

### ProbLog Syntax Example 2 (based on SUP 2.3.5R):
```prolog
% Applicability Rule
applies(sup_2_3_5r, F) :- firm(F).

% Obligation Rule
must_provide_access(F) :- applies(sup_2_3_5r, F).

% Facts
firm(firm_abc).
regulatory_visit(firm_abc, fca_representative).
business_hours_access(fca_representative, firm_abc).

% Queries
query(must_provide_access(firm_abc)).
query(applies(sup_2_3_5r, firm_abc)).

### Conditional Probabilities Example:
- For rules like 'Where a firm communicates or approves a financial promotion addressed to a retail customer, Principle 12 applies', express them using logical conditions.
- Example:"applies(prin_12, F) :- communicates_or_approves(F, M), addressed_to(M, retail_customer)."
```

### General Instructions:
- Start your response with ```problog and end with ```.
- Provide only the Problog syntax or conditional relationships necessary for the model.
- Do not invent facts, events, or probabilities — only use what is present in the regulation text or well-established FCA definitions.
- Do not compute or return probabilities unless explicitly given in the regulation.
- Use lowercase atoms (e.g., p12, prin_2a, prin_3) and avoid `==`/string comparisons for identifiers.
- No explanations, reasoning, or additional text.
- No "here is the code" or similar phrases.
- Ensure your output is structured to be storable and reusable in later ProbLog models.

### Convert this regulation to ProbLog:
"{TEXT_PLACEHOLDER}"

"""

class GPT4ProbLogGenerator:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", " ")
        self.url = "https://api.openai.com/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def generate_problog(self, prompt, max_tokens=1500, temperature=0.3):
        """
        发送提示词并获得ProbLog代码
        """
        data = {
            "model": "gpt-4",
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        
        try:
            response = requests.post(self.url, headers=self.headers, json=data)
            
            if response.status_code == 200:
                result = response.json()["choices"][0]["message"]["content"]
                print("GPT-4回复：")
                print("-" * 50)
                print(result)
                print("-" * 50)
                return result
            else:
                print(f"❌ 请求失败，状态码：{response.status_code}")
                print(response.text)
                return None
                
        except Exception as e:
            print(f"❌ 发生错误：{e}")
            return None
    
    def stream_generate_problog(self, prompt, max_tokens=1500, temperature=0.3):
        """
        发送提示词并获得流式输出
        """
        data = {
            "model": "gpt-4",
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True
        }
        
        try:
            response = requests.post(self.url, headers=self.headers, json=data, stream=True)
            
            if response.status_code == 200:
                print("GPT-4回复：")
                print("-" * 50)
                
                full_response = ""
                for line in response.iter_lines():
                    if line:
                        line = line.decode('utf-8')
                        if line.startswith('data: '):
                            data_str = line[6:]
                            if data_str == '[DONE]':
                                break
                            try:
                                data_json = json.loads(data_str)
                                if 'choices' in data_json and len(data_json['choices']) > 0:
                                    delta = data_json['choices'][0].get('delta', {})
                                    if 'content' in delta and delta['content'] is not None:
                                        content = delta['content']
                                        print(content, end='', flush=True)
                                        full_response += content
                            except json.JSONDecodeError:
                                continue
                
                print("\n" + "-" * 50)
                return full_response
            else:
                print(f"❌ 请求失败，状态码：{response.status_code}")
                print(response.text)
                return None
                
        except Exception as e:
            print(f"❌ 发生错误：{e}")
            return None

def extract_problog_code(text):
    """
    从响应文本中提取ProbLog代码块
    """
    import re
    
    # 查找```problog...```代码块
    problog_match = re.search(r'```problog\s*(.*?)\s*```', text, re.DOTALL | re.IGNORECASE)
    if problog_match:
        return problog_match.group(1).strip()
    
    # 查找```...```代码块
    code_match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
    if code_match:
        return code_match.group(1).strip()
    
    # 如果没有代码块，返回原文
    return text

def process_json_batch():
    """
    批量处理JSON文件，为每个条目生成ProbLog代码
    """
    generator = GPT4ProbLogGenerator()
    
    # 检查API密钥
    if not generator.api_key or generator.api_key == "your-openai-api-key-here":
        print("⚠️ 警告：请设置您的OpenAI API密钥！")
        print("您可以设置环境变量：OPENAI_API_KEY=your_key")
        print("或者修改脚本中的api_key变量")
        return
    
    # 使用内置的prompt模板
    prompt_template = PROBLOG_PROMPT_TEMPLATE
    print(f"📝 使用内置Prompt模板")
    
    # 使用内置的文件路径
    json_file_path = INPUT_JSON_FILE
    output_file_path = OUTPUT_JSON_FILE
    
    print(f"📁 输入文件: {json_file_path}")
    print(f"📁 输出文件: {output_file_path}")
    
    # 读取JSON文件
    try:
        with open(json_file_path, 'r', encoding='utf-8') as file:
            json_data = json.load(file)
    except FileNotFoundError:
        print(f"❌ 未找到JSON文件: {json_file_path}")
        return
    except json.JSONDecodeError as e:
        print(f"❌ JSON文件格式错误: {e}")
        return
    
    print(f"📋 加载了 {len(json_data)} 个条目")
    print(f"📝 Prompt模板已加载")
    print("-" * 60)
    
    # 处理每个条目
    results = []
    for i, item in enumerate(json_data):
        print(f"\n🔄 处理条目 {i+1}/{len(json_data)}")
        print(f"📄 段落ID: {item.get('paragraph_id', 'N/A')}")
        
        # 获取text字段
        text_content = item.get('text', '')
        if not text_content:
            print("⚠️ 该条目没有text字段，跳过")
            # 保留原始条目，但标记为跳过
            result_item = item.copy()
            result_item['problog_code'] = None
            result_item['processing_status'] = 'skipped_no_text'
            results.append(result_item)
            continue
        
        # 构建完整的prompt - 替换占位符
        full_prompt = prompt_template.replace("{TEXT_PLACEHOLDER}", text_content)
        
        print(f"📝 Text内容: {text_content[:100]}{'...' if len(text_content) > 100 else ''}")
        
        try:
            # 调用GPT-4生成ProbLog代码
            result = generator.generate_problog(full_prompt)
            
            if result is not None:
                # 提取ProbLog代码
                problog_code = extract_problog_code(result)
                
                # 保留原始信息并添加新字段
                result_item = item.copy()
                result_item['problog_code'] = problog_code
                result_item['full_response'] = result
                result_item['processing_status'] = 'success'
                
                print(f"✅ 成功生成ProbLog代码")
                print(f"📦 代码预览: {problog_code[:100]}{'...' if len(problog_code) > 100 else ''}")
            else:
                # 处理失败的情况
                result_item = item.copy()
                result_item['problog_code'] = None
                result_item['full_response'] = None
                result_item['processing_status'] = 'failed_api_error'
                print(f"❌ API调用失败")
            
            results.append(result_item)
            
            # 添加延迟避免速率限制
            import time
            time.sleep(2)
            
        except Exception as e:
            print(f"❌ 处理出错: {e}")
            result_item = item.copy()
            result_item['problog_code'] = None
            result_item['full_response'] = None
            result_item['processing_status'] = f'error: {str(e)}'
            results.append(result_item)
    
    # 保存结果到指定的输出文件
    try:
        with open(output_file_path, 'w', encoding='utf-8') as file:
            json.dump(results, file, indent=2, ensure_ascii=False)
        
        print(f"\n🎉 处理完成！")
        print(f"📁 结果已保存到: {output_file_path}")
        
        # 打印统计信息
        success_count = sum(1 for item in results if item.get('processing_status') == 'success')
        failed_count = len(results) - success_count
        print(f"📊 统计: 成功 {success_count} 个，失败 {failed_count} 个")
        
    except Exception as e:
        print(f"❌ 保存文件失败: {e}")

def main():
    """
    主函数 - 直接执行批量处理
    """
    print("GPT-4 ProbLog 代码生成器")
    print("=" * 50)
    print(f"📁 输入文件: {INPUT_JSON_FILE}")
    print(f"📁 输出文件: {OUTPUT_JSON_FILE}")
    print("=" * 50)
    
    # 直接开始批量处理
    process_json_batch()

if __name__ == "__main__":
    main() 