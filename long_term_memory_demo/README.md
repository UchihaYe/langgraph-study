# LangGraph 长期记忆演示

使用 LangGraph 和 PostgreSQL 实现长期记忆功能的演示项目。

## 快速开始

### 1. 启动 PostgreSQL

```bash
docker-compose up -d
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 运行演示

```bash
python memory_agent.py
```

## 详细文档

请查看 [DOCKER_GUIDE.md](DOCKER_GUIDE.md) 获取完整的使用说明。

## 项目结构

- `docker-compose.yml` - Docker Compose 配置
- `memory_agent.py` - LangGraph 记忆代理实现
- `requirements.txt` - Python 依赖
- `.env` - 环境变量配置
- `DOCKER_GUIDE.md` - 详细使用文档

## 功能特性

- 使用 PostgreSQL 持久化存储对话历史
- 支持多会话管理
- 自动记忆和检索上下文信息
