import { createContext,useContext,useEffect,useId,useState,type ReactNode } from 'react'
import { Activity,Archive,Box,Check,ChevronDown,CircuitBoard,Cpu,Fan,Gpu,HardDrive,MemoryStick,Monitor,Plus,Search,TriangleAlert,Zap } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AnimatePresence,motion,useReducedMotion } from 'motion/react'
import { Area,CartesianGrid,ComposedChart,Line,ResponsiveContainer,Tooltip,XAxis,YAxis } from 'recharts'
import type { BuildItem,Choice,Offer,Point,Prediction,Product,Rule,Tokens } from './types'
import { api,readSession,saveSession,send } from './api'
import { Button } from './components/ui/button'

export const icons={cpu:Cpu,gpu:Gpu,mainboard:CircuitBoard,ram:MemoryStick,ssd:HardDrive,hdd:Archive,psu:Zap,case:Box,cooler:Fan,monitor:Monitor}
export function CategoryIcon({category,size=23}:{category:string;size?:number}){const Icon=icons[category as keyof typeof icons]||CircuitBoard;return <Icon size={size} strokeWidth={1.8}/>}
export const labels:Record<string,string>={cpu:'Bộ vi xử lý',gpu:'Card đồ họa',mainboard:'Bo mạch chủ',ram:'Bộ nhớ RAM',ssd:'Ổ cứng SSD',hdd:'Ổ cứng HDD',psu:'Bộ nguồn',case:'Vỏ máy',cooler:'Tản nhiệt',monitor:'Màn hình'}
export const statusLabels:Record<Rule['status'],string>={compatible:'Tương thích',incompatible:'Không tương thích',unknown:'Chưa xác nhận',warning:'Cảnh báo'}
export const stockLabels={in:'Còn hàng',out:'Hết hàng',unknown:'Chưa rõ tồn kho'}
export const specLabels:Record<string,string>={performance:'Hiệu năng cao hơn',socket:'Socket',ddr:'Chuẩn RAM',cores:'Số nhân CPU',tdp_w:'Công suất ghi nhận (W)',igpu:'Đồ họa tích hợp',vram_gb:'VRAM (GB)',length_mm:'Chiều dài (mm)',power_connectors:'Đầu cấp nguồn',chipset:'Chipset',form_factor:'Kích thước',ram_slots:'Khe RAM',max_ram_gb:'RAM tối đa (GB)',m2_slots:'Khe M.2',sata_ports:'Cổng SATA',wifi:'Wi-Fi',capacity_gb:'Dung lượng (GB)',modules:'Số thanh RAM',wattage:'Công suất (W)',efficiency:'Hiệu suất',supported_form_factors:'Bo mạch hỗ trợ',gpu_max_mm:'Giới hạn GPU (mm)',cooler_max_mm:'Giới hạn tản nhiệt (mm)',radiator_support:'Radiator hỗ trợ',sockets:'Socket hỗ trợ',height_mm:'Chiều cao (mm)',radiator_mm:'Radiator (mm)',type:'Loại',interface:'Giao tiếp',refresh_hz:'Tần số quét (Hz)',resolution:'Độ phân giải',panel:'Tấm nền',gpu_connectors:'Đầu cấp nguồn GPU',psu_max_mm:'Giới hạn bộ nguồn (mm)',psu_forms:'Kiểu nguồn hỗ trợ'}
export const number=(n:number)=>new Intl.NumberFormat('vi-VN').format(n)
export const money=(n:number|null|undefined)=>n===undefined||n===null?'Chưa có giá':number(n)+' ₫'
export const priceLabel=(p:Product&{offers?:Offer[]})=>p.min_price!==null?money(p.min_price):!p.offers?'Hết hàng hoặc chưa có giá':p.offers.some(o=>o.price!==null)?'Tạm hết hàng':'Chưa có giá'
export const dateLabel=(v:string|null|undefined)=>v?new Date(v.slice(0,10)+'T00:00:00').toLocaleDateString('vi-VN'):'Chưa có dữ liệu'
export const dateTimeLabel=(v:string|null|undefined)=>v&&v.length>=19?dateLabel(v)+' · '+v.slice(11,19):dateLabel(v)
export const valueLabel=(v:string|number|boolean|string[]|undefined)=>v===undefined?'—':Array.isArray(v)?v.join(', '):typeof v==='boolean'?(v?'Có':'Không'):String(v)
export function Pill({children,tone='neutral'}:{children:ReactNode;tone?:string}){return <span className={'pill '+tone}>{children}</span>}
export function Select({children,...props}:React.ComponentProps<'select'>){return <span className="select-wrap"><select {...props}>{children}</select><ChevronDown size={15} aria-hidden/></span>}
export function Empty({title,children}:{title:string;children?:ReactNode}){return <div className="empty"><Box size={26}/><strong>{title}</strong>{children&&<div>{children}</div>}</div>}
export function Failure({error}:{error:unknown}){return <div className="failure" role="alert"><TriangleAlert size={18}/><span>{error instanceof Error?error.message:'Có lỗi khi tải dữ liệu.'}</span></div>}
export function Loading(){return <div className="skeleton" role="status" aria-label="Đang tải"><i/><i/><i/></div>}
export function Status({status}:{status:Rule['status']}){return <Pill tone={status==='compatible'?'green':status==='incompatible'?'red':'amber'}>{status==='compatible'?<Check size={13}/>:<TriangleAlert size={13}/>} {statusLabels[status]}</Pill>}
export function PageTitle({title,children,action}:{title:string;children?:ReactNode;action?:ReactNode}){return <div className="page-heading"><div><h1>{title}</h1>{children&&<p>{children}</p>}</div>{action}</div>}
export function SectionTitle({title,children,action}:{title:string;children?:ReactNode;action?:ReactNode}){return <div className="section-heading"><div><h2>{title}</h2>{children&&<p>{children}</p>}</div>{action}</div>}
export function SearchField({value,onChange,placeholder='Tìm linh kiện…',name='Tìm linh kiện'}:{value:string;onChange:(value:string)=>void;placeholder?:string;name?:string}){
  return <label className="search-field"><Search size={19}/><input aria-label={name} placeholder={placeholder} value={value} onChange={e=>onChange(e.target.value)}/></label>
}
export type Selected={product:Product;choice:Choice}
export const selectedFrom=(items:BuildItem[]):Selected[]=>items.map(product=>({product,choice:{component_id:product.id,
  quantity:product.quantity,offer_id:product.offer?.id,owned:product.owned}}))
type Workspace={session:Tokens|null;selected:Selected[];compared:Product[];put:(p:Product)=>void;setSelected:(value:Selected[])=>void;toggle:(p:Product)=>void;toast:(text:string)=>void;signOut:()=>Promise<void>}
const Context=createContext<Workspace|null>(null)
function stored<T,>(key:string,initial:T):T{try{return JSON.parse(localStorage.getItem(key)||'null')??initial}catch{return initial}}
export function WorkspaceProvider({children}:{children:ReactNode}){
  const [session,setSession]=useState(readSession)
  const [selected,setSelected]=useState(()=>stored<Selected[]>('pcinsight-build',[]))
  const [compared,setCompared]=useState(()=>stored<Product[]>('pcinsight-compare',[]))
  const [notice,setNotice]=useState('')
  useEffect(()=>{const changed=()=>setSession(readSession());window.addEventListener('pcinsight-session',changed);return()=>window.removeEventListener('pcinsight-session',changed)},[])
  useEffect(()=>{localStorage.setItem('pcinsight-build',JSON.stringify(selected))},[selected])
  useEffect(()=>{localStorage.setItem('pcinsight-compare',JSON.stringify(compared))},[compared])
  useEffect(()=>{if(notice){const t=setTimeout(()=>setNotice(''),3500);return()=>clearTimeout(t)}},[notice])
  const put=(p:Product)=>{setSelected(xs=>[...xs.filter(x=>x.product.category!==p.category),{product:p,choice:{component_id:p.id,quantity:1}}]);setNotice('Đã thêm vào cấu hình')}
  const toggle=(p:Product)=>{
    if(compared.some(c=>c.id===p.id)){setCompared(xs=>xs.filter(c=>c.id!==p.id));return}
    if(compared.length===4||compared.some(c=>c.category!==p.category)){setNotice('Chọn tối đa 4 linh kiện cùng danh mục');return}
    setCompared(xs=>[...xs,p]);setNotice('Đã thêm vào danh sách so sánh')
  }
  const signOut=async()=>{const latest=readSession();try{if(latest)await api('/auth/logout',send('POST',{refresh_token:latest.refresh_token}))}finally{saveSession(null)}}
  return <Context.Provider value={{session,selected,compared,put,setSelected,toggle,toast:setNotice,signOut}}>
    {children}<AnimatePresence>{notice&&<motion.div initial={{opacity:0,y:12}} animate={{opacity:1,y:0}} exit={{opacity:0}} className="toast" role="status"><Check size={18}/>{notice}</motion.div>}</AnimatePresence>
  </Context.Provider>
}
export function useWorkspace(){const context=useContext(Context);if(!context)throw Error('WorkspaceProvider');return context}
export function ProductIcon({product}:{product:Product}){
  const [failed,setFailed]=useState(false)
  return product.image_url&&!failed?<img src={product.image_url} loading="lazy" alt="" onError={()=>setFailed(true)} className="product-image"/>:<span className={'product-icon category-'+product.category}><CategoryIcon category={product.category} size={28}/></span>
}
export function ProductCard({item}:{item:Product}){
  const {put,toggle,compared}=useWorkspace()
  return <article className="product-card">
    <div className="product-top"><ProductIcon product={item}/>{item.discount_pct!==null&&item.discount_pct>0&&<Pill tone="green">−{item.discount_pct}%</Pill>}</div>
    <div className="product-brand">{item.brand||labels[item.category]}</div>
    <Link className="product-title" to={'/linh-kien/'+item.id}>{item.name}</Link>
    <div className="product-bottom"><div><strong>{priceLabel(item)}</strong>{item.retailer_count>0&&<small>{item.retailer_count} cửa hàng có giá</small>}</div>
      <Button size="icon" title="Thêm vào cấu hình" aria-label={'Thêm '+item.name+' vào cấu hình'} onClick={()=>put(item)}><Plus size={17}/></Button></div>
    <button className="text-button" aria-pressed={compared.some(p=>p.id===item.id)} onClick={()=>toggle(item)}>{compared.some(p=>p.id===item.id)?'Bỏ so sánh':'So sánh linh kiện'}</button>
  </article>
}
export function FewPoints({points}:{points:Point[]}){return points.length>0&&points.length<=2?<p className="muted">Mới có {points.length} mốc ghi nhận: {points.map(p=>dateLabel(p.date)).join(', ')}.</p>:null}
// Lịch sử nhập từ tệp của bên thứ ba (batch mk-data-2-2026-12-24). Khi hoàn tác lần nhập đó thì bỏ các ghi chú này.
export function ThirdParty({dates}:{dates:string[]}){return dates.some(d=>d>='2026-10-21'&&d<'2026-12-21')?<p className="muted">Lịch sử từ 21/10 đến 20/12/2026 do bên thứ ba cung cấp, chưa kiểm chứng.</p>:null}
export const bundleNote='Giá CPU của Nguyễn Công PC có thể là giá khi mua cả bộ PC. Mua lẻ có thể cao hơn.'
export function Chart({points,forecast=[],label='Giá quan sát',synthetic}:{points:Point[];forecast?:Prediction[];label?:string;synthetic?:boolean}){
  const reduce=useReducedMotion()
  const fillId=useId()
  if(!points.length)return <Empty title="Chưa có dữ liệu giá trong khoảng này."/>
  const rows=[...points.map(p=>({date:p.date,observed:p.price,predicted:p===points.at(-1)&&forecast.length?p.price:undefined,range:undefined})),...forecast.map(p=>({date:p.date,predicted:p.price,observed:undefined,range:[p.lower,p.upper]}))]
  return <><div className="chart" role="img" aria-label={label+' theo thời gian'}>
    <ResponsiveContainer width="100%" height="100%"><ComposedChart data={rows} margin={{left:0,right:15,top:10,bottom:0}}>
      <defs><linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--accent)" stopOpacity=".26"/><stop offset="100%" stopColor="var(--accent)" stopOpacity=".02"/></linearGradient></defs>
      <CartesianGrid stroke="var(--chart-grid)" vertical={false} strokeDasharray="3 5"/>
      <XAxis dataKey="date" tickFormatter={d=>String(d).slice(5).split('-').reverse().join('/')} minTickGap={22} stroke="var(--chart-tick)" fontSize={12} axisLine={false} tickLine={false}/>
      <YAxis domain={['auto','auto']} width={56} tickFormatter={n=>Number(n)>=1000000?((Number(n)/1000000).toLocaleString('vi-VN',{maximumFractionDigits:1})+' tr'):Math.round(Number(n)/1000)+' k'} stroke="var(--chart-tick)" fontSize={12} axisLine={false} tickLine={false}/>
      <Tooltip labelFormatter={d=>dateLabel(String(d))} formatter={(v,n)=>[Array.isArray(v)?v.map(x=>money(Number(x))).join(' – '):money(Number(v)),n==='range'?'Biên sai số':n==='predicted'?'Dự báo':label]} contentStyle={{background:'var(--surface-raised)',border:'1px solid var(--border)',borderRadius:7,color:'var(--text)'}}/>
      {forecast.length>0&&<Area type="linear" dataKey="range" stroke="none" fill="var(--chart-prediction)" fillOpacity={.13} isAnimationActive={!reduce} animationDuration={650}/>}
      <Area type="linear" dataKey="observed" stroke="var(--accent)" fill={'url(#'+fillId+')'} strokeWidth={2.25} isAnimationActive={!reduce} animationDuration={650} dot={rows.length===1} connectNulls={false}/>
      {forecast.length>0&&<Line type="linear" dataKey="predicted" stroke="var(--chart-prediction)" strokeDasharray="6 5" dot={false} isAnimationActive={!reduce} animationDuration={650} strokeWidth={2}/>}
    </ComposedChart></ResponsiveContainer></div>{!synthetic&&<ThirdParty dates={points.map(p=>p.date)}/>}</>
}
export function Metric({label,value,icon,tone='violet'}:{label:string;value:ReactNode;icon?:ReactNode;tone?:string}){return <div className="metric"><span className={'metric-icon '+tone}>{icon||<Activity size={22}/>}</span><div><strong>{value}</strong><span>{label}</span></div></div>}
export function downloadCsv(name:string,rows:(string|number|null)[][]){
  const content='\ufeff'+rows.map(row=>row.map(cell=>{const s=String(cell??'');return '"'+(/^[=+\-@]/.test(s)?"'"+s:s).replaceAll('"','""')+'"'}).join(',')).join('\r\n')
  const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}))
  const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),0)
}
