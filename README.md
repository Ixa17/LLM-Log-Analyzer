# LLM-Log-Analyzer

智能日志分析系统 - 使用大模型 API 进行服务器故障诊断与根因分析

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API

编辑 `aiops_log_analyzer.py` 第 47-49 行：

```python
API_KEY = "你的API密钥"      # 第 47 行
BASE_URL = "你的API地址"     # 第 48 行
MODEL_NAME = "你的模型名称"  # 第 49 行
```

### 3. 运行分析

```bash
# 分析单个日志
python aiops_log_analyzer.py

# 批量分析所有日志
python batch_analyzer.py
```

### 4. 查看报告

报告自动生成在 `reports/` 文件夹

---

## 日志文件

`logs/` 文件夹包含 5 个测试日志：

| 文件 | 年份 | 大小 | 说明 |
|------|------|------|------|
| `proxifier_crash.log` | 2018 | 237 KB | 代理软件日志（默认） |
| `spark_crash.log` | 2017 | 196 KB | Apache Spark 日志 |
| `openstack_crash.log` | 2017 | 595 KB | OpenStack 云平台日志 |
| `windows_crash.log` | 2016 | 285 KB | Windows 系统日志 |
| `real_server_crash.log` | 2008 | 281 KB | Hadoop 分布式文件系统日志 |

---

## 输出报告

报告自动保存到 `reports/` 文件夹，格式：

```
report_{日志文件名}_{YYYYMMDD_HHMMSS}.md
```

示例：
- 输入：`logs/spark_crash.log`
- 输出：`reports/report_spark_crash_20260520_144900.md`

特点：
- 自动生成唯一文件名
- 永不覆盖历史报告
- 时间戳精确到秒

---

## 目录结构

```
LLM-Log-Analyzer/
├── aiops_log_analyzer.py    # 主分析脚本
├── batch_analyzer.py        # 批量分析脚本
├── requirements.txt         # 依赖列表
├── README.md                # 说明文档
├── logs/                    # 测试日志
│   ├── proxifier_crash.log
│   ├── spark_crash.log
│   ├── openstack_crash.log
│   ├── windows_crash.log
│   └── real_server_crash.log
└── reports/                 # 诊断报告
    └── report_*.md
```

---

## 常见问题

### Q: 如何分析自己的日志？

修改 `aiops_log_analyzer.py` 第 55 行的 `LOG_FILE`，改成你的日志文件路径。

### Q: 如何更换 API？

修改 `aiops_log_analyzer.py` 第 47-49 行的 `API_KEY`、`BASE_URL`、`MODEL_NAME`。

### Q: 报告保存在哪里？

`reports/` 文件夹，文件名格式：`report_{日志名}_{时间戳}.md`

---


