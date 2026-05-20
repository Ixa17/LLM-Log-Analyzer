# 日志数据集说明

本文件夹包含多个真实的服务器日志数据集，用于 AIOps 智能分析。

## 数据集列表

| 文件名 | 来源 | 时间 | 行数 | 大小 | 说明 |
|--------|------|------|------|------|------|
| `real_server_crash.log` | HDFS | 2008 | 2,000 | 281 KB | Hadoop 分布式文件系统日志 |
| `spark_crash.log` | Spark | 2017 | 2,000 | 196 KB | Apache Spark 计算引擎日志 |
| `windows_crash.log` | Windows | 2016 | 2,000 | 285 KB | Windows 系统组件日志 |
| `openstack_crash.log` | OpenStack | 2017 | 2,000 | 595 KB | OpenStack 云平台日志 |
| `proxifier_crash.log` | Proxifier | 2018 | 2,000 | 237 KB | Proxifier 代理软件日志 |

## 数据来源

所有日志均来自 [LogPAI](https://github.com/logpai/loghub) 开源项目，这是日志分析领域最权威的基准数据集之一。

## 使用方法

### 分析单个日志
```bash
# 修改 aiops_log_analyzer.py 中的 LOG_FILE 变量
LOG_FILE = "logs/spark_crash.log"  # 或其他日志文件
```

### 批量分析
```python
# 可以编写脚本批量分析所有日志
import os
log_files = [f for f in os.listdir('logs') if f.endswith('.log')]
for log_file in log_files:
    # 调用分析函数
    pass
```

## 日志特征

### HDFS (2008)
- 数据节点通信
- 块分配和存储
- 文件系统操作

### Spark (2017)
- 执行器注册
- 安全管理器配置
- Akka 远程通信

### Windows (2016)
- 组件服务 (CBS)
- 系统初始化
- 服务栈加载

### OpenStack (2017)
- Nova API 请求
- 虚拟机生命周期
- 计算节点管理

### Proxifier (2018)
- 代理连接
- HTTPS 流量
- 网络会话管理

## 注意事项

1. 日志均为真实生产环境数据，包含正常运行噪音
2. 部分日志可能包含敏感信息（已脱敏处理）
3. 建议使用 AIOps 脚本进行智能分析，提取关键故障信息
