#!/usr/bin/env python3
"""批量分析所有日志文件"""

import os
import sys
import time
import colorama
from aiops_log_analyzer import main as analyze_log, generate_output_filename

# 初始化颜色支持
colorama.init()

def batch_analyze():
    """批量分析所有日志文件"""
    log_dir = "logs"
    report_dir = "reports"
    
    # 确保报告目录存在
    os.makedirs(report_dir, exist_ok=True)
    
    # 获取所有日志文件
    log_files = [f for f in os.listdir(log_dir) if f.endswith('.log')]
    
    if not log_files:
        print(f"{colorama.Fore.RED}[ERROR] No log files found in {log_dir}/{colorama.Style.RESET_ALL}")
        return
    
    print(f"{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")
    print(f"{colorama.Fore.CYAN}AIOps Batch Analysis{colorama.Style.RESET_ALL}")
    print(f"{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")
    print(f"{colorama.Fore.CYAN}[INFO] Found {len(log_files)} log files{colorama.Style.RESET_ALL}")
    
    # 分析每个日志文件
    for i, log_file in enumerate(log_files, 1):
        log_path = os.path.join(log_dir, log_file)
        report_path = generate_output_filename(log_path)
        
        print(f"\n{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")
        print(f"{colorama.Fore.CYAN}[{i}/{len(log_files)}] Analyzing: {log_file}{colorama.Style.RESET_ALL}")
        print(f"{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")
        
        # 修改全局配置
        import aiops_log_analyzer
        aiops_log_analyzer.LOG_FILE = log_path
        aiops_log_analyzer.OUTPUT_FILE = report_path
        
        # 执行分析
        try:
            start_time = time.time()
            analyze_log()
            end_time = time.time()
            
            print(f"{colorama.Fore.GREEN}[SUCCESS] Completed in {end_time - start_time:.2f} seconds{colorama.Style.RESET_ALL}")
            print(f"{colorama.Fore.GREEN}[REPORT] Saved to: {report_path}{colorama.Style.RESET_ALL}")
            
        except Exception as e:
            print(f"{colorama.Fore.RED}[ERROR] Failed to analyze {log_file}: {str(e)}{colorama.Style.RESET_ALL}")
        
        # 等待一段时间，避免 API 限流
        if i < len(log_files):
            print(f"{colorama.Fore.YELLOW}[WAIT] Waiting 5 seconds before next analysis...{colorama.Style.RESET_ALL}")
            time.sleep(5)
    
    print(f"\n{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")
    print(f"{colorama.Fore.GREEN}Batch analysis completed!{colorama.Style.RESET_ALL}")
    print(f"{colorama.Fore.CYAN}{'='*60}{colorama.Style.RESET_ALL}")

if __name__ == "__main__":
    batch_analyze()
