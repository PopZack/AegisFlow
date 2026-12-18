# Docker 常见问题排查手册

## 容器无法启动

排查：docker ps -a 看退出码。137 = OOM 被杀（内存不足）；139 = 段错误；125 = 守护进程错误。

处理：137 时限制容器内存或增加宿主机内存；检查镜像架构是否匹配（ARM 镜像跑 x86 会失败）。

## Docker Desktop 不启动

排查：确认 Docker Desktop 进程（com.docker.backend）在运行；监听端口 2375/2376 是否有服务。

处理：重启 Docker Desktop；WSL2 后端执行 wsl --shutdown 后重启；检查虚拟化是否开启（任务管理器→性能→CPU→虚拟化）。

## 磁盘占满

排查：Docker 镜像和容器日志持续增长，docker system df 查看占用。

处理：docker system prune 清理无用镜像/容器/网络；限制容器日志大小（log-opts max-size）。
