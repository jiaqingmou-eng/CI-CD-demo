"""共享图定义：State + 节点 + PostgresSaver checkpointer。

被 hitl.py（控制台脚本）和 api.py（HTTP 服务）共同 import，避免图定义重复。
"""

import os
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver  # 持久化，重启进程仍可 resume
from psycopg_pool import ConnectionPool
from langgraph.types import interrupt


class State(TypedDict):
    order_id: str
    amount: int
    decision: str | None   # 人工决策结果
    applied: bool          # 是否真正执行了退款


def load_order(state: State) -> dict:
    """模拟查订单，只跑一次；并重置所有可变字段，避免二次 invoke 残留旧值。"""
    print("[node] load_order 执行")
    return {"amount": 199, "applied": False, "decision": None}


def require_approval(state: State) -> dict:
    """在这里挂起，等待人工审批。"""
    print("[node] require_approval 执行，准备挂起")
    decision = interrupt({
        "question": f"订单 {state['order_id']} 金额 {state['amount']}，是否退款？"
    })
    print("[node] interrupt 返回：", decision)
    return {"decision": decision}


def apply_refund(state: State) -> dict:
    """根据人工决策决定是否执行（幂等点）。"""
    print("[node] apply_refund 执行，decision =", state["decision"])
    return {"applied": state["decision"] == "approved"}


builder = StateGraph(State)
builder.add_node("load_order", load_order)
builder.add_node("require_approval", require_approval)
builder.add_node("apply_refund", apply_refund)
builder.add_edge(START, "load_order")
builder.add_edge("load_order", "require_approval")
builder.add_edge("require_approval", "apply_refund")
builder.add_edge("apply_refund", END)


# checkpointer：PostgresSaver 把每个 checkpoint 落库，进程退出后仍可 resume。
DB_URI = os.environ.get(
    "POSTGRES_URI",
    "postgresql://bienian:bienian@localhost:5433/langgraph_demo",
)
pool = ConnectionPool(
    conninfo=DB_URI,
    max_size=20,
    kwargs={"autocommit": True, "prepare_threshold": 0},
)
checkpointer = PostgresSaver(pool)
checkpointer.setup()  # 幂等建表：checkpoints / checkpoint_blobs / checkpoint_writes

graph = builder.compile(checkpointer=checkpointer)


def make_config(thread_id: str) -> dict:
    """thread_id 是 checkpoint 的定位主键，业务上用订单号/会话号。"""
    return {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}


def list_thread_ids() -> list[str]:
    """从 checkpoints 表列出所有 thread_id（审批页据此拉取待办）。"""
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT thread_id FROM checkpoints")
            return [row[0] for row in cur.fetchall()]
