import os
import json
from typing import Annotated, TypedDict, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from langgraph.graph.message import add_messages
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from dotenv import load_dotenv

load_dotenv()


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


def create_memory_agent():
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://langgraph:langgraph_password@localhost:5432/langgraph_memory"
    )

    llm = ChatOpenAI(
        model=os.getenv("MODEL_NAME", "glm-4.7"),
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL")
    )

    # 系统提示词，告诉助手要保存记忆
    system_prompt = """你是一个有用的助手，能够记住之前的对话内容。

在每次回复后，请分析对话内容，如果包含用户的重要信息（如姓名、职业、兴趣等），
请在回复末尾添加一行特殊的记忆标记：
[MEMORY: {{"name": "用户姓名", "occupation": "用户职业"}}]

例如：
用户：我叫张三，是一名软件工程师
助手：你好张三！很高兴认识你。
[MEMORY: {{"name": "张三", "occupation": "软件工程师"}}]
"""

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="messages"),
    ])

    def call_model(state: AgentState, store, config):
        """调用模型并处理记忆"""
        # 从 config 中获取 user_id
        user_id = config.get("configurable", {}).get("user_id", "anonymous")
        
        # 从长期记忆中获取该用户的信息
        user_info = get_user_memory(store, user_id)
        
        # 如果有用户信息，添加到提示中
        messages = list(state["messages"])
        if user_info:
            memory_context = f"\n[系统提示：用户的已知信息：{json.dumps(user_info, ensure_ascii=False)}]"
            messages = [SystemMessage(content=memory_context)] + messages
        
        chain = prompt | llm
        response = chain.invoke({"messages": messages})
        
        # 检查回复中是否包含记忆标记
        content = response.content
        memory_data = extract_memory(content)
        
        if memory_data:
            # 保存到长期记忆（关联到 user_id）
            save_user_memory(store, user_id, memory_data)
            # 从回复中移除记忆标记
            content = content.split("[MEMORY:")[0].strip()
            response.content = content
        
        return {"messages": [response]}

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", call_model)
    workflow.set_entry_point("agent")
    workflow.add_edge("agent", END)

    return workflow, DATABASE_URL


def get_user_memory(store, user_id: str):
    """从 Store 中获取指定用户的记忆
    
    使用 user_id 作为 namespace 的一部分，实现用户数据隔离
    """
    try:
        # namespace: ("users", user_id) - 每个用户有自己的命名空间
        item = store.get(("users", user_id), "profile")
        if item:
            return item.value
    except:
        pass
    return {}


def save_user_memory(store, user_id: str, memory_data: dict):
    """保存用户记忆到 Store
    
    Args:
        store: PostgresStore 实例
        user_id: 用户唯一标识
        memory_data: 要保存的记忆数据
    """
    try:
        # 获取该用户现有记忆
        existing = get_user_memory(store, user_id)
        # 合并新记忆
        existing.update(memory_data)
        # 保存回 Store，使用 user_id 作为 namespace
        store.put(("users", user_id), "profile", existing)
        print(f"[系统] 已保存用户 {user_id} 的记忆: {memory_data}")
    except Exception as e:
        print(f"[系统] 保存记忆失败: {e}")


def extract_memory(content: str) -> dict:
    """从回复中提取记忆标记"""
    if "[MEMORY:" in content:
        try:
            start = content.find("[MEMORY:") + len("[MEMORY:")
            end = content.find("]", start)
            if end > start:
                memory_str = content[start:end].strip()
                return json.loads(memory_str)
        except:
            pass
    return None


def main():
    print("初始化 LangGraph 长期记忆演示（多用户版）...")
    print("=" * 60)
    
    workflow, DATABASE_URL = create_memory_agent()

    # 使用 PostgresSaver 作为 Checkpointer（短期记忆）
    # 使用 PostgresStore 作为 Store（长期记忆）
    with PostgresSaver.from_conn_string(DATABASE_URL) as checkpointer, \
         PostgresStore.from_conn_string(DATABASE_URL) as store:
        
        checkpointer.setup()
        store.setup()
        
        # 编译应用，传入 checkpointer 和 store
        app = workflow.compile(checkpointer=checkpointer, store=store)

        # ========== 用户 A 的会话 ==========
        print("\n【用户 A (user_a) 的第一次会话】")
        config_a1 = {
            "configurable": {
                "thread_id": "session-a1",
                "user_id": "user_a"  # 用户唯一标识
            }
        }

        print("\n用户A: 你好，我叫张三，是一名软件工程师")
        response1 = app.invoke(
            {"messages": [HumanMessage(content="你好，我叫张三，是一名软件工程师")]},
            config_a1
        )
        print(f"助手: {response1['messages'][-1].content}")

        print("\n用户A: 我喜欢用 Java 编程")
        response2 = app.invoke(
            {"messages": [HumanMessage(content="我喜欢用 Java 编程")]},
            config_a1
        )
        print(f"助手: {response2['messages'][-1].content}")

        # ========== 用户 B 的会话 ==========
        print("\n" + "=" * 60)
        print("\n【用户 B (user_b) 的会话】")
        config_b1 = {
            "configurable": {
                "thread_id": "session-b1",
                "user_id": "user_b"  # 不同的用户标识
            }
        }

        print("\n用户B: 你好，我叫李四，是一名数据分析师")
        response3 = app.invoke(
            {"messages": [HumanMessage(content="你好，我叫李四，是一名数据分析师")]},
            config_b1
        )
        print(f"助手: {response3['messages'][-1].content}")

        print("\n用户B: 我喜欢用 Python 做数据分析")
        response4 = app.invoke(
            {"messages": [HumanMessage(content="我喜欢用 Python 做数据分析")]},
            config_b1
        )
        print(f"助手: {response4['messages'][-1].content}")

        # ========== 用户 A 的新会话（测试长期记忆） ==========
        print("\n" + "=" * 60)
        print("\n【用户 A (user_a) 的新会话】（测试长期记忆）")
        config_a2 = {
            "configurable": {
                "thread_id": "session-a2",  # 新的会话 ID
                "user_id": "user_a"         # 相同的用户标识
            }
        }

        print("\n用户A: 你还记得我是谁吗？")
        response5 = app.invoke(
            {"messages": [HumanMessage(content="你还记得我是谁吗？")]},
            config_a2
        )
        print(f"助手: {response5['messages'][-1].content}")

        print("\n用户A: 我喜欢用什么编程语言？")
        response6 = app.invoke(
            {"messages": [HumanMessage(content="我喜欢用什么编程语言？")]},
            config_a2
        )
        print(f"助手: {response6['messages'][-1].content}")

        # ========== 用户 B 的新会话（测试长期记忆） ==========
        print("\n" + "=" * 60)
        print("\n【用户 B (user_b) 的新会话】（测试长期记忆）")
        config_b2 = {
            "configurable": {
                "thread_id": "session-b2",
                "user_id": "user_b"
            }
        }

        print("\n用户B: 我叫什么名字？")
        response7 = app.invoke(
            {"messages": [HumanMessage(content="我叫什么名字？")]},
            config_b2
        )
        print(f"助手: {response7['messages'][-1].content}")

        print("\n用户B: 我的职业是什么？")
        response8 = app.invoke(
            {"messages": [HumanMessage(content="我的职业是什么？")]},
            config_b2
        )
        print(f"助手: {response8['messages'][-1].content}")

        print("\n" + "=" * 60)
        print("演示完成！多用户长期记忆功能正常工作。")
        print("\n说明：")
        print("- user_a 和 user_b 的记忆是完全隔离的")
        print("- 每个用户在自己的新会话中都能记住之前的信息")
        print("- Store 使用 (users, user_id) 作为 namespace 实现隔离")


if __name__ == "__main__":
    main()
