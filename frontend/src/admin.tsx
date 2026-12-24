import { useEffect,useState } from 'react'
import { Link,useSearchParams } from 'react-router-dom'
import { useMutation,useQueryClient } from '@tanstack/react-query'
import { Activity, Cpu, Database, Play, Users } from 'lucide-react'
import { api,apiResponse,send,useGet } from './api'
import { Button } from './components/ui/button'
import { ProductPicker } from './market'
import { dateLabel,dateTimeLabel,Empty,Failure,labels,Loading,Metric,number,PageTitle,Pill,Select,useWorkspace } from './ui'
import type { Product,Retailer,Summary,User } from './types'

type Run={id:string;source:string;mode:string;status:string;started_at:string|null;ended_at:string|null;records:number;valid:number;invalid:number;inserted:number;updated:number;snapshots:number;retries:number;error?:string}
type LiveResult={selected:number;attempted?:number;extracted?:number;failures?:Record<string,number>;error?:string}
type RunDetail=Run&{quality:{issue:string;source:string;count:number}[];snapshots_files:string[];
  steps:{step:string;status:string;duration_ms:number;details:{live_results?:Record<string,LiveResult>}}[]}
type Version={id:number;task:string;version:string;data_mode:string;active:boolean;metadata:Record<string,unknown>;created_at:string}
type Settings={mode:'demo'|'live';hour_interval:number;ai_configured:boolean;retailers:(Retailer&{enabled:boolean})[]}
const stateLabels:Record<string,string>={pending:'Đang chờ',running:'Đang chạy',success:'Thành công',partial:'Thành công một phần',failed:'Thất bại'}
const modeLabels:Record<string,string>={live:'Live',demo:'Demo',archive:'Bản lưu',manual:'CSV'}
const sourceErrors:Record<string,string>={invalid_url:'URL không hợp lệ',robots_disallowed:'robots.txt từ chối',network_error:'Lỗi mạng',missing_product:'Thiếu thông tin sản phẩm',missing_vnd_price:'Thiếu giá VND'}
const inProgress=(status:string|undefined)=>status==='pending'||status==='running'
export function Admin(){
  const {session}=useWorkspace()
  if(!session||session.user.role!=='admin')return <><PageTitle title="Quản trị"/><Empty title="Cần tài khoản quản trị."><Button asChild><Link to="/tai-khoan">Mở tài khoản</Link></Button></Empty></>
  return <Dashboard/>
}
function Dashboard(){
  const {toast}=useWorkspace()
  const client=useQueryClient()
  const [routeQuery]=useSearchParams()
  const [tab,setTab]=useState('pipeline'),[source,setSource]=useState('all'),[runId,setRunId]=useState(routeQuery.get('batch')||'')
  const [hours,setHours]=useState(''),[category,setCategory]=useState('cpu')
  const [editing,setEditing]=useState<Product|null>(null),[name,setName]=useState(''),[brand,setBrand]=useState(''),[active,setActive]=useState(true)
  const [csvFile,setCsvFile]=useState<File|null>(null)
  const [figure,setFigure]=useState<string|null>(null)
  useEffect(()=>()=>{if(figure)URL.revokeObjectURL(figure)},[figure])
  const overview=useGet<Summary&{users:number;builds:number;alerts:number;pipeline_statuses:Record<string,number>}>('/admin/overview',true,true)
  const pipeline=useGet<Run[]>('/admin/pipelines',tab==='pipeline',true,runs=>runs?.some(r=>inProgress(r.status))?2000:false)
  const displayedRun=runId||pipeline.data?.find(r=>r.mode==='live')?.id||''
  const selected=useGet<RunDetail>('/admin/pipelines/'+displayedRun,tab==='pipeline'&&Boolean(displayedRun),true,
    run=>inProgress(run?.status)?2000:false)
  const models=useGet<{versions:Version[];training:{id:string;status:string;message:string|null}[]}>('/admin/models',tab==='models',true)
  const users=useGet<User[]>('/admin/users',tab==='users',true)
  const settings=useGet<Settings>('/admin/settings',tab==='settings'||tab==='pipeline',true)
  const live=settings.data?.mode==='live'
  const runSources=settings.data?.retailers.filter(r=>!live||r.enabled)??[]
  const selectedSource=runSources.some(r=>r.code===source)?source:'all'
  const audit=useGet<{id:number;action:string;details:Record<string,unknown>;created_at:string}[]>('/admin/audit',tab==='settings',true)
  const candidates=useGet<{id:number;score:number;source:string;original:string;target:string;from_id:number;to_id:number}[]>('/admin/matching',tab==='components',true)
  const modify=useMutation({mutationFn:({path,method='POST',data}:{path:string;method?:string;data?:unknown})=>api(path,data===undefined?{method}:send(method,data),true),
    onSuccess:(payload,args)=>{
      void client.invalidateQueries({predicate:q=>String(q.queryKey[0]).startsWith('/admin/')})
      if(args.path==='/admin/pipelines'||args.path.endsWith('/retry')){
        const run=payload as Run
        setRunId(run.id)
        toast('Đã đưa batch vào hàng chờ')
      }else toast('Đã cập nhật quản trị')
    }})
  const transfer=useMutation({mutationFn:async(action:'import'|'export'|number)=>{
    if(action==='import'){
      if(!csvFile||csvFile.size>4_000_000)throw new Error('Chọn tệp CSV tối đa 4 MB.')
      await api('/admin/components/import',send('POST',{csv_text:await csvFile.text()}),true)
      setCsvFile(null);setTab('pipeline');toast('Đã đưa tệp vào hàng chờ nhập')
      await client.invalidateQueries({queryKey:['/admin/pipelines']})
    }else{
      const response=await apiResponse(action==='export'?'/admin/components/export?category='+category:'/admin/models/'+action+'/figure',{},true)
      const url=URL.createObjectURL(await response.blob())
      if(typeof action==='number')setFigure(url)
      else{const a=document.createElement('a');a.href=url;a.download='pc-insight-'+category+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
    }
  }})
  const queryError=overview.error||pipeline.error||models.error||users.error||settings.error||selected.error||audit.error||modify.error||transfer.error
  return <><PageTitle title="Quản trị hệ thống" action={<Button onClick={()=>void client.invalidateQueries({predicate:q=>String(q.queryKey[0]).startsWith('/admin/')})}>Làm mới dữ liệu</Button>}>Theo dõi batch, mô hình và dữ liệu của PC Insight AI.</PageTitle>
    {overview.data&&<section className="metrics"><Metric label="Linh kiện" value={number(overview.data.components)} icon={<Cpu size={22}/>}/><Metric label="Quan sát giá, gồm dữ liệu bên thứ ba" value={number(overview.data.price_records)} icon={<Database size={22}/>}/><Metric label="Người dùng" value={number(overview.data.users)} icon={<Users size={22}/>}/><Metric label="Batch thành công" value={number(overview.data.pipeline_statuses.success||0)} icon={<Activity size={22}/>}/></section>}
    <div className="segmented profile-tabs">{Object.entries({pipeline:'Dữ liệu & batch',models:'Mô hình',components:'Linh kiện',users:'Người dùng',settings:'Thiết lập'}).map(([k,v])=><button key={k} aria-pressed={tab===k} onClick={()=>setTab(k)}>{v}</button>)}</div>
    {queryError&&<Failure error={queryError}/>}
    {tab==='pipeline'&&<section className="panel price-panel content-section"><div className="panel-heading"><h2>Lịch sử batch</h2><div className="action-row">{live&&<Pill tone="green">Chế độ live</Pill>}
      <Select aria-label="Nguồn chạy batch" value={selectedSource} onChange={e=>setSource(e.target.value)}><option value="all">{live?'Tất cả nguồn đang bật':'Tất cả nguồn'}</option>{runSources.map(r=><option key={r.code} value={r.code}>{r.label}</option>)}</Select>
      <Button variant="primary" disabled={modify.isPending||!settings.data||!runSources.length||pipeline.data?.some(r=>inProgress(r.status))}
        onClick={()=>modify.mutate({path:'/admin/pipelines',data:{source:selectedSource}})}><Play size={16}/> Chạy batch</Button></div></div>
      {live&&!runSources.length&&<p className="muted">Chưa bật nguồn nào. Vào Thiết lập để bật.</p>}
      {selected.data&&<div className="admin-details live-run-detail">
        <div className="panel-heading"><h3>Chi tiết batch {selected.data.id.slice(0,8)}</h3><Pill tone={selected.data.status==='success'?'green':selected.data.status==='failed'?'red':'amber'}>{stateLabels[selected.data.status]}</Pill></div>
        <p>{modeLabels[selected.data.mode]||selected.data.mode} · {number(selected.data.snapshots)} lượt ghi giá · {dateTimeLabel(selected.data.ended_at||selected.data.started_at)}</p>
        {Object.entries(selected.data.steps.find(step=>step.step==='extract')?.details.live_results??{}).map(([code,detail])=><div key={code}>
          <strong>{settings.data?.retailers.find(r=>r.code===code)?.label||code}</strong> · {detail.selected} URL đã chọn · {detail.attempted??0} URL đã gửi · {detail.extracted??0} giá đọc được
          {Object.entries(detail.failures??{}).map(([error,count])=><Pill key={error} tone="amber">{sourceErrors[error]||error} · {count}</Pill>)}
        </div>)}
        {selected.data.error&&<p>{selected.data.error}</p>}{selected.data.quality.map(r=><Pill key={r.source+r.issue}>{r.source} · {r.issue} · {number(r.count)}</Pill>)}
      </div>}
      {!pipeline.data?<Loading/>:<div className="table-wrap"><table><thead><tr><th>Batch</th><th>Chế độ</th><th>Nguồn</th><th>Trạng thái</th><th>Hợp lệ / Tổng</th><th>Thêm / cập nhật</th><th>Quan sát</th><th>Bắt đầu</th><th>Thao tác</th></tr></thead><tbody>{pipeline.data.map(r=><tr key={r.id}><td><button className="text-button" onClick={()=>setRunId(r.id)}>{r.id.slice(0,8)}</button></td><td>{modeLabels[r.mode]||r.mode}</td><td>{settings.data?.retailers.find(retailer=>retailer.code===r.source)?.label||r.source}</td><td><Pill tone={r.status==='success'?'green':r.status==='failed'?'red':'amber'}>{stateLabels[r.status]||r.status}</Pill></td><td>{number(r.valid)} / {number(r.records)}</td><td>{number(r.inserted)} / {number(r.updated)}</td><td>{number(r.snapshots)}</td><td>{dateTimeLabel(r.started_at)}</td><td>{['failed','partial'].includes(r.status)&&<Button size="small" onClick={()=>modify.mutate({path:'/admin/pipelines/'+r.id+'/retry'})}>Thử lại</Button>}</td></tr>)}</tbody></table></div>}
    </section>}
    {tab==='models'&&<section className="panel price-panel content-section"><div className="panel-heading"><h2>Phiên bản và huấn luyện</h2><Button variant="primary" onClick={()=>modify.mutate({path:'/admin/models/train'})} disabled={modify.isPending}>Xếp lịch huấn luyện</Button></div>
      {figure&&<div><Button size="small" onClick={()=>setFigure(null)}>Đóng biểu đồ</Button><img className="my-2 rounded" src={figure} alt="Biểu đồ kết quả đánh giá mô hình"/></div>}
      {models.data?<>{models.data.versions.length?models.data.versions.map(v=><div className="model-row" key={v.id}><div><strong>{v.task}</strong><p>{v.version} · {v.data_mode} · {dateLabel(v.created_at)}</p></div><Pill tone={v.active?'green':'neutral'}>{v.active?'Đang dùng':'Lưu trữ'}</Pill>{!v.active&&v.metadata.quality_pass===true&&Array.isArray(v.metadata.source_exclusions)&&<Button size="small" onClick={()=>modify.mutate({path:'/admin/models/'+v.id+'/activate'})}>Kích hoạt</Button>}{typeof v.metadata.figure==='string'&&<Button size="small" onClick={()=>transfer.mutate(v.id)}>Xem biểu đồ</Button>}<details><summary>Thông số đánh giá</summary><pre>{JSON.stringify(v.metadata,null,2)}</pre></details></div>):<Empty title="Chưa có phiên bản mô hình."/>}<h3>Lịch sử huấn luyện</h3>{models.data.training.map(t=><div className="account-row" key={t.id}><span>{t.id.slice(0,8)}</span><Pill>{stateLabels[t.status]||t.status}</Pill><span>{t.message}</span></div>)}</>:<Loading/>}
    </section>}
    {tab==='components'&&<section className="panel price-panel content-section"><h2>Chỉnh sửa danh mục</h2><div className="inline-form"><Select aria-label="Danh mục cần chỉnh sửa" value={category} onChange={e=>{setCategory(e.target.value);setEditing(null)}}>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</Select>
      <Button size="small" onClick={()=>transfer.mutate('export')} disabled={transfer.isPending}>Xuất danh mục CSV</Button><label>Nhập từ tệp CSV<input type="file" accept=".csv,text/csv" onChange={e=>setCsvFile(e.target.files?.[0]||null)}/></label><Button size="small" onClick={()=>transfer.mutate('import')} disabled={!csvFile||transfer.isPending}>Xếp lịch nhập</Button></div>
      <ProductPicker key={category} category={category} onPick={p=>{setEditing(p);setName(p.name);setBrand(p.brand||'');setActive(true)}}/>
      {editing&&<form className="stack" onSubmit={e=>{e.preventDefault();modify.mutate({path:'/admin/components/'+editing.id,method:'PATCH',data:{name,brand:brand||null,active}})}}>
        <label>Tên linh kiện<input required value={name} onChange={e=>setName(e.target.value)}/></label><label>Thương hiệu<input value={brand} onChange={e=>setBrand(e.target.value)}/></label>
        <label className="check-label"><input type="checkbox" checked={active} onChange={e=>setActive(e.target.checked)}/> Hiển thị trên danh mục</label><Button type="submit">Lưu linh kiện</Button></form>}
      <h3>Ánh xạ chờ xác nhận</h3>{candidates.isError?<Failure error={candidates.error}/>:candidates.data?.length?candidates.data.map(c=><div key={c.id} className="account-row"><div><Link to={'/linh-kien/'+c.from_id}>{c.original}</Link><small>Đề xuất ghép với <Link to={'/linh-kien/'+c.to_id}>{c.target}</Link> · Độ giống {c.score}%</small></div><Button size="small" onClick={()=>modify.mutate({path:'/admin/matching/'+c.id,method:'PATCH',data:{approved:true}})}>Xác nhận</Button><Button size="small" onClick={()=>modify.mutate({path:'/admin/matching/'+c.id,method:'PATCH',data:{approved:false}})}>Bỏ qua</Button></div>):<Empty title="Chưa có ánh xạ chờ xác nhận."/>}
    </section>}
    {tab==='users'&&<section className="panel price-panel content-section"><h2>Người dùng</h2>{users.data?users.data.map(u=><div className="account-row" key={u.id}><div><strong>{u.name}</strong><small>{u.email}</small></div><Select aria-label={'Vai trò của '+u.name} value={u.role} disabled={u.id===sessionId()} onChange={e=>{const role=e.target.value;if(window.confirm('Đổi vai trò của '+u.name+'?'))modify.mutate({path:'/admin/users/'+u.id+'/role',method:'PATCH',data:{role}})}}><option value="user">Người dùng</option><option value="admin">Quản trị</option></Select><Button size="small" disabled={u.id===sessionId()} onClick={()=>modify.mutate({path:'/admin/users/'+u.id,method:'PATCH',data:{enabled:!u.enabled}})}>{u.enabled?'Khóa':'Mở khóa'}</Button></div>):<Loading/>}</section>}
    {tab==='settings'&&<section className="panel price-panel content-section"><h2>Thiết lập hệ thống</h2>{settings.data?<><div className="tag-row"><Pill>Chế độ {settings.data.mode==='demo'?'demo':'thực tế'}</Pill><Pill tone={settings.data.ai_configured?'green':'amber'}>{settings.data.ai_configured?'OpenAI đã cấu hình':'Chưa cấu hình OpenAI'}</Pill></div>
      <form className="inline-form" onSubmit={e=>{e.preventDefault();modify.mutate({path:'/admin/settings/pipeline',method:'PUT',data:{hour_interval:Number(hours||settings.data!.hour_interval)}})}}><label>Chu kỳ thu thập (giờ)<input type="number" step=".25" min=".25" max="168" value={hours||settings.data.hour_interval} onChange={e=>setHours(e.target.value)}/></label><Button type="submit">Lưu lịch</Button></form>
      <h3>Nguồn thu thập thực tế</h3><p className="muted">Chỉ bật nguồn đã xác minh điều kiện sử dụng.</p>{settings.data.retailers.map(r=><div className="account-row" key={r.code}><strong>{r.label}</strong><Button size="small" onClick={()=>modify.mutate({path:'/admin/settings/retailers/'+r.code,method:'PATCH',data:{enabled:!r.enabled}})}>{r.enabled?'Tắt nguồn':'Bật nguồn'}</Button></div>)}
      <h3>Nhật ký quản trị</h3>{audit.data?.map(a=><div className="account-row" key={a.id}><span>{a.action}</span><small>{dateLabel(a.created_at)}</small></div>)}</>:<Loading/>}
    </section>}
  </>
}
function sessionId(){try{return JSON.parse(localStorage.getItem('pcinsight-session')||'null')?.user.id}catch{return undefined}}
