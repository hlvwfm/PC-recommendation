import { useEffect,useId,useRef,useState } from 'react'
import { Link,useNavigate } from 'react-router-dom'
import { Search,X } from 'lucide-react'
import { params,useDebounced,useGet } from './api'
import { Button } from './components/ui/button'
import type { SearchResult } from './types'
import { CategoryIcon,money } from './ui'

export function ProductSearch({inDialog=false,onNavigate}:{inDialog?:boolean;onNavigate?:()=>void}){
  const [value,setValue]=useState('')
  const [open,setOpen]=useState(inDialog)
  const [cursor,setCursor]=useState(-1)
  const field=useRef<HTMLInputElement>(null)
  const listId=useId()
  const navigate=useNavigate()
  const q=useDebounced(value.trim())
  const result=useGet<SearchResult>('/components?'+params({q,size:5}),open&&q.length>=2)
  const items=open&&q===value.trim()&&q.length>=2?result.data?.items??[]:[]
  const item=items[cursor]

  useEffect(()=>{if(inDialog)field.current?.focus()},[inDialog])
  function close(){setOpen(false);setCursor(-1)}
  function follow(path:string){
    close()
    onNavigate?.()
    navigate(path)
  }

  return <form className={'hero-search '+(inDialog?'dialog-search':'')} role="search" onSubmit={event=>{
    event.preventDefault()
    follow(item?'/linh-kien/'+item.id:'/linh-kien?'+params({q:value.trim()}))
  }} onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget))close()}}>
    <Search size={20} aria-hidden="true"/>
    <input ref={field} aria-label={inDialog?'Tên hoặc mã linh kiện':'Tìm kiếm trên thị trường'} placeholder="Tìm theo tên hoặc mã linh kiện" autoComplete="off"
      aria-controls={items.length?listId:undefined} value={value} onChange={event=>{setValue(event.target.value);setOpen(true);setCursor(-1)}}
      onFocus={()=>setOpen(true)} onKeyDown={event=>{
        if(event.key==='ArrowDown'&&items.length){event.preventDefault();setCursor(index=>(index+1)%items.length)}
        if(event.key==='ArrowUp'&&items.length){event.preventDefault();setCursor(index=>index<=0?items.length-1:index-1)}
        if(event.key==='Escape'&&open&&!inDialog){event.preventDefault();close()}
      }}/>
    <Button type="submit" variant="secondary" size="small">Tìm kiếm</Button>
    {items.length>0&&<div id={listId} className="suggestions" aria-label="Linh kiện gợi ý">
      {items.map((product,index)=><Link key={product.id} className={index===cursor?'highlighted':''} to={'/linh-kien/'+product.id} onClick={()=>{close();onNavigate?.()}}>
        <CategoryIcon category={product.category} size={17}/><span>{product.name}</span><strong>{money(product.min_price)}</strong>
      </Link>)}
    </div>}
    {inDialog&&value.trim().length>=2&&q===value.trim()&&result.isSuccess&&!items.length&&<p className="search-empty" role="status">Không tìm thấy linh kiện phù hợp.</p>}
  </form>
}

export function CatalogShortcut(){
  const [open,setOpen]=useState(false)
  const dialog=useRef<HTMLDialogElement>(null)
  function close(){
    dialog.current?.close()
    setOpen(false)
  }
  useEffect(()=>{
    function show(event:KeyboardEvent){
      if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){
        event.preventDefault()
        setOpen(true)
      }
    }
    window.addEventListener('keydown',show)
    return()=>window.removeEventListener('keydown',show)
  },[])
  useEffect(()=>{
    if(open&&dialog.current&&!dialog.current.open){
      dialog.current.showModal()
      dialog.current.querySelector('input')?.focus()
    }
  },[open])
  return <>
    <button type="button" className="nav-search" aria-label="Mở tìm kiếm" aria-haspopup="dialog" aria-keyshortcuts="Control+k Meta+k" onClick={()=>setOpen(true)}>
      <Search size={18} aria-hidden="true"/><kbd>Ctrl K</kbd>
    </button>
    <dialog ref={dialog} className="search-dialog" aria-labelledby="search-dialog-title" onClose={()=>setOpen(false)}>
      {open&&<><div className="search-dialog-header"><h2 id="search-dialog-title">Tìm linh kiện</h2><Button size="icon" variant="quiet" aria-label="Đóng tìm kiếm" onClick={close}><X size={20}/></Button></div>
      <ProductSearch inDialog onNavigate={close}/></>}
    </dialog>
  </>
}
