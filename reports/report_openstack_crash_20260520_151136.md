# 《系统底层故障溯源与排雷报告》

## 一、系统概要

| 项目 | 值 |
|---|---|
| 宿主机 | `cp-1.slowvm1.tcloud-pg0.utah.cloudlab.us` |
| 物理内存 | 64,172 MB |
| 物理磁盘 | 15 GB |
| vCPU | 16 |
| nova-compute PID | 2931 |
| nova-api PID | 25746 |
| 日志时间跨度 | `2017-05-16 00:00:00` ~ `00:14:47` (≈15 min) |
| 观测到的实例数量 | ~15 个, 全部在同一镜像上 |
| 使用的镜像 | `0673dd71-34c5-4fbb-86c4-40623fbe45b4` (base file: `a489c868...`) |

---

## 二、关键事实提取（去噪后）

我从海量重复的 `GET /servers/detail` (200 OK) 轮询噪音中, 提取出以下 **实际事件链**:

### 事件链模式（每个实例完全相同）

```
T+0s    : nova-api POST /servers → 202 (创建请求)
T+0s    : nova-compute compute.claims → Claim successful (内存/磁盘/vCPU充足)
T+0s    : nova-compute Creating image (下载/创建root disk)
T+0s~+13s: [nova-api 轮询中，servers/detail 返回 1759 len → 新实例状态为 building]
T+13s~+20s: VM Started → VM Paused (Lifecycle Event)
          : "During sync_power_state the instance has a pending task (spawning). Skip."
T+20s   : network-vif-plugged 事件到达 → VM Resumed
T+20s   : Instance spawned successfully / Took ~20s to spawn
T+20s~21s: Took ~21s to build instance
T+21s~25s: VM Stopped (Lifecycle Event)  ← **已收到DELETE请求**
T+25s~27s: Instance destroyed → Deallocating network
T+27s   : "No instances found for any event" (HTTP 404) ← 网络回调到达时实例已删除
T+27s~32s: WARNING: Unknown base file → Removable → Removing base file
```

---

## 三、故障定位与因果链分析

### 故障 #1 [中等] — 磁盘资源泄漏 / 资源追踪器报告不一致

**证据链：**

| 时间 | 事件 | 关键数值 |
|---|---|---|
| 00:00:13.658 | `resource_tracker` 审计 | `used_disk=20GB` (但物理仅15GB!) |
| 00:01:13.570 | 同上 | `used_disk=20GB, used_ram=2560MB, used_vcpus=1` |
| 00:03:16.611 | 同上(所有实例删除后) | **`used_disk=0GB, used_ram=512MB, used_vcpus=0`** ✅ |
| 00:05:17.499 | 同上 | `used_disk=0GB` ✅ |
| 00:06:18.102 | 同上(新实例启动后) | `used_disk=20GB, used_ram=2560MB` ← **再次异常** |

**形式逻辑推导：**

- **充分条件**: 若实例正在运行 → `resource_tracker` 报告 `used_disk=20GB`
- **必要条件**: 物理磁盘仅 15GB → 20GB 使用量在物理上不可能
- **结论**: `resource_tracker` 的 `used_disk` 指标存在**统计偏差**（可能是 qcow2 sparse image 的虚拟大小而非实际占用），这是 OpenStack 在 `Nova-compute` 的 resource_tracker 中的一个已知显示问题，**不构成真正的 OOM 或磁盘耗尽**，但会误导调度器。

---

### 故障 #2 [低~中] — 镜像缓存竞态条件（反复循环）

**证据链：**

```
T1: WARNING: Unknown base file: /var/lib/nova/instances/_base/a489c868...
T2: INFO:    Removable base files: [同上]
T3: INFO:    Removing base or swap file: [同上]        ← 刚删除
T4: INFO:    Active base files: [同上]                  ← 新实例又创建了
T5: WARNING: Unknown base file: [同上]                  ← 再次发现"未知"
T6: INFO:    Base or swap file too young to remove       ← 5分钟保护期
T7: (5分钟后) INFO: Removing base or swap file           ← 再次删除
```

**形式逻辑推导：**

- **必要条件**: 镜像缓存清理周期(5s)与实例创建/删除周期(≈40s)存在**时序耦合**
- **充分条件**: 若实例在 base file 存活期间被删除 → imagecache 标记文件为 "Unknown" → 到期后清理 → 下一实例又重新创建
- **因果链**: 这是一个**自激振荡**——镜像缓存的清理逻辑与实例生命周期的快速创建/销毁形成正反馈循环

---

### 故障 #3 [中等] — 网络 VIF 插件事件的系统性迟到（Race Condition）

**证据链（贯穿全部实例）：**

| 实例 ID | Delete 请求时间 | network-vif-plugged 到达时间 | 回调结果 |
|---|---|---|---|
| b9000564 | ~00:00:17.504 | ~00:00:10.279 | ✅ 成功(实例仍存在) |
| 96abccce | ~00:00:59.410 | ~00:00:51.633 | ✅ 成功 |
| 78dc1847 | ~00:02:21.625 | ~00:02:14.310 | ✅ 成功 |
| **95960536** | **~00:03:03.497** | **~00:02:55.621** | ✅ 但接近极限 |
| **7e7cc42f** | **~00:03:43.998** | **~00:03:36.979** | ✅ 但接近极限 |
| **(后续全部)** | — | — | **每轮都是 destroy → event arrives → 404** |

**关键事件序列（以实例 `af5f7392` 为例）：**

```
00:04:25.923  DELETE /servers/af5f7392 → 204
00:04:25.958  Terminating instance
00:04:26.173  Instance destroyed successfully
00:04:27.457  Deallocating network (0.48s)
00:04:29.480  HTTP exception: "No instances found for any event" ← neutron 回调太晚
```

**形式逻辑推导：**

- **充分条件**: 若 DELETE 先于 network-vif-plugged 到达 → neutron 回调无实例可匹配 → 返回 404
- **必要条件**: 实例生命周期 < network 回调延迟（≈40s < 回调延迟）
- **根因**: 外部自动化脚本/监控以 ~40s 周期创建+删除实例，而 neutron-agent 的 VIF 配置回调存在 ~20s 的固定延迟。当实例构建时间(~21s) + 删除窗口极窄时，回调到达时实例已不存在。

---

### 故障 #4 [信息] — 调度器实例列表同步不匹配

**证据链：**

```
00:04:59.397  nova-scheduler: "The instance sync for host 'cp-1...' did not match. Re-created its InstanceList."
00:07:00.405  同上
00:09:04.153  同上
00:11:05.153  同上
00:13:09.162  同上
```

**周期**: ≈每 2 分钟一次

**充分条件**: 若 compute 节点的实例列表与数据库不一致 → scheduler 触发重新同步

**因果链**: 这是故障 #3 的**下游效应**。由于实例生命周期极短(~40s)，而 scheduler 同步周期为 ~120s，在同步时间点上 compute 节点的状态与数据库中的已删除实例/新创建实例产生瞬态不一致。

---

## 四、综合因果图

```
外部自动化脚本（~40s周期：POST servers → GET detail轮询 → DELETE servers）
        │
        ├─→ [正常] 实例创建/销毁生命周期（~21s构建 + ~5s等待删除窗口）
        │
        ├─→ [故障#3] Neutron VIF 回调延迟(~20s) > 实例存活窗口
        │       │
        │       └─→ "No instances found for any event" (404)
        │               │
        │               └─→ [故障#4] Scheduler 实例列表频繁失同步
        │
        ├─→ [故障#2] 镜像缓存自激振荡（清理-重建-清理循环）
        │
        └─→ [故障#1] Resource tracker 磁盘指标显示异常（20GB > 物理15GB）
```

---

## 五、风险评估与建议

| 故障 | 严重性 | 影响 | 建议 |
|---|---|---|---|
| #1 磁盘指标异常 | 🟡 中 | 可能导致调度器决策错误(过度分配) | 检查 `[DEFAULT] disk_allocation_ratio` 配置; 确认 qcow2 sparse reporting |
| #2 镜像缓存振荡 | 🟡 中 | 频繁 I/O，浪费磁盘带宽 | 调整 `[libvirt] remove_unused_base_images` 和 `remove_unused_original_minimum_age_seconds` (默认300s) |
| #3 VIF 回调竞态 | 🟢 低(当前) | 若实例生命周期进一步缩短，可能导致网络未正确清理 | 为 neutron ML2 agent 优化 VIF 配置延迟；或在自动化脚本中增加实例存活等待时间 |
| #4 Scheduler 同步 | 🟢 低 | 信息性，自愈 | 无需处理，是 #3 的副作用 |

---

## 六、结论

**本系统未发生 OOM、进程崩溃或网络死锁。** 日志中的所有异常均为一个**极端的自动化压力测试场景**（约每 40 秒创建并销毁一个 2GB/1VCPU 实例）的次生效应。核心问题是 **Neutron VIF 插件回调延迟** 与 **实例极短生命周期** 之间的时序竞态，以及由此引发的镜像缓存振荡和调度器同步抖动。