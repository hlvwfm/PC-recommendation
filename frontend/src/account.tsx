import { useState } from 'react'
import { Link,useNavigate } from 'react-router-dom'
import { useMutation,useQueryClient } from '@tanstack/react-query'
import { Bell, Clipboard, LogOut, Save, Shield, Trash2, UserRound } from 'lucide-react'
import { api,saveSession,send,useGet } from './api'
import { Button } from './components/ui/button'
import { dateLabel,Empty,Failure,Loading,money,PageTitle,Pill,Select,selectedFrom,useWorkspace } from './ui'
import type { Alert,Notification,Product,Report,SavedBuild,Tokens,User } from './types'

function Login(){
  const [mode,setMode]=useState<'login'|'register'>('login')
  const [email,setEmail]=useState(''),[name,setName]=useState(''),[password,setPassword]=useState('')
  const form=useMutation({mutationFn:()=>api<Tokens>('/auth/'+mode,send('POST',{email,name,password})),onSuccess:saveSession})
  return <div className="auth-center"><PageTitle title={mode==='login'?'Đăng nhập':'Tạo tài khoản'}>Lưu cấu hình, theo dõi giá và quản lý cảnh báo.</PageTitle><section className="panel form-panel">
    <div className="segmented"><button aria-pressed={mode==='login'} onClick={()=>{setMode('login');form.reset()}}>Đăng nhập</button><button aria-pressed={mode==='register'} onClick={()=>{setMode('register');form.reset()}}>Đăng ký</button></div>
    <form className="stack" onSubmit={e=>{e.preventDefault();form.mutate()}}>
      {mode==='register'&&<label>Tên hiển thị<input autoComplete="name" required minLength={2} maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>}
      <label>Email<input type="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label>
      <label>Mật khẩu<input type="password" autoComplete={mode==='login'?'current-password':'new-password'} required minLength={mode==='register'?10:8} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/></label>
      <Button variant="primary" type="submit" disabled={form.isPending}><UserRound size={17}/>{mode==='login'?'Đăng nhập':'Đăng ký'}</Button>
      {form.isError&&<Failure error={form.error}/>}
    </form>
  </section></div>
}

export function Account(){const {session}=useWorkspace();return session?<Profile key={session.user.id} session={session}/>:<Login/>}
function Profile({session}:{session:Tokens}){
  const {signOut,setSelected,toast}=useWorkspace()
  const navigate=useNavigate()
  const queryClient=useQueryClient()
  const [name,setName]=useState(session.user.name),[current,setCurrent]=useState(''),[next,setNext]=useState('')
  const [tab,setTab]=useState('builds')
  const builds=useGet<SavedBuild[]>('/builds',true,true)
  const watches=useGet<Pick<Product,'id'|'name'|'category'>[]>('/watchlists',true,true)
  const favorites=useGet<Pick<Product,'id'|'name'|'category'>[]>('/favorites',true,true)
  const alerts=useGet<Alert[]>('/alerts',true,true)
  const notices=useGet<Notification[]>('/notifications',true,true)
  const request=useMutation({mutationFn:async ({path,method,data}:{path:string;method:string;data?:unknown})=>api(path,data===undefined?{method}:send(method,data),true),
    onSuccess:(_,args)=>{const key='/'+args.path.split('/')[1];queryClient.invalidateQueries({queryKey:[key]});toast('Đã cập nhật') }})
  const profile=useMutation({mutationFn:()=>api<User>('/auth/me',send('PATCH',{name}),true),onSuccess:user=>{saveSession({...session,user});toast('Đã lưu hồ sơ')}})
  const password=useMutation({mutationFn:()=>api('/auth/password',send('POST',{current_password:current,new_password:next}),true),
    onSuccess:()=>{saveSession(null);toast('Đã đổi mật khẩu. Hãy đăng nhập lại.')}})
  const load=useMutation({mutationFn:(build:SavedBuild)=>api<Report>('/compatibility',send('POST',{items:build.items,budget:build.budget})),onSuccess:(data,build)=>{
    setSelected(selectedFrom(data.items))
    if(build.budget!==null)localStorage.setItem('pcinsight-budget',String(build.budget));navigate('/pc-builder')
  }})
  const share=useMutation({mutationFn:(id:number)=>api<{share_code:string}>('/builds/'+id+'/share',{method:'POST'},true),onSuccess:(data)=>{
    const url=location.origin+'/cau-hinh/'+data.share_code
    void navigator.clipboard?.writeText(url).then(()=>toast('Đã sao chép liên kết')).catch(()=>{})
  }})
  const error=request.error||profile.error||password.error||load.error||share.error
  return <>
    <PageTitle title={'Tài khoản của '+session.user.name} action={<div className="action-row">{session.user.role==='admin'&&<Button asChild><Link to="/quan-tri"><Shield size={16}/> Quản trị</Link></Button>}<Button onClick={()=>void signOut().catch(()=>{})}><LogOut size={16}/> Đăng xuất</Button></div>}>{session.user.email}</PageTitle>
    <div className="segmented profile-tabs">{Object.entries({builds:'Cấu hình đã lưu',watch:'Theo dõi',favorites:'Yêu thích',alerts:'Cảnh báo',notifications:'Thông báo',profile:'Hồ sơ'}).map(([key,text])=><button key={key} aria-pressed={tab===key} onClick={()=>setTab(key)}>{text}{key==='notifications'&&notices.data?.some(n=>!n.read)?' · '+notices.data.filter(n=>!n.read).length:''}</button>)}</div>
    {error&&<Failure error={error}/>}
    <section className="panel price-panel content-section">
      {tab==='builds'&&(builds.isError?<Failure error={builds.error}/>:!builds.data?<Loading/>:builds.data.length?builds.data.map(b=><div className="account-row" key={b.id}><div><strong>{b.name}</strong><small>{b.items.length} linh kiện · {dateLabel(b.created_at)}</small></div><Button size="small" onClick={()=>load.mutate(b)}>Mở trong Builder</Button><Button size="small" onClick={()=>share.mutate(b.id)}><Clipboard size={15}/> Chia sẻ</Button><Button size="icon" variant="quiet" aria-label={'Xóa '+b.name} onClick={()=>{if(window.confirm('Xóa cấu hình '+b.name+'?'))request.mutate({path:'/builds/'+b.id,method:'DELETE'})}}><Trash2 size={17}/></Button></div>):<Empty title="Chưa có cấu hình đã lưu."><Link to="/pc-builder">Mở PC Builder</Link></Empty>)}
      {tab==='builds'&&share.data&&<p><Link to={'/cau-hinh/'+share.data.share_code}>Mở liên kết chia sẻ</Link></p>}
      {tab==='watch'&&(watches.isError?<Failure error={watches.error}/>:!watches.data?<Loading/>:watches.data.length?watches.data.map(p=><div key={p.id} className="account-row"><Link to={'/linh-kien/'+p.id}>{p.name}</Link><Button size="small" onClick={()=>request.mutate({path:'/watchlists/'+p.id,method:'DELETE'})}>Bỏ theo dõi</Button></div>):<Empty title="Chưa theo dõi linh kiện nào."><Link to="/linh-kien">Khám phá danh mục</Link></Empty>)}
      {tab==='favorites'&&(favorites.isError?<Failure error={favorites.error}/>:!favorites.data?<Loading/>:favorites.data.length?favorites.data.map(p=><div key={p.id} className="account-row"><Link to={'/linh-kien/'+p.id}>{p.name}</Link><Button size="small" onClick={()=>request.mutate({path:'/favorites/'+p.id,method:'DELETE'})}>Bỏ yêu thích</Button></div>):<Empty title="Chưa có linh kiện yêu thích."/> )}
      {tab==='alerts'&&(alerts.isError?<Failure error={alerts.error}/>:!alerts.data?<Loading/>:alerts.data.length?alerts.data.map(a=><div key={a.id} className="account-row"><div><Link to={'/linh-kien/'+a.component_id}>{a.name}</Link><small>Mục tiêu {money(a.target)} · {a.retailer||'Mọi cửa hàng'}</small></div><Pill tone={a.active?'green':'neutral'}>{a.active?'Đang bật':'Đã tắt'}</Pill><Button size="small" onClick={()=>request.mutate({path:'/alerts/'+a.id,method:'PATCH',data:{active:!a.active}})}>{a.active?'Tắt':'Bật'}</Button><Button size="icon" variant="quiet" aria-label="Xóa cảnh báo" onClick={()=>request.mutate({path:'/alerts/'+a.id,method:'DELETE'})}><Trash2 size={17}/></Button></div>):<Empty title="Chưa có cảnh báo giá.">Mở trang chi tiết linh kiện để đặt giá mục tiêu.</Empty>)}
      {tab==='notifications'&&(notices.isError?<Failure error={notices.error}/>:!notices.data?<Loading/>:notices.data.length?notices.data.map(n=><div className="account-row" key={n.id}><Bell size={17}/><div><strong>{n.text}</strong><small>{dateLabel(n.created_at)}</small></div>{!n.read&&<Button size="small" onClick={()=>request.mutate({path:'/notifications/'+n.id,method:'PATCH',data:{}})}>Đánh dấu đã đọc</Button>}</div>):<Empty title="Chưa có thông báo."/> )}
      {tab==='profile'&&<div className="split-layout"><form className="stack" onSubmit={e=>{e.preventDefault();profile.mutate()}}><h2>Thông tin cá nhân</h2><label>Tên hiển thị<input required minLength={2} maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label><Button type="submit"><Save size={17}/> Lưu hồ sơ</Button></form>
        <form className="stack" onSubmit={e=>{e.preventDefault();password.mutate()}}><h2>Đổi mật khẩu</h2><label>Mật khẩu hiện tại<input type="password" minLength={8} required value={current} onChange={e=>setCurrent(e.target.value)}/></label><label>Mật khẩu mới<input type="password" minLength={10} required value={next} onChange={e=>setNext(e.target.value)}/></label><Button type="submit">Đổi mật khẩu</Button></form><Preferences/></div>}
    </section>
  </>
}

type Preference={budget:number|null;preferred_brand:string;use_case:string}
function Preferences(){
  const query=useGet<Preference>('/users/me/preferences',true,true)
  const client=useQueryClient()
  const {toast}=useWorkspace()
  const [changed,setChanged]=useState<Partial<Preference>>({})
  const saved=useMutation({mutationFn:(values:Preference)=>api<Preference>('/users/me/preferences',send('PUT',values),true),
    onSuccess:()=>{void client.invalidateQueries({queryKey:['/users/me/preferences']});toast('Đã lưu sở thích')}})
  if(query.isError)return <Failure error={query.error}/>
  if(!query.data)return <Loading/>
  const values={...query.data,...changed}
  const needs=['Văn phòng','Học tập','Lập trình','Gaming eSports','Gaming AAA','Thiết kế đồ họa','Dựng phim','Render 3D','AI và Machine Learning','Streaming','Workstation']
  return <form className="stack" onSubmit={e=>{e.preventDefault();saved.mutate(values)}}><h2>Sở thích</h2>
    <label>Nhu cầu sử dụng<Select value={values.use_case} onChange={e=>setChanged({...changed,use_case:e.target.value})}><option value="">Chưa chọn</option>{needs.map(n=><option key={n}>{n}</option>)}</Select></label>
    <label>Ngân sách dự kiến (₫)<input type="number" min={0} max={2000000000} value={values.budget??''} onChange={e=>setChanged({...changed,budget:e.target.value?Number(e.target.value):null})}/></label>
    <label>Thương hiệu ưu tiên<input maxLength={80} value={values.preferred_brand} onChange={e=>setChanged({...changed,preferred_brand:e.target.value})}/></label>
    <Button type="submit" disabled={saved.isPending}>Lưu sở thích</Button>{saved.isError&&<Failure error={saved.error}/>}
  </form>
}
