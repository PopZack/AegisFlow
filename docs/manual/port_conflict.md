# 本地端口被占用排查

## 现象
启动服务提示 `Address already in use`、`端口已被占用`，或 `bind: Only one usage of each socket address`。

## 排查步骤
1. 找出占用端口的进程：Windows 执行 `netstat -ano | findstr 端口号`，或在 PowerShell 执行 `Get-NetTCPConnection -LocalPort 端口号`，记下最后一列的 PID。
2. 确认进程身份：`tasklist /fi "PID eq 进程号"` 或任务管理器详细信息页，判断是否为残留的旧实例。
3. 结束残留进程：确认无误后执行 `taskkill /PID 进程号 /F`。
4. 若进程不能结束（系统服务），修改应用配置改用其他端口。
5. 动态端口范围冲突时，执行 `netsh int ipv4 show dynamicport tcp` 查看保留区间并避开。

## 建议
- 开发环境可为常用服务固定端口，并在文档中登记，避免互相冲突。
- 优先定位进程再决定结束或换端口，不要盲目 taskkill。
