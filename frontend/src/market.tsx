import { useState } from 'react'
import { Link,useNavigate,useParams } from 'react-router-dom'
import { useMutation,useQueryClient } from '@tanstack/react-query'
import { Bell, ChevronRight, ExternalLink, GitCompareArrows, Plus, Store, TrendingDown, TrendingUp } from 'lucide-react'
import { api,params,send,useDebounced,useGet } from './api'
import { Button } from './components/ui/button'
import { bundleNote,CategoryIcon,Chart,dateLabel,Empty,Failure,FewPoints,labels,Loading,money,number,PageTitle,Pill,priceLabel,ProductCard,ProductIcon,SearchField,SectionTitle,Select,specLabels,stockLabels,ThirdParty,useWorkspace,valueLabel } from './ui'
import type { Alert,Detail,Forecast,PriceSeries,Product,SearchResult,Summary } from './types'

function Period({value,onChange}:{value:number;onChange:(days:number)=>void}){
  return <div className="segmented" aria-label="Khoảng thời gian">{[7,14,30,90].map(d=><button key={d} aria-pressed={d===value} onClick={()=>onChange(d)}>{d} ngày</button>)}</div>
}

export function ProductPicker({category,onPick,placeholder}:{category:string;onPick:(product:Product)=>void;placeholder?:string}){
  const [q,setQ]=useState('')
  const search=useDebounced(q)
  const result=useGet<SearchResult>('/components?'+params({category,q:search,size:8,sort:search.trim()?'featured':'price_asc'}))
  return <div className="picker"><SearchField value={q} onChange={setQ} placeholder={placeholder||'Tìm tên linh kiện…'}/>
    {result.isError?<Failure error={result.error}/>:result.data?<div className="picker-results">
      {result.data.items.length?result.data.items.map(p=><button key={p.id} onClick={()=>onPick(p)}><CategoryIcon category={p.category} size={19}/><span>{p.name}</span><strong>{priceLabel(p)}</strong><Plus size={17}/></button>):<Empty title="Chưa có kết quả."/>}
    </div>:<Loading/>}
  </div>
}

const methodLabels:Record<string,string>={'Naive':'giữ nguyên giá hiện tại','Moving Average':'trung bình 7 ngày gần nhất','Seasonal Naive':'giá cùng thứ của các tuần trước','Damped Holt':'xu hướng giảm dần'}
function ForecastPanel({data}:{data:Forecast}){
  if(data.status==='insufficient')return <Empty title="Chưa có dự báo.">{data.message}</Empty>
  const shown=data.predictions?.filter(p=>[7,14,30].includes(p.horizon))||[]
  const flat=shown.every(p=>Math.abs(p.change_pct)<.5)
  return <>
    {flat&&<p><strong>Dự báo: giá gần như không đổi.</strong> {data.price_changed===false?'Sản phẩm này giữ nguyên giá trong '+data.sample_days+' ngày có giá gần đây.':'Chưa có dấu hiệu đủ rõ để dự báo tăng hay giảm.'}</p>}
    <div className="forecast-metrics">{shown.map(p=><div key={p.date}><small>Sau {p.horizon} ngày ({dateLabel(p.date)})</small><strong>{money(p.price)}</strong>{p.change_pct===0?<span className="muted">Không đổi</span>:<span className={p.change_pct>0?'red-text':'green-text'}>{p.change_pct>0?'+':''}{p.change_pct}%</span>}
      {p.lower<p.upper&&<small>Từ {money(p.lower)} đến {money(p.upper)}</small>}{p.changed_share!==undefined&&<small>{number(Math.round(p.changed_share*100))}% sản phẩm tương tự đã đổi giá</small>}</div>)}</div>
    <p className="muted">Cách dự báo: {data.model?.split(', ').map(name=>methodLabels[name]||name).join(', ')} · {data.sample_days} ngày có giá · Tính từ giá ngày {dateLabel(data.generated_from)}.</p>
    <p className="muted">Khoảng giá và tỷ lệ đổi giá lấy từ việc thử lại trên các ngày trước. Giá thực tế có thể khác.</p>
  </>
}

export function ProductPage(){
  const {id}=useParams()
  const {put,toggle,compared,session,toast}=useWorkspace()
  const navigate=useNavigate()
  const client=useQueryClient()
  const [days,setDays]=useState(30)
  const [mode,setMode]=useState('')
  const [target,setTarget]=useState('')
  const [store,setStore]=useState('')
  const data=useGet<Detail>('/components/'+id)
  const settings=useGet<Summary>('/analytics/summary')
  const history=useGet<PriceSeries>('/prices/'+id+'/history?'+params({days,mode}))
  const forecast=useGet<Forecast>('/forecasts/'+id)
  const estimate=useGet<{status:string;estimated_price?:number;model?:string;test_mdape?:number|null}>('/components/'+id+'/estimate')
  const similar=useGet<SearchResult>('/components?'+params({category:data.data?.category,size:5}),Boolean(data.data))
  const watch=useMutation({mutationFn:()=>api('/watchlists/'+id,{method:'PUT'},true),onSuccess:()=>{client.invalidateQueries({queryKey:['/watchlists']});toast('Đã theo dõi linh kiện')}})
  const alert=useMutation({mutationFn:()=>api<Alert>('/alerts',send('POST',{component_id:Number(id),target:Number(target),retailer:store||null}),true),onSuccess:()=>{client.invalidateQueries({queryKey:['/alerts']});setTarget('');toast('Đã tạo cảnh báo giá')}})
  if(data.isError)return <Failure error={data.error}/>
  if(!data.data)return <Loading/>
  const p=data.data
  const selectedMode=mode||settings.data?.mode
  const isCompared=compared.some(item=>item.id===p.id)
  const priceStats=[
    ['Trung bình',p.retailer_count>1?p.average_price:null],
    ['Cao nhất',p.retailer_count>1?p.maximum_price:null],
    [settings.data?.mode==='live'?'Thấp nhất lịch sử, gồm dữ liệu bên thứ ba':'Thấp nhất lịch sử',p.historical_min_price!==p.min_price?p.historical_min_price:null],
  ] as const
  const priceObserved=p.offers.flatMap(offer=>offer.price!==null&&offer.price===p.min_price&&offer.observed_at?[offer.observed_at]:[]).sort().at(-1)
  return <>
    <nav className="product-breadcrumb" aria-label="Đường dẫn linh kiện">
      <Link to="/linh-kien">Linh kiện</Link><ChevronRight size={15} aria-hidden="true"/>
      <Link to={'/linh-kien?category='+p.category}>{labels[p.category]}</Link>
    </nav>
    <header className="product-masthead panel">
      <div className="product-masthead-media" aria-hidden="true"><ProductIcon product={p}/><span>{labels[p.category]}</span></div>
      <div className="product-masthead-info">
        {(p.brand||p.model)&&<div className="product-identifiers">{p.brand&&<strong>{p.brand}</strong>}{p.model&&<span>{p.model}</span>}</div>}
        <h1>{p.name}</h1>
        <div className="action-row">
          <Button variant="primary" onClick={()=>put(p)}><Plus size={17}/> Thêm vào cấu hình</Button>
          <Button aria-pressed={isCompared} onClick={()=>toggle(p)}><GitCompareArrows size={17}/>{isCompared?'Bỏ so sánh':'So sánh'}</Button>
          <Button onClick={()=>session?watch.mutate():navigate('/tai-khoan')}><Bell size={17}/> Theo dõi giá</Button>
        </div>
        {watch.isError&&<Failure error={watch.error}/>}
      </div>
      <aside className="product-market-summary" aria-label="Tóm tắt giá">
        <h2>Giá thấp nhất</h2><strong className="product-market-price">{priceLabel(p)}</strong>
        {p.retailer_count>0&&<a href="#gia-cua-hang" className="product-store-count"><Store size={16} aria-hidden="true"/> Xem {number(p.retailer_count)} cửa hàng có giá</a>}
        {priceObserved&&<p className="product-price-observed">Ghi nhận ngày <time dateTime={priceObserved}>{dateLabel(priceObserved)}</time></p>}
        {priceStats.some(([,value])=>value!=null)&&<dl>{priceStats.map(([label,value])=>value!=null&&<div key={label}><dt>{label}</dt><dd>{money(value)}</dd></div>)}</dl>}
      </aside>
    </header>
    <nav className="product-section-links" aria-label="Nội dung chi tiết">
      <a href="#gia-cua-hang">Giá cửa hàng</a><a href="#lich-su-gia">Lịch sử giá</a><a href="#thong-so">Thông số kỹ thuật</a>
    </nav>
    <section id="gia-cua-hang" className="content-section product-anchor"><SectionTitle title="Giá theo cửa hàng">Giá, tồn kho và thời điểm theo dữ liệu đã ghi nhận.</SectionTitle>
      <div className="table-wrap panel"><table><thead><tr><th>Nhà bán lẻ</th><th>Giá bán (₫)</th><th>Giá niêm yết</th><th>Tồn kho</th><th>Quan sát</th><th>Nguồn</th></tr></thead><tbody>{p.offers.map(o=><tr key={o.id}><td>{o.retailer_label}</td><td><strong>{money(o.price)}</strong></td><td>{o.list_price===null?'Không ghi':money(o.list_price)}</td><td><Pill tone={o.stock==='in'?'green':o.stock==='out'?'red':'neutral'}>{stockLabels[o.stock]}</Pill></td><td>{dateLabel(o.observed_at)}</td><td><a href={o.url} target="_blank" rel="noopener noreferrer">Xem nguồn <ExternalLink size={14}/></a></td></tr>)}</tbody></table></div>
      {p.offers.some(o=>o.whole_pc_only&&o.price!==null)&&<p className="muted">{p.offers.filter(o=>o.whole_pc_only).map(o=>o.retailer_label).join(', ')}: {bundleNote}</p>}
    </section>
    <div className="split-layout content-section">
      <section id="lich-su-gia" className="panel price-panel product-anchor"><div className="panel-heading"><div><h2>Lịch sử giá</h2>{history.data?.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}</div><Period value={days} onChange={setDays}/></div>
        {settings.data?.mode==='demo'&&<div className="history-select"><Select aria-label="Nguồn lịch sử giá" value={selectedMode||'demo'} onChange={e=>setMode(e.target.value)}><option value="demo">Lịch sử mô phỏng</option><option value="live">Dữ liệu quan sát từ nhà bán lẻ</option></Select></div>}
        {history.isError?<Failure error={history.error}/>:history.data?<Chart points={history.data.points} forecast={selectedMode===settings.data?.mode?forecast.data?.predictions:[]} synthetic={history.data.is_synthetic}/>:<Loading/>}
      </section>
      <section className="panel price-panel"><h2>Dự báo giá</h2>{forecast.data?.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}{forecast.isError?<Failure error={forecast.error}/>:forecast.data?<ForecastPanel data={forecast.data}/>:<Loading/>}</section>
    </div>
    {estimate.data?.status==='available'&&<section className="panel price-panel content-section"><h2>Ước lượng theo thông số</h2>
      <p>{p.min_price!==null&&<>Giá thấp nhất tại cửa hàng: <strong>{money(p.min_price)}</strong>. </>}Ước lượng tham khảo từ thông số: <strong>{money(estimate.data.estimated_price)}</strong>.{estimate.data.test_mdape!=null&&<> Một nửa số sản phẩm kiểm thử lệch không quá khoảng {number(Math.round(estimate.data.test_mdape))}%.</>} Không dùng thay giá bán.</p></section>}
    <div className="split-layout content-section">
      <section id="thong-so" className="panel price-panel product-anchor"><h2>Thông số kỹ thuật</h2>{Object.keys(p.specs).length?<dl className="specs-list">{Object.entries(p.specs).map(([key,v])=><div key={key}><dt>{specLabels[key]||key}</dt><dd>{valueLabel(v)}</dd></div>)}</dl>:<Empty title="Nguồn chưa cung cấp thông số."/>}</section>
      <section className="panel price-panel"><h2>Cảnh báo giá</h2><p className="muted">Nhận thông báo khi lần kiểm tra giá tiếp theo đạt ngưỡng.</p>{session?<form className="stack" onSubmit={e=>{e.preventDefault();alert.mutate()}}>
        <label>Giá mục tiêu (₫)<input type="number" min="1000" required value={target} onChange={e=>setTarget(e.target.value)}/></label><label>Cửa hàng<Select value={store} onChange={e=>setStore(e.target.value)}><option value="">Tất cả cửa hàng</option>{[...new Map(p.offers.map(o=>[o.retailer,o])).values()].map(o=><option value={o.retailer} key={o.retailer}>{o.retailer_label}</option>)}</Select></label><Button type="submit" variant="primary" disabled={alert.isPending}><Bell size={17}/> Tạo cảnh báo</Button>{alert.isError&&<Failure error={alert.error}/>}</form>:<Button asChild><Link to="/tai-khoan">Đăng nhập để tạo cảnh báo</Link></Button>}</section>
    </div>
    {similar.data&&<section className="content-section"><SectionTitle title="Linh kiện cùng danh mục"/><div className="product-grid">{similar.data.items.filter(item=>item.id!==p.id).slice(0,4).map(item=><ProductCard key={item.id} item={item}/>)}</div></section>}
  </>
}

type Change={id:number;name:string;price:number;change_pct:number;since:string}
export function PricingPage(){
  const [days,setDays]=useState(30)
  const [category,setCategory]=useState('')
  const query=useGet<PriceSeries>('/analytics/trend?'+params({days,category}))
  const summary=useGet<Summary>('/analytics/summary')
  const changes=useGet<{rising:Change[];falling:Change[];is_synthetic:boolean}>('/analytics/movers?days='+days)
  return <>
    <PageTitle title="Theo dõi giá" action={summary.data?.has_forecasts&&<Button asChild><Link to="/du-bao-gia">Dự báo giá linh kiện</Link></Button>}>Xem biến động theo thời gian và tìm linh kiện có thay đổi giá trong kỳ.</PageTitle>
    <section className="panel price-panel"><div className="panel-heading"><div><h2>Xu hướng giá thị trường</h2>{query.data?.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}</div><Period value={days} onChange={setDays}/></div>
      <div className="history-select"><Select aria-label="Danh mục thị trường" value={category} onChange={e=>setCategory(e.target.value)}><option value="">Tất cả danh mục</option>{Object.entries(labels).map(([k,v])=><option value={k} key={k}>{v}</option>)}</Select></div>
      <p className="muted">Giá trung bình của cùng một nhóm sản phẩm. Khi trong kỳ có ít ngày ghi nhận, biểu đồ bắt đầu từ lần ghi nhận gần nhất trước đó.</p>
      {query.isError?<Failure error={query.error}/>:query.data?<><Chart points={query.data.points} synthetic={query.data.is_synthetic}/><FewPoints points={query.data.points}/></>:<Loading/>}</section>
    <div className="split-layout content-section">{(['falling','rising'] as const).map(kind=><section className="panel price-panel" key={kind}>
      <h2 className="icon-heading">{kind==='rising'?<TrendingUp size={21}/>:<TrendingDown size={21}/>} {kind==='rising'?'Giá tăng trong kỳ':'Giá giảm trong kỳ'}</h2>
      {changes.data?.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}
      {changes.isError?<Failure error={changes.error}/>:changes.data?changes.data[kind].length?<div className="market-list">{changes.data[kind].map(c=><Link key={c.id} to={'/linh-kien/'+c.id}><span>{c.name} <small className="muted">so với {dateLabel(c.since)}</small></span><strong>{money(c.price)}</strong><Pill tone={kind==='rising'?'red':'green'}>{c.change_pct>0?'+':''}{c.change_pct}%</Pill></Link>)}{!changes.data.is_synthetic&&<ThirdParty dates={changes.data[kind].map(c=>c.since)}/>}</div>:<Empty title="Chưa ghi nhận biến động trong kỳ."/>:<Loading/>}</section>)}</div>
  </>
}

export function ForecastPage(){
  const [product,setProduct]=useState<Product|null>(null)
  const [category,setCategory]=useState('gpu')
  const history=useGet<PriceSeries>('/prices/'+product?.id+'/history?days=90',Boolean(product))
  const forecast=useGet<Forecast>('/forecasts/'+product?.id,Boolean(product))
  return <><PageTitle title="Dự báo giá linh kiện">Chọn sản phẩm để xem lịch sử giá và mức dự báo sau 7, 14 và 30 ngày.</PageTitle>
    <div className="split-layout">
      <section className="panel price-panel"><h2>Chọn linh kiện</h2><Select aria-label="Danh mục dự báo" value={category} onChange={e=>{setCategory(e.target.value);setProduct(null)}}>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</Select><ProductPicker key={category} category={category} onPick={setProduct}/></section>
      <section className="panel price-panel"><h2>{product?.name||'Lịch sử và dự báo'}</h2>
        {history.isError||forecast.isError?<Failure error={history.error||forecast.error}/>:product?history.data&&forecast.data?<><div className="tag-row">{history.data.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}<Link className="text-button" to={'/linh-kien/'+product.id}>Chi tiết linh kiện</Link></div><Chart points={history.data.points} forecast={forecast.data.predictions} synthetic={history.data.is_synthetic}/><ForecastPanel data={forecast.data}/></>:<Loading/>:<Empty title="Chọn linh kiện để xem dự báo."/>}
      </section>
    </div></>
}
