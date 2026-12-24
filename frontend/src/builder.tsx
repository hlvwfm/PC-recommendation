import { useEffect,useState } from 'react'
import { Link,useNavigate,useParams } from 'react-router-dom'
import { useMutation,useQuery,useQueryClient } from '@tanstack/react-query'
import { Check,ChevronLeft,ChevronRight,Clipboard,FileDown,Plus,Printer,Save,Settings2,Sparkles,Trash2,WandSparkles } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api,send,useGet } from './api'
import { Button } from './components/ui/button'
import { ProductPicker } from './market'
import { bundleNote,CategoryIcon,dateLabel,downloadCsv,Empty,Failure,labels,Loading,money,PageTitle,Pill,priceLabel,ProductIcon,Select,selectedFrom,specLabels,Status,useWorkspace,valueLabel } from './ui'
import type { BuildItem,Choice,Product,Proposed,Report,SavedBuild } from './types'

const fields=['cpu','mainboard','gpu','ram','ssd','hdd','psu','case','cooler','monitor']
const useCases=['Văn phòng','Học tập','Lập trình','Gaming eSports','Gaming AAA','Thiết kế đồ họa','Dựng phim','Render 3D','AI và Machine Learning','Streaming','Workstation']

export function Compatibility({data}:{data:Report}){
  return <div className="compatibility"><Status status={data.status}/>{data.missing.length>0&&<p>Chưa chọn {data.missing.join(', ')}.</p>}
    {data.checks.length>0&&<ul className="rules">{data.checks.map(r=><li key={r.key}>{r.key==='budget'&&r.status==='incompatible'?<Pill tone="red">Vượt ngân sách</Pill>:<Status status={r.status}/>}<div><strong>{r.label}</strong><small>{r.message}</small></div></li>)}</ul>}
  </div>
}

function PriceDate({items}:{items:BuildItem[]}){
  const oldest=items.flatMap(p=>p.offer?.observed_at?[p.offer.observed_at]:[]).sort()[0]
  const bundle=items.some(p=>p.category==='cpu'&&p.offer?.retailer==='nguyencongpc')
  return <>{oldest&&<small className="muted">Giá ghi nhận từ {dateLabel(oldest)}</small>}{bundle&&<small className="muted">{bundleNote}</small>}</>
}

export function ProposedCards({builds,budget}:{builds:Proposed[];budget?:number}){
  const navigate=useNavigate()
  const {setSelected,toast}=useWorkspace()
  return <div className="proposal-grid">{builds.map(build=><article key={build.title} className="panel proposal">
    <div className="tag-row"><Pill tone="violet">{build.title}</Pill><Status status={build.status}/>{build.checks.some(r=>r.status==='warning')&&<Pill tone="amber">Có lưu ý</Pill>}</div>
    <h2>{money(build.total)}</h2><PriceDate items={build.items}/><p>{build.explanation}</p>
    <dl className="specs-list">{build.items.map(p=><div key={p.id}><dt>{labels[p.category]}</dt><dd><Link to={'/linh-kien/'+p.id}>{p.name}</Link><small>{p.owned?'Đã sở hữu':money(p.price)+' · '+(p.offer?.retailer_label||'Chưa có cửa hàng')}</small></dd></div>)}</dl>
    <div className="build-kpis"><div><small>Còn lại</small><strong>{money(build.remaining)}</strong></div><div><small>Điểm ước lượng</small><strong title={build.score_label}>{build.score}</strong></div></div>
    <details><summary>Xem điều kiện tương thích</summary><Compatibility data={build}/></details>
    <Button variant="primary" onClick={()=>{setSelected(selectedFrom(build.items));if(budget)localStorage.setItem('pcinsight-budget',String(budget));toast('Đã mở phương án trong PC Builder');navigate('/pc-builder')}}>Mở trong PC Builder</Button>
  </article>)}</div>
}

export function Builder(){
  const {selected,setSelected,put,session,toast}=useWorkspace()
  const {shareCode}=useParams()
  const shared=useGet<SavedBuild>('/builds/shared/'+shareCode,Boolean(shareCode))
  const [budget,setBudget]=useState(()=>localStorage.getItem('pcinsight-budget')||'20000000')
  const [selecting,setSelecting]=useState('')
  const [name,setName]=useState('')
  const [upgradeCategory,setUpgradeCategory]=useState('gpu')
  const [upgradeBudget,setUpgradeBudget]=useState('5000000')
  const navigate=useNavigate()
  const client=useQueryClient()
  const items=shared.data?.items??selected.map(x=>x.choice)
  const activeBudget=shared.data?.budget??(budget?Number(budget):null)
  const input={items,budget:activeBudget}
  const evaluation=useQuery({queryKey:['compatibility',JSON.stringify(input)],queryFn:()=>api<Report>('/compatibility',send('POST',input)),enabled:shareCode?Boolean(shared.data):items.length>0})
  const report=evaluation.data
  // Nơi bán đã lưu có thể hết hàng. Khi lưu hoặc nâng cấp thì gửi nơi bán đang dùng để tính giá.
  const refreshed={...input,items:items.map(item=>item.offer_id?{...item,offer_id:report?.items.find(p=>p.id===item.component_id)?.offer?.id}:item)}
  const groupCount=8
  const groupsFilled=report?groupCount-report.missing.length:new Set(selected
    .filter(entry=>entry.product.category!=='monitor')
    .map(entry=>entry.product.category==='hdd'?'ssd':entry.product.category)).size
  useEffect(()=>{if(!shareCode)localStorage.setItem('pcinsight-budget',budget)},[budget,shareCode])
  const save=useMutation({mutationFn:()=>api<SavedBuild>('/builds',send('POST',{...refreshed,name:name.trim()}),true),onSuccess:()=>{client.invalidateQueries({queryKey:['/builds']});toast('Đã lưu cấu hình vào tài khoản')}})
  const upgrade=useMutation({mutationFn:()=>api<{choices:{component:Product;cost:number;after:Report;improvement_metric:string|null}[];message:string|null}>
    ('/recommendations/upgrades',send('POST',{...refreshed,category:upgradeCategory,upgrade_budget:Number(upgradeBudget)}))})
  const update=(id:number,change:Partial<Choice>)=>setSelected(selected.map(s=>s.product.id===id?{...s,choice:{...s.choice,...change}}:s))
  const copyCurrent=()=>{if(report){setSelected(selectedFrom(report.items));if(activeBudget!==null)localStorage.setItem('pcinsight-budget',String(activeBudget));navigate('/pc-builder');toast('Đã sao chép vào PC Builder')}}
  if(shared.isError)return <Failure error={shared.error}/>
  if(shareCode&&!shared.data)return <Loading/>
  return <>
    <PageTitle title={shared.data?.name||'PC Builder'} action={shareCode?<Button variant="primary" onClick={copyCurrent} disabled={!report}><Clipboard size={17}/> Sao chép vào Builder</Button>:<Button asChild variant="ai"><Link to="/goi-y-cau-hinh"><Sparkles size={18}/> Gợi ý theo ngân sách</Link></Button>}>
      {shareCode?'Cấu hình được chia sẻ. Giá hiển thị theo dữ liệu của hệ thống.':'Chọn linh kiện, xem tổng giá và kiểm tra từng điều kiện tương thích.'}
    </PageTitle>
    <div className="builder-grid">
      <div className="panel slots"><div className="panel-heading"><h2>Linh kiện</h2><Pill tone="violet">{groupsFilled}/{groupCount} nhóm cần thiết</Pill></div>
        <div className="build-progress" role="progressbar" aria-label="Tiến độ chọn linh kiện" aria-valuemin={0} aria-valuemax={groupCount} aria-valuenow={groupsFilled}>
          {Array.from({length:groupCount},(_,index)=><span key={index} className={index<groupsFilled?'filled':''}/>)}
        </div>
        {fields.map(category=>{
          const product=report?.items.find(p=>p.category===category)??selected.find(p=>p.product.category===category)?.product
          const current=report?.items.find(p=>p.category===category)
          if(shareCode&&!current)return null
          const item=items.find(p=>p.component_id===product?.id)
          const gone=current?.active===false
          const moved=item?.offer_id&&current&&item.offer_id!==current.offer?.id
          return <div key={category} className="slot">
            <div className="slot-row"><span className={'category-icon category-'+category}><CategoryIcon category={category}/></span><div className="slot-name"><span>{labels[category]}</span>
              {gone?<strong>{product?.name}</strong>:product?<Link to={'/linh-kien/'+product.id}>{product.name}</Link>:<small>{category==='monitor'||category==='hdd'?'Tùy chọn':'Chưa chọn linh kiện'}</small>}
              {gone?<small>Không còn trong danh mục.{!shareCode&&' Hãy thay linh kiện này trước khi lưu.'}</small>:moved?<small>Cửa hàng đã chọn không còn hàng, {current.offer?'đang dùng giá tại '+current.offer.retailer_label:'chưa có nơi bán khác'}.</small>:current?.offer&&<small>{current.offer.retailer_label}</small>}</div>
              {product&&<strong>{item?.owned?'Đã sở hữu':current?.price!=null?money(current.price):gone?money(null):priceLabel(product)}</strong>}
              {!shareCode&&<div className="slot-actions"><Button size="small" onClick={()=>setSelecting(selecting===category?'':category)}>{product?'Thay thế':<><Plus size={16}/> Thêm linh kiện</>}</Button>
                {product&&<Button size="icon" variant="quiet" aria-label={'Xóa '+labels[category]} onClick={()=>setSelected(selected.filter(x=>x.product.category!==category))}><Trash2 size={17}/></Button>}</div>}
            </div>
            {product&&current&&item&&!shareCode&&<div className="slot-extras">{!item.owned&&!gone&&<Select aria-label={'Nhà bán lẻ cho '+labels[category]} value={item.offer_id??''} onChange={e=>update(product.id,{offer_id:e.target.value?Number(e.target.value):null})}>
              <option value="">Giá khả dụng thấp nhất</option>{current.offers.filter(o=>o.price!==null&&o.stock!=='out').map(o=><option value={o.id} key={o.id}>{o.retailer_label} · {money(o.price)}</option>)}</Select>}
              <label className="check-label"><input type="checkbox" checked={item.owned??false} onChange={e=>update(product.id,{owned:e.target.checked,offer_id:null})}/> Đã sở hữu</label>
              {['ram','ssd','hdd'].includes(category)&&<label className="quantity">Số lượng<input type="number" min={1} max={8} aria-label={'Số lượng '+labels[category]} value={item.quantity} onChange={e=>{const v=Number(e.target.value);if(v>=1&&v<=8)update(product.id,{quantity:v})}}/></label>}</div>}
            {selecting===category&&<ProductPicker key={category} category={category} onPick={p=>{put(p);setSelecting('')}}/>}
          </div>
        })}
      </div>
      <aside className="panel build-summary"><h2>Tóm tắt cấu hình</h2>
        {shareCode?<p>Ngân sách {money(activeBudget)}</p>:<label>Ngân sách (₫)<input type="number" min={0} max={2000000000} value={budget} onChange={e=>setBudget(e.target.value)}/></label>}
        {evaluation.isError?<Failure error={evaluation.error}/>:evaluation.isFetching&&!report?<Loading/>:report?<>
          <div className="total-block"><span>{report.known_total?'Tổng giá':'Tổng phần giá đã biết'}</span><strong>{money(report.total)}</strong><small>{report.remaining===null?'Chưa tính được phần còn lại':report.remaining<0?'Vượt '+money(-report.remaining):'Còn lại '+money(report.remaining)}</small><PriceDate items={report.items}/></div>
          {report.estimated_psu_w!==null&&<p className="muted">Mức nguồn dự kiến tối thiểu {report.estimated_psu_w} W.</p>}
          <Compatibility data={report}/>
          <div className="action-row export"><Button size="small" onClick={()=>downloadCsv('cau-hinh-pc.csv',[['Linh kiện','Số lượng','Nhà bán lẻ','Đơn giá'],...report.items.map(p=>[p.name,p.quantity,p.offer?.retailer_label||'',p.price])])}><FileDown size={17}/> CSV</Button><Button size="small" onClick={()=>window.print()}><Printer size={17}/> In / lưu PDF</Button></div>
          {!shareCode&&session&&<form className="stack save-form" onSubmit={e=>{e.preventDefault();save.mutate()}}><label>Tên cấu hình<input placeholder="Ví dụ PC học tập" value={name} minLength={2} maxLength={120} required onChange={e=>setName(e.target.value)}/></label>
            <Button type="submit" variant="primary" disabled={save.isPending}><Save size={17}/> Lưu cấu hình</Button>{save.isError&&<Failure error={save.error}/>}</form>}
          {!shareCode&&!session&&<Button asChild><Link to="/tai-khoan">Đăng nhập để lưu cấu hình</Link></Button>}
        </>:<Empty title="Chọn linh kiện để bắt đầu."/>}
      </aside>
    </div>
    {!shareCode&&report&&<section className="panel price-panel content-section"><h2>Tư vấn nâng cấp</h2><p className="muted">Tìm một linh kiện thay thế và đối chiếu với các linh kiện đã chọn.</p>
      <form className="inline-form" onSubmit={e=>{e.preventDefault();upgrade.mutate()}}><label>Nhóm cần nâng cấp<Select value={upgradeCategory} onChange={e=>setUpgradeCategory(e.target.value)}>{fields.map(k=><option key={k} value={k}>{labels[k]}</option>)}</Select></label>
        <label>Ngân sách nâng cấp (₫)<input type="number" min={1} required value={upgradeBudget} onChange={e=>setUpgradeBudget(e.target.value)}/></label><Button type="submit" disabled={upgrade.isPending}>Tìm phương án</Button></form>
      {upgrade.isError&&<Failure error={upgrade.error}/>}
      {upgrade.data?.message&&<p>{upgrade.data.message}</p>}
      {upgrade.data?.choices.map(x=><article className="upgrade-row" key={x.component.id}><ProductIcon product={x.component}/><div><Link to={'/linh-kien/'+x.component.id}>{x.component.name}</Link><p>{money(x.cost)} · {x.improvement_metric?specLabels[x.improvement_metric]||x.improvement_metric:'Đối chiếu thông số'}</p></div><Status status={x.after.status}/><Button size="small" onClick={()=>put(x.component)}>Thay trong cấu hình</Button></article>)}
    </section>}
  </>
}

const choicesSchema=z.object({budget:z.coerce.number().int().min(1000000,'Ngân sách tối thiểu 1.000.000 ₫').max(2000000000),use_case:z.string().min(1),brand:z.string().max(80),minimum_ram_gb:z.coerce.number().int().min(0).max(256),minimum_vram_gb:z.coerce.number().int().min(0).max(48),require_wifi:z.boolean(),require_bluetooth:z.boolean(),resolution:z.enum(['','1080p','1440p','4K']),case_size:z.enum(['','sff','mini','mid','full']),prefer_low_power:z.boolean()})
type SuggestionValues=z.output<typeof choicesSchema>
const stepLabels=['Nhu cầu','Ngân sách','Thông số']
export function Recommend(){
  const [step,setStep]=useState(0)
  const [error,setError]=useState('')
  const [includeOwned,setIncludeOwned]=useState(true)
  const {selected}=useWorkspace()
  const owned=selected.filter(item=>item.choice.owned)
  const form=useForm<SuggestionValues>({defaultValues:{use_case:'Gaming AAA',budget:20000000,brand:'',minimum_ram_gb:8,minimum_vram_gb:0,require_wifi:false,require_bluetooth:false,resolution:'',case_size:'',prefer_low_power:false}})
  const mutation=useMutation({mutationFn:(data:SuggestionValues)=>api<{builds:Proposed[];message:string|null}>('/recommendations',
    send('POST',{...data,owned_items:includeOwned?owned.map(item=>item.choice):[]}))})
  const submit=form.handleSubmit(values=>{
    setError('')
    if(step===0){setStep(1);return}
    const result=choicesSchema.safeParse(values)
    if(!result.success){setError(result.error.issues[0].message);return}
    if(step===1){setStep(2);return}
    mutation.mutate(result.data)
  })
  return <>
    <PageTitle title="Gợi ý cấu hình thông minh">Tìm các phương án trong ngân sách bằng bộ tối ưu có ràng buộc tương thích.</PageTitle>
    <section className="panel wizard">
      <ol className="steps">{stepLabels.map((label,i)=><li key={label} className={step===i?'current':''} aria-current={step===i?'step':undefined}><span>{step>i?<Check size={15}/>:i+1}</span>{label}</li>)}</ol>
      <form className="stack" onSubmit={submit}>
        <div hidden={step!==0}><label>Mục đích sử dụng<Select {...form.register('use_case')}>{useCases.map(x=><option key={x}>{x}</option>)}</Select></label></div>
        <div hidden={step!==1}><label>Ngân sách (₫)<input type="number" min={1000000} step={100000} {...form.register('budget',{valueAsNumber:true})}/></label><p className="muted">Mọi cấu hình đều gồm card đồ họa rời, kể cả nhu cầu văn phòng, nên cần từ khoảng 6 triệu đồng. Nhu cầu nặng cần nhiều hơn.</p></div>
        <div hidden={step!==2} className="wizard-fields"><label>RAM tối thiểu (GB)<input type="number" min={0} max={256} {...form.register('minimum_ram_gb',{valueAsNumber:true})}/></label>
          <label>VRAM tối thiểu (GB)<input type="number" min={0} max={48} {...form.register('minimum_vram_gb',{valueAsNumber:true})}/></label>
          <label>Thương hiệu ưu tiên<input placeholder="Ví dụ ASUS" {...form.register('brand')}/></label>
          <label>Độ phân giải mục tiêu<Select {...form.register('resolution')}><option value="">Chưa chọn</option><option>1080p</option><option>1440p</option><option>4K</option></Select></label>
          <label>Kích cỡ vỏ máy<Select {...form.register('case_size')}><option value="">Tất cả kích cỡ</option><option value="sff">SFF</option><option value="mini">Mini Tower</option><option value="mid">Mid Tower</option><option value="full">Full Tower</option></Select></label>
          <label className="check-label"><input type="checkbox" {...form.register('require_wifi')}/> Cần bo mạch có Wi-Fi</label>
          <label className="check-label"><input type="checkbox" {...form.register('require_bluetooth')}/> Cần bo mạch có Bluetooth</label>
          <label className="check-label"><input type="checkbox" {...form.register('prefer_low_power')}/> Ưu tiên công suất thấp</label>
          {owned.length>0&&<label className="check-label"><input type="checkbox" checked={includeOwned} onChange={e=>setIncludeOwned(e.target.checked)}/> Dùng {owned.length} nhóm đã sở hữu từ PC Builder</label>}</div>
        {error&&<Failure error={new Error(error)}/>}
        <div className="action-row">{step>0&&<Button onClick={()=>setStep(step-1)}><ChevronLeft size={16}/> Quay lại</Button>}<Button type="submit" variant="primary" disabled={mutation.isPending}>{step<2?<>Tiếp tục <ChevronRight size={16}/></>:<><WandSparkles size={17}/>{mutation.isPending?'Đang tìm phương án…':'Tạo cấu hình'}</>}</Button></div>
      </form>
    </section>
    {mutation.isError&&<Failure error={mutation.error}/>}
    {mutation.isPending&&<Loading/>}
    {mutation.data&&<section className="content-section">{mutation.data.builds.length?<ProposedCards builds={mutation.data.builds} budget={mutation.variables?.budget}/>:<Empty title={mutation.data.message||'Chưa có cấu hình.'}/>}</section>}
  </>
}

export function Compare(){
  const {compared,toggle}=useWorkspace()
  const ids=compared.map(p=>p.id)
  const comparison=useQuery({queryKey:['comparison',ids],queryFn:()=>api<{items:Product[]}>('/comparisons',send('POST',{component_ids:ids})),enabled:compared.length>=2})
  const products=comparison.data?.items||compared
  return <>
    <PageTitle title="So sánh linh kiện" action={<Button asChild><Link to="/linh-kien">Thêm từ danh mục</Link></Button>}>Đối chiếu 2 đến 4 linh kiện cùng nhóm theo giá và thông số.</PageTitle>
    {!compared.length?<Empty title="Chưa chọn linh kiện để so sánh."/>:<div className="table-wrap panel"><table><thead><tr><th>Tiêu chí</th>{products.map(p=><th key={p.id}><ProductIcon product={p}/><Link to={'/linh-kien/'+p.id}>{p.name}</Link> <Button size="icon" variant="quiet" aria-label={'Bỏ '+p.name} onClick={()=>toggle(p)}><Trash2 size={16}/></Button></th>)}</tr></thead>
      <tbody><tr><th>Giá thấp nhất</th>{products.map(p=><td key={p.id}><strong>{priceLabel(p)}</strong></td>)}</tr>{[...new Set(products.flatMap(p=>Object.keys(p.specs)))].map(k=><tr key={k}><th>{specLabels[k]||k}</th>{products.map(p=><td key={p.id}>{valueLabel(p.specs[k])}</td>)}</tr>)}</tbody></table></div>}
    {comparison.isError&&<Failure error={comparison.error}/>}
  </>
}
