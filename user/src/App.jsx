import { useEffect, useState } from 'react'

const STATUS_MAP = {
  pending: { label: '审批中', className: 'pending' },
  approved: { label: '已退款', className: 'approved' },
  rejected: { label: '已拒绝', className: 'rejected' },
  cancelled: { label: '已取消', className: 'cancelled' },
}

export default function App() {
  const [orderId, setOrderId] = useState('')
  const [amount, setAmount] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [orders, setOrders] = useState([])

  async function loadOrders() {
    try {
      const res = await fetch('/api/orders')
      const data = await res.json()
      const list = data.orders || []
      list.sort((a, b) => String(a.order_id).localeCompare(String(b.order_id)))
      setOrders(list)
    } catch (err) {
      // 静默失败，等下一轮
    }
  }

  useEffect(() => {
    loadOrders()
    const timer = setInterval(loadOrders, 2500)
    return () => clearInterval(timer)
  }, [])

  async function handleSubmit(e) {
    e.preventDefault()
    if (!orderId.trim()) return
    setLoading(true)
    setMessage('')
    try {
      const res = await fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order_id: orderId.trim(),
          amount: amount.trim() === '' ? 0 : Number(amount),
        }),
      })
      const data = await res.json()
      if (!res.ok) {
        setMessage('提交失败：' + (typeof data.detail === 'string' ? data.detail : res.status))
      } else if (data.status === 'approved') {
        setMessage(`订单 #${orderId.trim()} 已退款，不能重复提交`)
      } else if (data.status === 'pending') {
        setMessage(`订单 #${orderId.trim()} 已提交，进入审批队列`)
        setOrderId('')
        setAmount('')
      } else {
        setMessage(`订单 #${orderId.trim()} 已重新发起申请`)
      }
    } catch (err) {
      setMessage('请求失败：' + err.message)
    } finally {
      setLoading(false)
      loadOrders()
    }
  }

  async function reapply(o) {
    setMessage('')
    try {
      const res = await fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_id: o.order_id, amount: o.amount ?? 0 }),
      })
      if (res.ok) {
        setMessage(`订单 #${o.order_id} 已重新发起申请`)
      } else {
        const data = await res.json()
        setMessage('重新发起失败：' + (typeof data.detail === 'string' ? data.detail : res.status))
      }
    } catch (err) {
      setMessage('请求失败：' + err.message)
    } finally {
      loadOrders()
    }
  }

  async function cancelOrder(o) {
    setMessage('')
    try {
      const res = await fetch(`/api/orders/${encodeURIComponent(o.thread_id)}/cancel`, { method: 'POST' })
      if (res.ok) {
        setMessage(`订单 #${o.order_id} 已取消`)
      } else {
        const data = await res.json()
        setMessage('取消失败：' + (typeof data.detail === 'string' ? data.detail : res.status))
      }
    } catch (err) {
      setMessage('请求失败：' + err.message)
    } finally {
      loadOrders()
    }
  }

  async function removeOrder(o) {
    setMessage('')
    try {
      const res = await fetch(`/api/orders/${encodeURIComponent(o.thread_id)}`, { method: 'DELETE' })
      if (res.ok) {
        setMessage(`订单 #${o.order_id} 已删除`)
      } else {
        const data = await res.json()
        setMessage('删除失败：' + (typeof data.detail === 'string' ? data.detail : res.status))
      }
    } catch (err) {
      setMessage('请求失败：' + err.message)
    } finally {
      loadOrders()
    }
  }

  return (
    <div className="layout">
      {/* 左侧：提交申请 */}
      <div className="panel">
        <h1>创建退款订单</h1>
        <p className="sub">提交后订单进入人工审批队列</p>

        <form onSubmit={handleSubmit}>
          <label htmlFor="order_id">订单号</label>
          <input
            id="order_id"
            value={orderId}
            onChange={(e) => setOrderId(e.target.value)}
            placeholder="例如 SO100"
            required
          />

          <label htmlFor="amount">退款金额（选填，默认 199）</label>
          <input
            id="amount"
            type="number"
            min="0"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="199"
          />

          <button type="submit" disabled={loading}>
            {loading ? '提交中...' : '提交审批'}
          </button>
        </form>

        {message && <div className="message">{message}</div>}

        <div className="nav">
          <a href="http://localhost:5174" target="_blank" rel="noreferrer">
            去审批中心 →
          </a>
        </div>
      </div>

      {/* 右侧：申请状态 */}
      <div className="panel">
        <h1>申请状态</h1>
        <p className="sub">每 2.5 秒自动刷新</p>

        {orders.length === 0 ? (
          <div className="empty">暂无申请记录</div>
        ) : (
          <div className="order-list">
            {orders.map((o) => {
              const s = STATUS_MAP[o.status] || STATUS_MAP.pending
              return (
                <div className="order-card" key={o.thread_id}>
                  <div className="row">
                    <span className="oid"># {o.order_id}</span>
                    <span className={`badge ${s.className}`}>{s.label}</span>
                  </div>
                  <div className="meta">退款金额 ¥{o.amount ?? '—'}</div>
                  <div className="actions">
                    {o.status === 'pending' && (
                      <button className="cancel" onClick={() => cancelOrder(o)}>
                        取消
                      </button>
                    )}
                    {o.status === 'cancelled' && (
                      <button className="delete" onClick={() => removeOrder(o)}>
                        删除
                      </button>
                    )}
                    {o.status === 'rejected' && (
                      <button className="reapply" onClick={() => reapply(o)}>
                        重新发起申请
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
