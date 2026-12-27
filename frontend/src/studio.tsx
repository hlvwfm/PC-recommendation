import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { useQuery, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ArrowRight, ArrowUpRight, Boxes, Check, ChevronDown, CircleAlert, Cpu, Fan,
  Gamepad2, Gpu, HardDrive, MemoryStick, CircuitBoard, Zap, PcCase, Wallet, Gauge,
  Scale, Copy, ShoppingBag, type LucideIcon } from 'lucide-react'
import type { Proposed, BuildItem } from './types'
import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource/be-vietnam-pro/800.css'
import './studio.css'

const groups: Record<string, [string, LucideIcon]> = {
  gpu: ['Card đồ họa', Gpu], cpu: ['Bộ xử lý', Cpu], mainboard: ['Bo mạch chủ', CircuitBoard],
  ram: ['Bộ nhớ', MemoryStick], ssd: ['Ổ cứng', HardDrive], psu: ['Nguồn', Zap],
  case: ['Vỏ máy', PcCase], cooler: ['Tản nhiệt', Fan]
}
const tiers: Record<string, [string, LucideIcon]> = {
  'Tối ưu chi phí': ['Tiết kiệm', Wallet],
  'Cân bằng': ['Cân bằng', Scale],
  'Ưu tiên hiệu năng': ['Hiệu năng', Gauge]
}
const uses = ['Gaming AAA', 'Gaming eSports', 'Thiết kế đồ họa', 'Dựng phim', 'Lập trình', 'Văn phòng']
const money = (v: number) => v.toLocaleString('vi-VN') + ' ₫'
const issues = (b: Proposed) => b.checks.filter(c => c.status !== 'compatible')
const client = new QueryClient()
type Request = {budget: number, use_case: string}

async function recommend(input: Request, signal: AbortSignal): Promise<Proposed[]> {
  const response = await fetch('/api/v1/recommendations', {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(input), signal
  })
  if (!response.ok) throw Error('API')
  const data: {builds: Proposed[]} = await response.json()
  return data.builds.filter(b => b.known_total && b.total <= input.budget && !b.missing.length && b.status !== 'incompatible')
}

function Part({part}: {part: BuildItem}) {
  const [label, Icon] = groups[part.category]
  return <details className="part">
    <summary>
      <Icon/>
      <div><small>{label}{part.quantity > 1 && ' × ' + part.quantity}</small>
        <strong>{part.name}</strong></div>
      <b>{money(part.price! * part.quantity)}</b><ChevronDown size={16}/>
    </summary>
    <div className="offers">
      <p>{part.name}</p>
      {part.offers.map(o => <div className="offer" key={o.id}>
        <div>{o.retailer_label} {o.id === part.offer?.id && <b>· Đã chọn</b>}
          <small>{o.stock === 'in' ? 'Có hàng' : o.stock === 'out' ? 'Hết hàng' : 'Chưa rõ tồn kho'}
            {' · '}{o.observed_at ? new Date(o.observed_at).toLocaleDateString('vi-VN') : 'Thiếu ngày ghi nhận'}</small>
        </div>
        <a href={o.url} target="_blank" rel="noreferrer">{o.price ? money(o.price) : 'Xem giá'} <ArrowUpRight size={15}/></a>
      </div>)}
    </div>
  </details>
}

function Checklist({build, input}: {build: Proposed, input: Request}) {
  const [copy, setCopy] = useState('Sao chép danh sách')
  const [manual, setManual] = useState(false)
  const warnings = issues(build)
  const uncertain = build.items.filter(i => i.offer?.stock !== 'in')
  const list = [
    input.use_case + ' · ' + build.title + ' · Giá demo',
    ...build.items.map(i => i.quantity + ' × ' + i.name + ' — ' + money(i.price! * i.quantity) +
      ' · ' + i.offer?.retailer_label + (i.offer?.stock === 'in' ? '' : ' (kiểm tra tồn kho)') + ' ' + i.offer?.url),
    'Tổng dự kiến ' + money(build.total),
    ...warnings.map(c => c.label + ' — ' + c.message)
  ].join('\n')
  async function copyList() {
    try {
      await navigator.clipboard.writeText(list)
      setCopy('Đã sao chép')
    } catch {
      setManual(true)
    }
  }
  return <aside>
    <h3>Chi phí dự kiến</h3>
    <div className="amount">{money(build.total)}</div>
    <progress value={build.total} max={input.budget}/>
    <p>Còn dư <b>{money(input.budget - build.total)}</b></p>
    <div className="checks">
      <h3>{warnings.length ? <CircleAlert color="#b96a13"/> : <Check/>}
        {warnings.length ? warnings.length + ' điểm cần kiểm tra' : 'Đã qua các kiểm tra'}</h3>
      {warnings.map((c,i) => <details key={i}>
        <summary>{c.label}<ChevronDown size={16}/></summary>
        <p>{c.message}</p>
      </details>)}
      {uncertain.length > 0 && <p>Hỏi lại cửa hàng về tồn kho của {uncertain.length} linh kiện.</p>}
    </div>
    <button className="copy" onClick={copyList}><Copy size={17}/>{copy}</button>
    {manual && <textarea aria-label="Sao chép thủ công" readOnly onFocus={e=>e.target.select()} value={list}/>}
  </aside>
}

function Results({input, builds}: {input: Request, builds: Proposed[]}) {
  const [choice, choose] = useState('Cân bằng')
  const current = builds.find(b => b.title === choice) ?? builds[0]
  if (!current) return <p>Chưa có cấu hình đầy đủ trong mức giá này. Hãy thử tăng ngân sách hoặc đổi nhu cầu.</p>
  const baseline = builds.reduce((a,b) => a.total <= b.total ? a : b)
  const cheapest = baseline.total
  const changes = current.items.flatMap(item => {
    const old = baseline.items.find(i => i.category === item.category)
    if (!old || (old.id === item.id && old.quantity === item.quantity)) return []
    return [{item, old, delta:item.price! * item.quantity - old.price! * old.quantity}]
  }).sort((a,b) => Math.abs(b.delta) - Math.abs(a.delta))
  return <>
    <div className="heading"><h2>Cấu hình đề xuất</h2><small>{input.use_case} · {money(input.budget)}</small></div>
    <div className="tiers">
      {builds.map(b => {
        const [name, Icon] = tiers[b.title]
        return <button key={name} aria-pressed={b===current} onClick={()=>choose(b.title)}>
          <span className="icon"><Icon/></span>
          <span>{name}<strong>{money(b.total)}</strong></span>
          <span className="radio">{b===current && <Check size={14}/>}</span>
        </button>
      })}
    </div>
    <div className="workspace">
      <section>
        <div className="sectionHead"><h3><ShoppingBag/>{current.items.length} linh kiện</h3>
          <small>{current.total === cheapest ? 'Giá thấp nhất trong nhóm' : '+' + money(current.total-cheapest) + ' so với mức thấp nhất'}</small>
        </div>
        {changes.length > 0 && <details className="compare">
          <summary>So với {tiers[baseline.title][0]} · {changes.length} linh kiện thay đổi<ChevronDown size={16}/></summary>
          {changes.map(({item,old,delta}) => <div key={item.id}>
            <b>{groups[item.category][0]} · {delta > 0 && '+'}{money(delta)}</b>
            <small>{old.quantity} × {old.name}</small>
            <p>→ {item.quantity} × {item.name}</p>
          </div>)}
        </details>}
        {Object.keys(groups).map(key => {
          const part = current.items.find(i => i.category === key)
          return part && <Part key={part.id} part={part}/>
        })}
      </section>
      <Checklist key={current.title} build={current} input={input}/>
    </div>
  </>
}

function Studio() {
  const [input, setInput] = useState<Request>({budget:20000000, use_case:uses[0]})
  const result = useQuery({
    queryKey: ['builds', input], queryFn: ({signal})=>recommend(input, signal),
    retry:false, staleTime:300000, refetchOnWindowFocus:false
  })
  return <>
    <header><nav>
      <strong><Boxes/>PC Insight</strong>
      <span>Giá demo</span>
      <a href="/linh-kien">Danh mục linh kiện <ArrowUpRight size={16}/></a>
    </nav></header>
    <main>
      <div className="hero">
        <h1>Chọn PC vừa túi tiền.</h1>
        <p>So sánh cấu hình, kiểm tra tương thích và xem giá từng linh kiện.</p>
        <form onSubmit={e=>{
          e.preventDefault()
          const fields = new FormData(e.currentTarget)
          setInput({budget:Number(fields.get('budget'))*1000000, use_case:String(fields.get('use'))})
        }}>
          <label>Ngân sách (triệu đồng)
            <span><Wallet/><input required name="budget" type="number" min="1" max="2000" step="0.1" defaultValue="20"/></span>
          </label>
          <label>Nhu cầu chính
            <span><Gamepad2/><select name="use">{uses.map(u=><option key={u}>{u}</option>)}</select><ChevronDown/></span>
          </label>
          <button className="go">Tìm cấu hình <ArrowRight size={18}/></button>
        </form>
      </div>
      <div aria-live="polite">
        {result.isPending ? <p role="status">Đang tính cấu hình trong ngân sách…</p> :
          result.isError ? <p>Chưa lấy được cấu hình. <button onClick={()=>result.refetch()}>Thử lại</button></p> :
          <Results key={JSON.stringify(input)} input={input} builds={result.data}/>}
      </div>
    </main>
  </>
}
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><Studio/></QueryClientProvider>)
