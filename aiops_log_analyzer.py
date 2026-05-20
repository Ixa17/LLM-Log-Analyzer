#!/usr/bin/env python3
"""
AIOps 智能日志分析脚本
功能：读取服务器日志，调用大模型 API 进行故障诊断分析
作者：AIOps Engineer
"""

import os
import sys
import time
import json
import requests
import colorama
import tiktoken
from typing import Dict, List, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod
from datetime import datetime

# ==================== 自动切换到脚本所在目录 ====================
# 这样无论从哪个目录运行脚本，都能正确找到日志文件
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)

# 初始化颜色支持
colorama.init()

# ==================== 工具函数 ====================
def generate_output_filename(log_file: str) -> str:
    """
    根据输入日志文件名自动生成输出报告文件名
    
    规则：report_{日志文件名}_{时间戳}.md
    示例：logs/spark_crash.log → reports/report_spark_crash_20260520_131700.md
    """
    # 提取日志文件名（不含扩展名）
    log_name = os.path.splitext(os.path.basename(log_file))[0]
    
    # 生成时间戳
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 组合生成输出路径
    return f"reports/report_{log_name}_{timestamp}.md"

# ==================== 配置常量 ====================
# API 配置占位符 - 请根据实际情况修改
API_KEY = "your_api_key_here"  # 替换为你的 API 密钥
BASE_URL = "https://api.openai.com/v1"  # 替换为你的 API 地址
MODEL_NAME = "gpt-4"  # 替换为你要使用的模型

# 支持的 API 类型：openai, claude, local
API_TYPE = "openai"

# 日志文件路径
LOG_FILE = "logs/real_server_crash.log"  # 默认使用最新的日志 (2018)
# OUTPUT_FILE 将在 main() 中根据 LOG_FILE 自动生成

# 系统提示词
SYSTEM_PROMPT = """你是一个顶级的云原生底层架构师。用户将输入一段真实的、充满极高数据熵的服务器系统日志。请运用严密的形式逻辑（区分充分条件与必要条件），在海量的正常运行噪音中，揪出导致系统异常（如 OOM、网络死锁、进程崩溃）的核心逻辑链条。不要被并发的无关进程报错干扰。请输出一份结构化的《系统底层故障溯源与排雷报告》。"""

# ==================== 颜色定义 ====================
class Colors:
    """终端颜色定义"""
    INFO = colorama.Fore.CYAN
    SUCCESS = colorama.Fore.GREEN
    WARNING = colorama.Fore.YELLOW
    ERROR = colorama.Fore.RED
    HIGHLIGHT = colorama.Fore.WHITE
    RESET = colorama.Style.RESET_ALL
    BOLD = colorama.Style.BRIGHT

# ==================== 数据类定义 ====================
@dataclass
class LogAnalysisRequest:
    """日志分析请求"""
    log_content: str
    system_prompt: str
    model_name: str
    max_tokens: int = 4096

@dataclass
class LogAnalysisResponse:
    """日志分析响应"""
    success: bool
    report: str
    error_message: str = ""
    token_count: int = 0
    processing_time: float = 0.0

# ==================== 抽象基类 ====================
class LLMClient(ABC):
    """大语言模型客户端抽象基类"""
    
    @abstractmethod
    def analyze_log(self, request: LogAnalysisRequest) -> LogAnalysisResponse:
        """分析日志并返回诊断报告"""
        pass

# ==================== OpenAI 客户端 ====================
class OpenAIClient(LLMClient):
    """OpenAI API 客户端"""
    
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def analyze_log(self, request: LogAnalysisRequest) -> LogAnalysisResponse:
        """调用 OpenAI API 分析日志"""
        start_time = time.time()
        
        try:
            payload = {
                "model": request.model_name,
                "messages": [
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.log_content}
                ],
                "max_tokens": request.max_tokens,
                "temperature": 0.3  # 低温度以获得更稳定的分析结果
            }
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
                timeout=120  # 2分钟超时
            )
            
            if response.status_code == 200:
                result = response.json()
                report = result["choices"][0]["message"]["content"]
                token_count = result.get("usage", {}).get("total_tokens", 0)
                
                return LogAnalysisResponse(
                    success=True,
                    report=report,
                    token_count=token_count,
                    processing_time=time.time() - start_time
                )
            else:
                return LogAnalysisResponse(
                    success=False,
                    report="",
                    error_message=f"API 调用失败: HTTP {response.status_code} - {response.text}",
                    processing_time=time.time() - start_time
                )
                
        except requests.exceptions.Timeout:
            return LogAnalysisResponse(
                success=False,
                report="",
                error_message="API 调用超时，请检查网络连接或增加超时时间",
                processing_time=time.time() - start_time
            )
        except Exception as e:
            return LogAnalysisResponse(
                success=False,
                report="",
                error_message=f"API 调用异常: {str(e)}",
                processing_time=time.time() - start_time
            )

# ==================== Claude 客户端 ====================
class ClaudeClient(LLMClient):
    """Claude API 客户端"""
    
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "x-api-key": api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
    
    def analyze_log(self, request: LogAnalysisRequest) -> LogAnalysisResponse:
        """调用 Claude API 分析日志"""
        start_time = time.time()
        
        try:
            payload = {
                "model": request.model_name,
                "max_tokens": request.max_tokens,
                "messages": [
                    {"role": "user", "content": f"{request.system_prompt}\n\n{request.log_content}"}
                ]
            }
            
            response = requests.post(
                f"{self.base_url}/v1/messages",
                headers=self.headers,
                json=payload,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                report = result["content"][0]["text"]
                token_count = result.get("usage", {}).get("input_tokens", 0) + result.get("usage", {}).get("output_tokens", 0)
                
                return LogAnalysisResponse(
                    success=True,
                    report=report,
                    token_count=token_count,
                    processing_time=time.time() - start_time
                )
            else:
                return LogAnalysisResponse(
                    success=False,
                    report="",
                    error_message=f"API 调用失败: HTTP {response.status_code} - {response.text}",
                    processing_time=time.time() - start_time
                )
                
        except Exception as e:
            return LogAnalysisResponse(
                success=False,
                report="",
                error_message=f"API 调用异常: {str(e)}",
                processing_time=time.time() - start_time
            )

# ==================== 本地模型客户端 ====================
class LocalClient(LLMClient):
    """本地模型 API 客户端（兼容 OpenAI 格式）"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.headers = {"Content-Type": "application/json"}
    
    def analyze_log(self, request: LogAnalysisRequest) -> LogAnalysisResponse:
        """调用本地模型 API 分析日志"""
        start_time = time.time()
        
        try:
            payload = {
                "model": request.model_name,
                "messages": [
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.log_content}
                ],
                "max_tokens": request.max_tokens,
                "temperature": 0.3,
                "stream": False
            }
            
            response = requests.post(
                f"{self.base_url}/v1/chat/completions",
                headers=self.headers,
                json=payload,
                timeout=300  # 本地模型可能需要更长时间
            )
            
            if response.status_code == 200:
                result = response.json()
                report = result["choices"][0]["message"]["content"]
                token_count = result.get("usage", {}).get("total_tokens", 0)
                
                return LogAnalysisResponse(
                    success=True,
                    report=report,
                    token_count=token_count,
                    processing_time=time.time() - start_time
                )
            else:
                return LogAnalysisResponse(
                    success=False,
                    report="",
                    error_message=f"API 调用失败: HTTP {response.status_code} - {response.text}",
                    processing_time=time.time() - start_time
                )
                
        except Exception as e:
            return LogAnalysisResponse(
                success=False,
                report="",
                error_message=f"API 调用异常: {str(e)}",
                processing_time=time.time() - start_time
            )

# ==================== 客户端工厂 ====================
def get_client(api_type: str, api_key: str, base_url: str) -> LLMClient:
    """根据 API 类型创建对应的客户端"""
    if api_type.lower() == "openai":
        return OpenAIClient(api_key, base_url)
    elif api_type.lower() == "claude":
        return ClaudeClient(api_key, base_url)
    elif api_type.lower() == "local":
        return LocalClient(base_url)
    else:
        raise ValueError(f"不支持的 API 类型: {api_type}")

# ==================== 工具函数 ====================
def print_colored(message: str, color: str = Colors.RESET, end: str = "\n"):
    """打印彩色文本"""
    print(f"{color}{message}{Colors.RESET}", end=end)

def print_banner():
    """打印启动横幅"""
    banner = """
╔═══════════════════════════════════════════════════════════════════════════════╗
║                      AIOps Log Analysis System v1.0                           ║
║                  Server Fault Diagnosis & Root Cause Analysis                 ║
╚═══════════════════════════════════════════════════════════════════════════════╝
    """
    print_colored(banner, Colors.INFO)

def estimate_tokens(text: str) -> int:
    """使用 tiktoken 精确估算 token 数量"""
    try:
        # 使用 cl100k_base 编码器（GPT-4/3.5-turbo 使用）
        encoding = tiktoken.get_encoding("cl100k_base")
        tokens = encoding.encode(text)
        return len(tokens)
    except Exception as e:
        print_colored(f"[WARNING] tiktoken 估算失败，使用字符数估算: {str(e)}", Colors.WARNING)
        # 回退方案：按字符数估算（1 token ≈ 4 字符）
        return len(text) // 4

def read_log_file(file_path: str) -> Optional[str]:
    """读取日志文件"""
    print_colored(f"[INFO] Reading log file: {file_path}", Colors.INFO)
    
    if not os.path.exists(file_path):
        print_colored(f"[ERROR] File not found: {file_path}", Colors.ERROR)
        print_colored("[INFO] Please ensure the log file is in the same directory as the script", Colors.INFO)
        return None
    
    try:
        # 获取文件大小
        file_size = os.path.getsize(file_path)
        size_mb = file_size / (1024 * 1024)
        print_colored(f"[INFO] File size: {size_mb:.2f} MB", Colors.INFO)
        
        # 读取文件（处理编码异常）
        print_colored("[INFO] Reading file content...", Colors.INFO)
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # 估算 token 数量
        token_count = estimate_tokens(content)
        print_colored(f"[INFO] Estimated Token Count: {token_count:,}", Colors.INFO)
        
        # 检查 token 限制
        if token_count > 100000:  # 大多数模型的上下文限制
            print_colored("[WARNING] Log content is long, may exceed model context limit", Colors.WARNING)
            print_colored("[WARNING] Suggest extracting key parts or using a model with longer context", Colors.WARNING)
        
        print_colored("[SUCCESS] File reading completed", Colors.SUCCESS)
        return content
        
    except UnicodeDecodeError as e:
        print_colored(f"[ERROR] File encoding error: {str(e)}", Colors.ERROR)
        print_colored("[INFO] Trying other encodings...", Colors.INFO)
        
        # 尝试其他编码
        encodings = ['gbk', 'latin-1', 'ascii']
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                    content = f.read()
                print_colored(f"[SUCCESS] Successfully read with {encoding} encoding", Colors.SUCCESS)
                return content
            except:
                continue
        
        print_colored("[ERROR] All encoding attempts failed", Colors.ERROR)
        return None
        
    except Exception as e:
        print_colored(f"[ERROR] File reading failed: {str(e)}", Colors.ERROR)
        return None

def save_report(report: str, output_file: str) -> bool:
    """保存诊断报告"""
    try:
        print_colored(f"[INFO] Saving diagnostic report: {output_file}", Colors.INFO)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print_colored(f"[SUCCESS] Report saved: {output_file}", Colors.SUCCESS)
        return True
        
    except Exception as e:
        print_colored(f"[ERROR] Failed to save report: {str(e)}", Colors.ERROR)
        return False

def analyze_log_with_retry(client: LLMClient, request: LogAnalysisRequest, max_retries: int = 3) -> LogAnalysisResponse:
    """带重试机制的日志分析"""
    for attempt in range(max_retries):
        print_colored(f"[INFO] Attempt {attempt + 1} to analyze...", Colors.INFO)
        
        response = client.analyze_log(request)
        
        if response.success:
            return response
        
        if attempt < max_retries - 1:
            print_colored(f"[WARNING] Analysis failed, retrying in {2 ** attempt} seconds...", Colors.WARNING)
            time.sleep(2 ** attempt)  # 指数退避
        else:
            print_colored("[ERROR] Maximum retry attempts reached", Colors.ERROR)
    
    return response

# ==================== 主流程 ====================
def main():
    """主函数"""
    print_banner()
    
    # 自动生成输出文件名
    output_file = generate_output_filename(LOG_FILE)
    
    # 确保 reports 目录存在
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    # 1. 检查日志文件
    print_colored("=" * 60, Colors.INFO)
    print_colored("[STEP 1/4] Check log file", Colors.INFO)
    print_colored("=" * 60, Colors.INFO)
    
    log_content = read_log_file(LOG_FILE)
    if not log_content:
        print_colored("[ERROR] Cannot read log file, exiting program", Colors.ERROR)
        sys.exit(1)
    
    # 2. 准备分析请求
    print_colored("\n" + "=" * 60, Colors.INFO)
    print_colored("[STEP 2/4] Prepare analysis request", Colors.INFO)
    print_colored("=" * 60, Colors.INFO)
    
    # 显示配置信息
    print_colored(f"[INFO] API Type: {API_TYPE}", Colors.INFO)
    print_colored(f"[INFO] Model Name: {MODEL_NAME}", Colors.INFO)
    print_colored(f"[INFO] API URL: {BASE_URL}", Colors.INFO)
    
    # 创建客户端
    try:
        client = get_client(API_TYPE, API_KEY, BASE_URL)
        print_colored("[SUCCESS] API client created successfully", Colors.SUCCESS)
    except Exception as e:
        print_colored(f"[ERROR] Failed to create client: {str(e)}", Colors.ERROR)
        sys.exit(1)
    
    # 创建请求
    request = LogAnalysisRequest(
        log_content=log_content,
        system_prompt=SYSTEM_PROMPT,
        model_name=MODEL_NAME
    )
    
    # 3. 调用 API 分析
    print_colored("\n" + "=" * 60, Colors.INFO)
    print_colored("[STEP 3/4] Call LLM API for analysis", Colors.INFO)
    print_colored("=" * 60, Colors.INFO)
    
    print_colored("[WAIT] Waiting for LLM inference...", Colors.WARNING)
    print_colored("[INFO] Estimated processing time: 30-120 seconds (depends on log size and model)", Colors.INFO)
    
    # 显示进度条动画
    import threading
    
    stop_animation = threading.Event()
    
    def animate():
        """进度条动画"""
        chars = "|/-\\"
        i = 0
        while not stop_animation.is_set():
            sys.stdout.write(f"\r{Colors.WARNING}[PROCESSING] {chars[i % len(chars)]} Analyzing...{Colors.RESET}")
            sys.stdout.flush()
            time.sleep(0.1)
            i += 1
        sys.stdout.write("\r" + " " * 50 + "\r")
        sys.stdout.flush()
    
    # 启动动画线程
    animation_thread = threading.Thread(target=animate)
    animation_thread.daemon = True
    animation_thread.start()
    
    # 执行分析
    response = analyze_log_with_retry(client, request)
    
    # 停止动画
    stop_animation.set()
    animation_thread.join(timeout=1)
    
    # 4. 处理结果
    print_colored("\n" + "=" * 60, Colors.INFO)
    print_colored("[STEP 4/4] Process analysis results", Colors.INFO)
    print_colored("=" * 60, Colors.INFO)
    
    if response.success:
        print_colored("[SUCCESS] Analysis completed!", Colors.SUCCESS)
        print_colored(f"[INFO] Processing time: {response.processing_time:.2f} seconds", Colors.INFO)
        print_colored(f"[INFO] Token consumption: {response.token_count:,}", Colors.INFO)
        
        # 保存报告
        if save_report(response.report, output_file):
            print_colored("\n" + "=" * 60, Colors.SUCCESS)
            print_colored("Diagnostic report generated!", Colors.SUCCESS)
            print_colored("=" * 60, Colors.SUCCESS)
            print_colored(f"Report file: {os.path.abspath(output_file)}", Colors.SUCCESS)
            print_colored("=" * 60, Colors.SUCCESS)
            
            # 显示报告摘要
            print_colored("\nReport preview (first 500 characters):", Colors.INFO)
            print_colored("-" * 60, Colors.INFO)
            preview = response.report[:500]
            if len(response.report) > 500:
                preview += "\n... (view full report for more content)"
            print_colored(preview, Colors.HIGHLIGHT)
            print_colored("-" * 60, Colors.INFO)
        else:
            print_colored("[ERROR] Failed to save report", Colors.ERROR)
            sys.exit(1)
    else:
        print_colored("[ERROR] Analysis failed!", Colors.ERROR)
        print_colored(f"[ERROR] Error message: {response.error_message}", Colors.ERROR)
        print_colored("[INFO] Please check:", Colors.INFO)
        print_colored("  1. Is the API key correct?", Colors.INFO)
        print_colored("  2. Is the API URL accessible?", Colors.INFO)
        print_colored("  3. Is the network connection normal?", Colors.INFO)
        print_colored("  4. Is the model name correct?", Colors.INFO)
        sys.exit(1)
    
    print_colored("\n[INFO] Program execution completed", Colors.INFO)

# ==================== 入口点 ====================
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print_colored("\n[WARNING] User interrupted program", Colors.WARNING)
        sys.exit(0)
    except Exception as e:
        print_colored(f"\n[FATAL] Unexpected error occurred: {str(e)}", Colors.ERROR)
        import traceback
        traceback.print_exc()
        sys.exit(1)
