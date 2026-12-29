# Redis 与 MySQL 连接失败排查

## 现象
应用启动报错 `Connection refused`、`Can't connect to Redis/MySQL server`，或连接超时。

## 排查步骤
1. 确认服务进程存在：Windows 执行 `Get-Service redis, mysql` 查看状态是否为 Running；Linux 执行 `systemctl status redis mysql`。
2. 确认端口在监听：Redis 默认 6379、MySQL 默认 3306，执行 `netstat -ano | findstr 6379` 或 `Get-NetTCPConnection -LocalPort 3306`。
3. 核对连接配置：主机、端口、密码、数据库名是否与服务端一致，避免连到错误实例。
4. 检查绑定地址：服务端若只绑定 127.0.0.1，远程访问会被拒绝，需修改 bind 配置并重启服务。
5. 检查防火墙或安全组是否放行对应端口。

## 建议
- 使用 `redis-cli ping` 与 `mysql -h 主机 -u 用户 -p` 做最小连通性验证。
- 连接失败时先看服务与端口，再看配置与网络，最后看权限。
