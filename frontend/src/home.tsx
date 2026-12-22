import { useState,type ReactNode } from 'react'
import { Activity,Boxes,Cpu,ExternalLink,GitCompareArrows,SlidersHorizontal,Store,Tag,TrendingDown,Wrench } from 'lucide-react'
import { motion,useReducedMotion } from 'motion/react'
import { Link } from 'react-router-dom'
import { params,useGet } from './api'
import { Button } from './components/ui/button'
import { ProductSearch } from './search'
import { CategoryIcon,Chart,dateLabel,dateTimeLabel,Empty,Failure,labels,Loading,money,number,Pill,ProductIcon,SectionTitle,Select,useWorkspace } from './ui'
import type { Category,PriceSeries,SearchResult,Summary } from './types'

const marketGroups=['gpu','cpu','ram','ssd']
const builderGroups=['cpu','mainboard','gpu','ram']

function Reveal({children,className}:{children:ReactNode;className:string}){
  const reduced=useReducedMotion()
  return <motion.section className={className} initial={reduced?false:{opacity:0,y:18}}
    whileInView={{opacity:1,y:0}} viewport={{once:true,amount:.12}} transition={{duration:.46,ease:[.2,.7,.2,1]}}>
    {children}
  </motion.section>
}

function MarketStrip({data}:{data:Summary}){
  const stats=[
    {label:'Linh kiện trong danh mục',value:data.components,icon:Boxes},
    {label:'Nhà bán lẻ có giá',value:data.retailers,icon:Store},
    {label:data.mode==='demo'?'Quan sát giá mô phỏng':'Quan sát giá',value:data.price_records,icon:Activity},
  ]
  return <section className="market-strip" aria-label="Thống kê hệ thống">
    {stats.map(({label,value,icon:Icon})=><div className="strip-stat" key={label}><Icon size={21} strokeWidth={1.55} aria-hidden="true"/><div><strong>{number(value)}</strong><span>{label}</span></div></div>)}
    <div className="strip-stat strip-date"><div><span>Giá ghi nhận đến</span><strong>{dateLabel(data.last_observed)}</strong></div></div>
  </section>
}

type LiveBatch={batch:{id:string;status:string;ended_at:string;snapshots:number}|null;items:{
  component_id:number;name:string;retailer:string;url:string;price:number;observed_at:string
}[]}

function LiveObservations(){
  const result=useGet<LiveBatch>('/analytics/live-batch',true,false,()=>15000)
  if(result.isError)return <Failure error={result.error}/>
  if(!result.data)return <Loading/>
  const {batch,items}=result.data
  return <Reveal className="editor-section live-section">
    <SectionTitle title="Giá vừa ghi nhận" action={batch&&<Pill tone={batch.status==='partial'?'amber':'green'}>
      {batch.status==='partial'?'Batch hoàn tất một phần':'Batch live thành công'}
    </Pill>}>{batch?number(batch.snapshots)+' lượt ghi giá · '+dateTimeLabel(batch.ended_at):'Kết quả sẽ xuất hiện sau batch live đầu tiên.'}</SectionTitle>
    {batch&&<div className="panel live-price-list">
      {items.map(item=><div key={item.url+item.observed_at} className="live-price-row">
        <span className="category-icon"><Tag size={18} aria-hidden="true"/></span>
        <Link className="live-price-title" to={'/linh-kien/'+item.component_id}>{item.name}</Link>
        <strong>{money(item.price)}</strong>
        <a className="live-price-source" href={item.url} target="_blank" rel="noopener noreferrer">{item.retailer}<ExternalLink size={14} aria-hidden="true"/></a>
      </div>)}
    </div>}
  </Reveal>
}

function MarketDesk({live}:{live:boolean}){
  const [days,setDays]=useState(30)
  const [category,setCategory]=useState('')
  const trend=useGet<PriceSeries>('/analytics/trend?'+params({days,category}))
  const discounts=useGet<SearchResult>('/components?sort=discount&category=gpu&min_price=2000000&size=5')
  const points=trend.data?.points??[]
  const first=points[0]?.price
  const last=points.at(-1)?.price
  const change=first&&last!==undefined&&points.length>1?100*(last/first-1):null
  const offers=discounts.data?.items.filter(item=>(item.discount_pct??0)>0).slice(0,4)??[]
  const changeLabel=change===null?'':new Intl.NumberFormat('vi-VN',{style:'percent',maximumFractionDigits:1,signDisplay:'exceptZero'}).format(change/100)

  return <Reveal className="editor-section market-desk">
    <SectionTitle title="Nhịp giá thị trường" action={<Button asChild size="small"><Link to="/theo-doi-gia">Theo dõi giá</Link></Button>}>
      {live?'Tổng hợp các mức giá đã quan sát trong từng nhóm linh kiện.':'Xem mức giá và biến động theo từng nhóm linh kiện.'}
    </SectionTitle>
    <div className="market-layout">
      <section className="panel market-panel" aria-labelledby="home-trend">
        <div className="market-panel-heading">
          <div><h3 id="home-trend">Xu hướng giá</h3><p>Giá trung bình của cùng một nhóm sản phẩm</p></div>
          {trend.data?.is_synthetic&&<Pill tone="amber">Dữ liệu mô phỏng</Pill>}
        </div>
        <div className="market-controls">
          <Select aria-label="Nhóm linh kiện trên biểu đồ" value={category} onChange={event=>setCategory(event.target.value)}>
            <option value="">Tất cả nhóm</option>{marketGroups.map(group=><option value={group} key={group}>{labels[group]}</option>)}
          </Select>
          <div className="segmented" aria-label="Khoảng thời gian">{[7,14,30,90].map(period=><button type="button" key={period} aria-pressed={days===period} onClick={()=>setDays(period)}>{period} ngày</button>)}</div>
        </div>
        {last!==undefined&&<div className="market-reading"><strong>{money(last)}</strong>{change!==null&&<>
          <Pill tone={Math.abs(change)<.05?'neutral':change<0?'green':'red'}>{changeLabel}</Pill><span>so với {dateLabel(points[0].date)}</span>
        </>}{live&&points.length===1&&<span>Mới có một ngày quan sát trong kỳ</span>}</div>}
        <div className="market-chart">
          {trend.isError?<Failure error={trend.error}/>:trend.data?<Chart key={category+'/'+days} points={points} label="Giá danh mục trung bình"/>:<Loading/>}
        </div>
      </section>
      <section className="panel deal-panel" aria-labelledby="home-deals">
        <div className="market-panel-heading"><div><h3 id="home-deals">Card đồ họa giảm giá</h3><p>So với giá niêm yết đã ghi nhận</p></div><TrendingDown size={22} aria-hidden="true"/></div>
        {discounts.isError?<Failure error={discounts.error}/>:discounts.data?offers.length?<div className="deal-list">
          {offers.map(product=><Link key={product.id} className="deal-row" to={'/linh-kien/'+product.id}>
            <ProductIcon product={product}/><span className="deal-info"><span title={product.name}>{product.name.replace(/^(?:card màn hình|card đồ họa|vga|gpu)\s+/i,'')}</span><strong>{money(product.min_price)}</strong></span>
            <Pill tone="green">−{new Intl.NumberFormat('vi-VN',{maximumFractionDigits:1}).format(product.discount_pct??0)}%</Pill>
          </Link>)}
        </div>:<Empty title="Chưa ghi nhận mức giảm phù hợp."/>:<Loading/>}
        <Link className="section-link" to="/linh-kien?category=gpu&sort=discount">Xem các mức giảm giá</Link>
      </section>
    </div>
  </Reveal>
}

function CategoryDirectory({categories}:{categories:Category[]}){
  const gpu=categories.find(category=>category.code==='gpu')
  return <div className="directory">
    {gpu&&<Link to="/linh-kien?category=gpu" className="directory-feature">
      <img src="/graphics-card.webp" loading="lazy" alt="" width="1040" height="693"/>
      <div><span className="directory-meta">GPU</span><strong>{gpu.label}</strong><small>{number(gpu.count)} sản phẩm</small><span className="directory-cta">Khám phá card đồ họa</span></div>
    </Link>}
    <div className="directory-list">{categories.filter(item=>item.code!=='gpu').map(item=><Link to={'/linh-kien?category='+item.code} key={item.code} className="directory-item">
      <span className="directory-icon"><CategoryIcon category={item.code} size={22}/></span><span><strong>{item.label}</strong><small>{number(item.count)} sản phẩm</small></span>
    </Link>)}</div>
  </div>
}

function BuilderPanel(){
  const {selected}=useWorkspace()
  return <Reveal className="editor-section builder-editor">
    <div className="builder-editor-copy">
      <div className="editor-kicker"><SlidersHorizontal size={16} aria-hidden="true"/> PC Builder</div>
      <h2>Kiểm tra cấu hình<br/>trước khi mua.</h2>
      <p>Kiểm tra socket, kích thước và ngân sách ngay khi chọn. Bạn có thể dùng lại linh kiện đang sở hữu.</p>
      <div className="action-row"><Button asChild variant="primary"><Link to="/pc-builder"><Wrench size={17}/> Xây dựng cấu hình</Link></Button><Button asChild variant="secondary"><Link to="/goi-y-cau-hinh">Gợi ý theo ngân sách</Link></Button></div>
    </div>
    <div className="builder-editor-preview">
      <h3>Cấu hình của bạn <span>{number(selected.length)} nhóm đã chọn</span></h3>
      {builderGroups.map(group=>{
        const item=selected.find(entry=>entry.product.category===group)
        return <div className="builder-preview-row" key={group}><CategoryIcon category={group} size={19}/><strong>{labels[group]}</strong>
          {item?<span title={item.product.name}>{item.product.name}</span>:<span>Chưa chọn</span>}</div>
      })}
      <Link className="section-link" to="/so-sanh"><GitCompareArrows size={17}/> So sánh linh kiện</Link>
    </div>
  </Reveal>
}

export function Home(){
  const summary=useGet<Summary>('/analytics/summary')
  const reduced=useReducedMotion()
  return <div className="editor-home">
    <section className="hero hardware-hero" aria-labelledby="home-title">
      <motion.div className="hero-art" initial={reduced?false:{opacity:.65,scale:1.04}} animate={{opacity:1,scale:1}}
        transition={{duration:.85,ease:[.18,.68,.24,1]}}>
        <img src="/silicon-closeup.webp" alt="Ảnh cận cảnh bộ vi xử lý trên bo mạch đen" width="1450" height="967" fetchPriority="high"/>
      </motion.div>
      <motion.div className="hero-content" initial={reduced?false:{opacity:0,y:16}} animate={{opacity:1,y:0}}
        transition={{duration:.54,delay:.08,ease:[.2,.7,.2,1]}}>
        <div className="editor-kicker"><Cpu size={17} aria-hidden="true"/> Thị trường linh kiện PC</div>
        <h1 id="home-title">Lắp PC.<br/><span>Hiểu giá.</span></h1>
        <p>So sánh giá tại các nhà bán lẻ Việt Nam và chọn linh kiện phù hợp với ngân sách.</p>
        <div className="hero-actions"><Button asChild variant="primary"><Link to="/pc-builder"><Wrench size={18}/> Xây dựng cấu hình</Link></Button><Button asChild><Link to="/linh-kien">Khám phá linh kiện</Link></Button></div>
        <ProductSearch/>
      </motion.div>
    </section>
    {summary.isError?<Failure error={summary.error}/>:summary.data?<MarketStrip data={summary.data}/>:<Loading/>}
    {summary.data?.mode==='live'&&<LiveObservations/>}
    <MarketDesk live={summary.data?.mode==='live'}/>
    <Reveal className="editor-section directory-section">
      <SectionTitle title="Danh mục linh kiện" action={<Button asChild size="small"><Link to="/linh-kien">Xem toàn bộ</Link></Button>}>Tìm theo nhóm để so sánh giá và thông số.</SectionTitle>
      {summary.isError?<Failure error={summary.error}/>:summary.data?<CategoryDirectory categories={summary.data.categories}/>:<Loading/>}
    </Reveal>
    <BuilderPanel/>
  </div>
}
