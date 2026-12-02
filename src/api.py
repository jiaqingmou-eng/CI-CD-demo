"""退款审批 API（挂载为 /api 前缀）。

图定义在 graph.py，本文件只负责 HTTP 接口层。
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from langgraph.types import Command

from graph import graph, make_config, list_thread_ids


router = APIRouter(prefix="/api", tags=["orders"])


def _clean(values: dict) -> dict:
    """去掉 langgraph 内部字段，只返回业务 state。"""
    return {k: v for k, v in values.items() if not k.startswith("__")}


def _status(snap) -> str:
    """根据决策结果计算订单状态：pending / approved / rejected / cancelled。"""
    decision = (snap.values or {}).get("decision")
    if decision == "approved":
        return "approved"
    if decision == "rejected":
        return "rejected"
    if decision == "cancelled":
        return "cancelled"
    return "pending"


def _snapshot(thread_id: str) -> dict:
    snap = graph.get_state(make_config(thread_id))
    return {
        "thread_id": thread_id,
        "status": _status(snap),
        "next": list(snap.next),                                   # 待执行/待恢复的节点
        "interrupts": [i.value for i in snap.interrupts],           # 挂起时的人工问题
        "state": _clean(snap.values),
    }


class OrderIn(BaseModel):
    order_id: str          # 直接当 thread_id 用
    amount: int = 0


class ResumeIn(BaseModel):
    decision: str          # "approved" | "rejected"


class ForkIn(BaseModel):
    checkpoint_id: str     # 历史快照 ID，来自 /history
    decision: str


@router.get("/orders")
def list_orders():
    """列出所有订单及审批状态（审批中 / 已退款 / 已拒绝）。"""
    orders = []
    for tid in list_thread_ids():
        snap = graph.get_state(make_config(tid))
        if not snap.values:
            continue
        vals = _clean(snap.values)
        orders.append({
            "thread_id": tid,
            "order_id": vals.get("order_id", tid),
            "amount": vals.get("amount"),
            "status": _status(snap),
            "question": snap.interrupts[0].value.get("question") if snap.interrupts else None,
            "state": vals,
        })
    return {"orders": orders}


@router.post("/orders")
def create_order(body: OrderIn):
    """创建订单（幂等 + 支持重新发起）：
    - 新订单：跑图，挂起到 interrupt
    - 已拒绝：重新发起，重跑图（load_order 会重置 decision=None）
    - 审批中 / 已退款：幂等，直接返回当前状态，不再重复跑图
    """
    config = make_config(body.order_id)
    snap = graph.get_state(config)
    if snap.values:
        if _status(snap) == "rejected":
            graph.invoke({"order_id": body.order_id, "amount": body.amount}, config)
            return _snapshot(body.order_id)
        return _snapshot(body.order_id)
    graph.invoke({"order_id": body.order_id, "amount": body.amount}, config)
    return _snapshot(body.order_id)


@router.post("/orders/{thread_id}/resume")
def resume_order(thread_id: str, body: ResumeIn):
    """断点恢复：把人工决策 resume 回挂起处，继续往下跑。"""
    config = make_config(thread_id)
    if _status(graph.get_state(config)) != "pending":
        raise HTTPException(400, "只有审批中的订单才能审批")
    graph.invoke(Command(resume=body.decision), config)
    return _snapshot(thread_id)


@router.post("/orders/{thread_id}/cancel")
def cancel_order(thread_id: str):
    """取消审批中的订单：写入 decision=cancelled，使其不再是待审批。"""
    config = make_config(thread_id)
    snap = graph.get_state(config)
    if not snap.values:
        raise HTTPException(404, "thread 不存在")
    if _status(snap) != "pending":
        raise HTTPException(400, "只有审批中的订单才能取消")
    graph.update_state(config, {"decision": "cancelled"})
    return _snapshot(thread_id)


@router.get("/orders/{thread_id}")
def get_order(thread_id: str):
    snap = graph.get_state(make_config(thread_id))
    if not snap.values and not snap.next:
        raise HTTPException(404, "thread 不存在")
    return _snapshot(thread_id)


@router.delete("/orders/{thread_id}")
def delete_order(thread_id: str):
    """删除该订单的全部 checkpoint（checkpoints / blobs / writes 三张表一起清）。"""
    snap = graph.get_state(make_config(thread_id))
    if not snap.values and not snap.next:
        raise HTTPException(404, "thread 不存在")
    graph.checkpointer.delete_thread(thread_id)
    return {"thread_id": thread_id, "deleted": True}


@router.get("/orders/{thread_id}/history")
def get_history(thread_id: str):
    """列出该 thread 的所有历史 checkpoint（从数据库读，按时间倒序）。"""
    rows = []
    for s in graph.get_state_history(make_config(thread_id)):
        rows.append({
            "checkpoint_id": s.config["configurable"]["checkpoint_id"],
            "next": list(s.next),
            "values": _clean(s.values),
        })
    return {"thread_id": thread_id, "history": rows}


@router.post("/orders/{thread_id}/fork")
def fork_order(thread_id: str, body: ForkIn):
    """时间旅行：回到历史某个 checkpoint，改写 state 后从该点重跑出新分支。"""
    fork_config = graph.update_state(
        {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": "",
                "checkpoint_id": body.checkpoint_id,
            }
        },
        {"decision": body.decision},
    )
    graph.invoke(None, fork_config)
    return _snapshot(thread_id)
