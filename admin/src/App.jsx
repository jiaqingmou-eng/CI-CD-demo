import { useEffect, useState } from 'react'

export default function App() {
  const [orders, setOrders] = useState([])
  const [toast, setToast] = useState('')

  async function load() {
    try {
      const res = await fetch('/api/orders')
      const data = await res.json()
      setOrders((data.orders || []).filter((o) => o.status === 'pending'))
    } catch (err) {
      // 静默失败，等待下次轮询
    }
  }

  async function decide(threadId, decision) {
    try {
      const res = await fetch(`/api/orders/${encodeURIComponent(threadId)}/resume`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision }),
      })
      if (res.ok) {
        setToast(decision === 'approved' ? '已同意退款 ✓' : '已拒绝退款 ✓')
      } else {
        const data = await res.json()
        setToast('操作失败：' + (data.detail || res.status))
      }
    } catch (err) {
      setToast('请求失败：' + err.message)
    } finally {
      load()
    }
  }

  useEffect(() => {
    load()
    const timer = setInterval(load, 3000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(''), 1800)
    return () => clearTimeout(timer)
  }, [toast])

  return (
    <div className="wrap">
      <div className="top">
        <h1>退款审批中心</h1>
        <a href="http://localhost:5173" target="_blank" rel="noreferrer">
          ← 返回创建订单
        </a>
      </div>

      <div className="toolbar">
        <button className="refresh" onClick={load}>刷新</button>
        <span className="hint">每 3 秒自动刷新</span>
      </div>

      {orders.length === 0 ? (
        <div className="empty">暂无待审批订单</div>
      ) : (
        orders.map((o) => (
          <div className="card" key={o.thread_id}>
            <div className="row">
              <span className="oid"># {o.order_id}</span>
              <span className="amount">
                金额 <b>¥{o.amount ?? '—'}</b>
              </span>
            </div>
            <div className="question">{o.question || '是否退款？'}</div>
            <div className="actions">
              <button className="approve" onClick={() => decide(o.thread_id, 'approved')}>
                同意退款
              </button>
              <button className="reject" onClick={() => decide(o.thread_id, 'rejected')}>
                拒绝退款
              </button>
            </div>
          </div>
        ))
      )}

      <div className={`toast ${toast ? 'show' : ''}`}>{toast}</div>
    </div>
  )
}
