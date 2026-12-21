import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Bot, Check, Clipboard, Plus, Send, Sparkles, Trash2 } from 'lucide-react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api,apiResponse,send,useGet } from './api'
import { Button } from './components/ui/button'
import { ProposedCards } from './builder'
import { Empty,Failure,Loading,PageTitle,Pill,ProductCard,useWorkspace } from './ui'
import type { Chat,Message,Product,Proposed } from './types'

const starter=['Tôi có 20 triệu, muốn build PC để lập trình và chơi game.','So sánh giá RTX 4060 tại các cửa hàng.','Giải thích cách kiểm tra tương thích CPU và bo mạch.']
type Event={event:string;data:unknown}
export function Assistant(){
  const {session,toast}=useWorkspace()
  const queryClient=useQueryClient()
  const [id,setId]=useState<number|null>(null)
  const [draft,setDraft]=useState(''),[answer,setAnswer]=useState(''),[sent,setSent]=useState('')
  const [error,setError]=useState<unknown>(null),[busy,setBusy]=useState(false)
  const [cards,setCards]=useState<Proposed[]>([]),[products,setProducts]=useState<Product[]>([])
  const state=useGet<{configured:boolean;mode:string}>('/chat/status')
  const chats=useGet<Chat[]>('/chat/sessions',Boolean(session),true)
  const thread=useGet<Chat&{messages:Message[]}>('/chat/sessions/'+id,Boolean(id&&session),true)
  const select=(active:number|null)=>{setId(active);setAnswer('');setSent('');setError(null);setCards([]);setProducts([])}
  const submit=async()=>{
    if(!draft.trim()||busy)return
    setBusy(true);setError(null);setAnswer('');setCards([]);setProducts([])
    const text=draft.trim();setDraft('');setSent(text)
    let chatId=id
    try{
      if(!chatId){const c=await api<Chat>('/chat/sessions',send('POST',{title:text.slice(0,100).padEnd(2,' ')}),true);chatId=c.id;setId(c.id);await queryClient.invalidateQueries({queryKey:['/chat/sessions']})}
      const response=await apiResponse('/chat/sessions/'+chatId+'/messages',send('POST',{message:text}),true)
      const reader=response.body?.getReader()
      if(!reader)throw new Error('Trình duyệt chưa nhận được luồng phản hồi.')
      const decoder=new TextDecoder()
      let buffer=''
      let failed=false
      for(;;){
        const {value,done}=await reader.read()
        if(done)break
        buffer+=decoder.decode(value,{stream:true})
        let end=buffer.indexOf('\n\n')
        while(end!==-1){
          const line=buffer.slice(0,end)
          buffer=buffer.slice(end+2)
          if(line.startsWith('data: ')){
            const {event,data}=JSON.parse(line.slice(6)) as Event
            if(event==='delta')setAnswer(s=>s+String(data))
            if(event==='clear')setAnswer('')
            if(event==='error'){failed=true;setError(new Error(String(data)))}
            if(event==='builds')setCards(data as Proposed[])
            if(event==='components')setProducts(data as Product[])
          }
          end=buffer.indexOf('\n\n')
        }
      }
      await queryClient.invalidateQueries({queryKey:['/chat/sessions/'+chatId]})
      setSent('');if(!failed)setAnswer('')
    }catch(e){setError(e);setDraft(text);setSent('')}finally{setBusy(false)}
  }
  const action=async(kind:'remove'|'rename')=>{
    if(!id)return
    try{
      if(kind==='remove'){
        if(!window.confirm('Xóa cuộc trò chuyện này?'))return
        await api('/chat/sessions/'+id,{method:'DELETE'},true);select(null)
      }else{
        const title=window.prompt('Tên cuộc trò chuyện',thread.data?.title||'')
        if(!title?.trim())return
        await api('/chat/sessions/'+id,send('PATCH',{title:title.trim()}),true)
        await queryClient.invalidateQueries({queryKey:['/chat/sessions/'+id]})
      }
      await queryClient.invalidateQueries({queryKey:['/chat/sessions']})
    }catch(e){setError(e)}
  }
  return <><PageTitle title="PC Insight Assistant">Tư vấn cấu hình và giải thích giá dựa trên dữ liệu của hệ thống.</PageTitle>
    {state.isError?<Failure error={state.error}/>:!state.data?<Loading/>:!state.data.configured?<div className="panel empty"><Sparkles size={32}/><h2>Trợ lý AI chưa được cấu hình</h2><p>Quản trị viên cần cấu hình khóa và tên mô hình OpenAI ở máy chủ.</p><Button asChild variant="primary"><Link to="/goi-y-cau-hinh">Gợi ý cấu hình theo ngân sách</Link></Button></div>:!session?<Empty title="Đăng nhập để trò chuyện với trợ lý."><Button asChild variant="primary"><Link to="/tai-khoan">Đăng nhập</Link></Button></Empty>:
    <div className="chat-grid"><aside className="panel chat-sidebar"><Button variant="ai" disabled={busy} onClick={()=>select(null)}><Plus size={17}/> Cuộc trò chuyện mới</Button>
      {chats.data?.map(c=><button key={c.id} disabled={busy} onClick={()=>select(c.id)} className={id===c.id?'active':''}>{c.title}</button>)}{chats.isError&&<Failure error={chats.error}/>}</aside>
      <section className="panel chat-main">
        <div className="panel-heading"><div><Bot size={23}/><h2>{thread.data?.title||'Cuộc trò chuyện mới'}</h2>{state.data.mode==='demo'&&<Pill tone="amber">Lịch sử giá mô phỏng</Pill>}</div>{id&&<div className="action-row"><Button size="small" disabled={busy} onClick={()=>void action('rename')}>Đổi tên</Button><Button size="icon" variant="quiet" aria-label="Xóa cuộc trò chuyện" disabled={busy} onClick={()=>void action('remove')}><Trash2 size={17}/></Button></div>}</div>
        <div className="messages" aria-live="polite">
          {!thread.data?.messages.length&&!sent&&!answer&&<div className="prompt-list">{starter.map(s=><Button key={s} onClick={()=>setDraft(s)}>{s}</Button>)}</div>}
          {thread.data?.messages.map((m,i)=><div key={i} className={'message '+m.role}><span>{m.role==='user'?'Bạn':'PC Insight Assistant'}</span>{m.role==='assistant'?<Markdown remarkPlugins={[remarkGfm]} disallowedElements={['img']} skipHtml>{m.text}</Markdown>:<p>{m.text}</p>}{m.role==='assistant'&&<Button size="icon" variant="quiet" aria-label="Sao chép câu trả lời" onClick={()=>void navigator.clipboard.writeText(m.text).then(()=>toast('Đã sao chép'))}><Clipboard size={15}/></Button>}</div>)}
          {sent&&(!thread.data?.messages.length||thread.data.messages.at(-1)?.text!==sent)&&<div className="message user"><span>Bạn</span><p>{sent}</p></div>}
          {answer&&<div className="message assistant"><span>PC Insight Assistant</span><Markdown remarkPlugins={[remarkGfm]} disallowedElements={['img']} skipHtml>{answer}</Markdown></div>}
          {busy&&!answer&&<p className="muted" role="status">Đang truy vấn dữ liệu…</p>}
        </div>
        {cards.length>0&&<ProposedCards builds={cards}/>}
        {products.length>0&&<div className="product-grid">{products.map(item=><ProductCard item={item} key={item.id}/>)}</div>}
        {Boolean(error)&&<Failure error={error}/>}
        <form className="chat-form" onSubmit={e=>{e.preventDefault();void submit()}}><textarea value={draft} placeholder="Nhập câu hỏi về linh kiện hoặc cấu hình…" aria-label="Câu hỏi dành cho trợ lý" maxLength={1800} onChange={e=>setDraft(e.target.value)}/><Button type="submit" variant="primary" disabled={busy||!draft.trim()}><Send size={17}/> Gửi</Button></form>
      </section>
    </div>}
  </>
}
