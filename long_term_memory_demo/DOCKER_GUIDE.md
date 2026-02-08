# LangGraph 长期记忆演示 - Docker 使用指南

本项目演示如何使用 LangGraph 和 PostgreSQL 实现长期记忆功能。

## 项目结构

```
long_term_memory_demo/
├── docker-compose.yml    # Docker Compose 配置文件
├── memory_agent.py       # LangGraph 记忆代理实现
├── requirements.txt      # Python 依赖包
├── .env                  # 环境变量配置
└── DOCKER_GUIDE.md       # 本文档
```

## 前置要求

1. **安装 Docker Desktop**
   - Windows: 从 https://www.docker.com/products/docker-desktop 下载并安装
   - 确保 Docker Desktop 正在运行

2. **安装 Python 3.9+**
   - 确保已安装 Python 3.9 或更高版本

## 快速开始

### 1. 启动 PostgreSQL 数据库

使用 Docker Compose 启动 PostgreSQL 容器：

```bash
docker-compose up -d
```

这个命令会：
- 下载 PostgreSQL 15 Alpine 镜像（如果尚未下载）
- 创建并启动一个名为 `langgraph_postgres` 的容器
- 暴露 5432 端口
- 创建一个持久化的数据卷

### 2. 验证数据库连接

等待几秒钟让数据库完全启动，然后验证连接：

```bash
docker-compose ps
```

你应该看到类似这样的输出：

```
NAME                  COMMAND                  SERVICE   STATUS          PORTS
langgraph_postgres    "docker-entrypoint.s…"   postgres   running (healthy)   0.0.0.0:5432->5432/tcp
```

或者使用以下命令测试连接：

```bash
docker exec -it langgraph_postgres psql -U langgraph -d langgraph_memory -c "SELECT version();"
```

### 3. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 4. 运行演示程序

```bash
python memory_agent.py
```

## 程序说明

`memory_agent.py` 演示了以下功能：

1. **会话持久化**：使用 PostgreSQL 存储对话历史
2. **多会话支持**：不同的 `thread_id` 可以维护独立的对话上下文
3. **记忆检索**：助手能够记住之前的对话内容并回答相关问题

### 演示流程

程序会执行以下对话：

1. **第一轮**：用户介绍自己（姓名和职业）
2. **第二轮**：询问刚才说了什么（测试短期记忆）
3. **第三轮**：询问职业（测试长期记忆）
4. **第四轮**：使用新的 thread_id 询问姓名（测试会话隔离）
5. **第五轮**：回到第一个 thread_id 询问姓名（验证记忆持久化）

## Docker Compose 配置说明

### 数据库配置

```yaml
environment:
  POSTGRES_USER: langgraph              # 数据库用户名
  POSTGRES_PASSWORD: langgraph_password # 数据库密码
  POSTGRES_DB: langgraph_memory         # 数据库名称
```

### 端口映射

```yaml
ports:
  - "5432:5432"
```

将容器的 5432 端口映射到主机的 5432 端口。

### 数据持久化

```yaml
volumes:
  - postgres_data:/var/lib/postgresql/data
```

使用命名卷 `postgres_data` 持久化数据库数据，即使容器删除也不会丢失数据。

### 健康检查

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U langgraph -d langgraph_memory"]
  interval: 10s
  timeout: 5s
  retries: 5
```

定期检查数据库是否就绪。

## 常用 Docker 命令

### 查看容器状态

```bash
docker-compose ps
```

### 查看容器日志

```bash
docker-compose logs -f postgres
```

### 停止容器

```bash
docker-compose stop
```

### 启动容器

```bash
docker-compose start
```

### 重启容器

```bash
docker-compose restart
```

### 停止并删除容器

```bash
docker-compose down
```

### 停止并删除容器及数据卷

```bash
docker-compose down -v
```

### 进入数据库容器

```bash
docker exec -it langgraph_postgres psql -U langgraph -d langgraph_memory
```

## 环境变量配置

在 `.env` 文件中配置数据库连接字符串：

```
DATABASE_URL=postgresql://langgraph:langgraph_password@localhost:5432/langgraph_memory
```

格式：`postgresql://用户名:密码@主机:端口/数据库名`

## 故障排除

### 问题 1：端口 5432 已被占用

如果本地已经运行了 PostgreSQL，可以修改 `docker-compose.yml` 中的端口映射：

```yaml
ports:
  - "5433:5432"  # 使用 5433 端口
```

同时更新 `.env` 文件中的 `DATABASE_URL`。

### 问题 2：容器启动失败

查看容器日志：

```bash
docker-compose logs postgres
```

常见原因：
- Docker Desktop 未运行
- 端口被占用
- 磁盘空间不足

### 问题 3：数据库连接失败

确保：
1. 容器正在运行：`docker-compose ps`
2. 数据库已就绪：等待健康检查通过
3. 连接字符串正确：检查 `.env` 文件

### 问题 4：Python 依赖安装失败

尝试升级 pip：

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## 清理数据

如果需要清理所有数据并重新开始：

```bash
docker-compose down -v
docker-compose up -d
```

这将删除所有数据卷，包括存储的对话历史。

## 技术栈

- **LangGraph**: 构建有状态的 AI 应用
- **PostgreSQL**: 关系型数据库，用于持久化存储
- **Docker**: 容器化部署
- **Docker Compose**: 多容器编排
- **LangChain**: LLM 应用开发框架
- **OpenAI API**: 大语言模型接口

## 扩展建议

1. **添加认证**：为数据库添加更安全的认证机制
2. **使用环境变量**：将 API Key 等敏感信息存储在环境变量中
3. **添加日志**：记录对话历史和系统日志
4. **监控**：添加 Prometheus/Grafana 监控
5. **备份**：设置定期数据库备份

## 参考资料

- [LangGraph 官方文档](https://langchain-ai.github.io/langgraph/)
- [PostgreSQL 官方文档](https://www.postgresql.org/docs/)
- [Docker 官方文档](https://docs.docker.com/)
- [LangChain 官方文档](https://python.langchain.com/)
