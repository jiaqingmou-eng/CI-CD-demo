"""LangGraph 原生 checkpoint 演示：HITL 挂起 -> 断点恢复 -> 时间旅行。

图定义在 graph.py，本脚本只是控制台一次性跑完整个流程。
运行：.venv/Scripts/python.exe src/hitl.py
"""

from langgraph.types import Command

from graph import graph, make_config

# thread_id 是 checkpoint 定位主键，业务上就是订单号
config = make_config("order-SO001")


# ── 1. 第一次运行：停在 interrupt ────────────────────
print("=" * 60)
print("第一次 invoke（会挂在 interrupt）")
result = graph.invoke({"order_id": "SO001", "amount": 0}, config)
print("挂起后 state：", {k: v for k, v in result.items() if k != "__interrupt__"})

snap = graph.get_state(config)
print("next（待恢复节点）：", snap.next)

# ── 2. 断点恢复：人工点"批准" ────────────────────────
print("\n" + "=" * 60)
print("恢复（resume='approved'）")
result2 = graph.invoke(Command(resume="approved"), config)
print("恢复后 state：", {k: v for k, v in result2.items() if k != "__interrupt__"})

# ── 3. 时间旅行：查看历史 ───────────────────────────
print("\n" + "=" * 60)
print("历史 checkpoint（每执行一步自动落一个快照）")
history = list(graph.get_state_history(config))
for s in history:
    cid = s.config["configurable"]["checkpoint_id"]
    print(f"  checkpoint_id={cid}  next={s.next}  values={dict(s.values)}")

# ── 4. 时间旅行：回到挂起决策点，分叉改成"拒绝" ──────
print("\n" + "=" * 60)
print("时间旅行：回到挂起决策点，改写决策为 rejected，重跑")
rewind = None
for s in history:
    if s.next == ("require_approval",):   # 找到"还没做决策"的历史快照
        rewind = s
        break

fork_config = graph.update_state(
    {
        "configurable": {
            "thread_id": "order-SO001",
            "checkpoint_ns": "",
            "checkpoint_id": rewind.config["configurable"]["checkpoint_id"],
        }
    },
    {"decision": "rejected"},            # 改写：把人工决策改成拒绝
    # as_node="require_approval",
)
result3 = graph.invoke(None, fork_config)
print("分叉重跑（拒绝）：", {k: v for k, v in result3.items() if k != "__interrupt__"})

print("\n" + "=" * 60)
print("分叉后完整历史（可见 approved 与 rejected 两条分支）")
for s in graph.get_state_history(config):
    cid = s.config["configurable"]["checkpoint_id"]
    print(f"  checkpoint_id={cid}  next={s.next}  values={dict(s.values)}")
