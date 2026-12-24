import { useQuery } from '@tanstack/react-query'
import { useEffect,useState } from 'react'
import type { Tokens,User } from './types'

const TOKEN_KEY='pcinsight-session'
export function readSession():Tokens|null {
  try{return JSON.parse(localStorage.getItem(TOKEN_KEY)||'null')}catch{return null}
}
export function saveSession(session:Tokens|null){
  if(session)localStorage.setItem(TOKEN_KEY,JSON.stringify(session))
  else localStorage.removeItem(TOKEN_KEY)
  window.dispatchEvent(new Event('pcinsight-session'))
}
// Giữ token đang lưu, vì tab khác có thể vừa gia hạn.
export function saveUser(user:User){
  const latest=readSession()
  if(latest)saveSession({...latest,user})
}
let renewal:Promise<Tokens|null>|null=null
async function refresh(token:string){
  // Refresh token chỉ dùng được một lần, nên các tab phải lần lượt gia hạn.
  if(!renewal)renewal=navigator.locks.request('pcinsight-refresh',async()=>{
    const latest=readSession()
    if(!latest)return null
    if(latest.refresh_token!==token)return latest
    try{
      const response=await fetch('/api/v1/auth/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:token})})
      if(!response.ok){if(response.status===401)saveSession(null);return null}
      const session=await response.json() as Tokens
      saveSession(session)
      return session
    }catch{return null}
  }).finally(()=>{renewal=null})
  return renewal
}
export async function apiResponse(path:string,options:RequestInit={},authenticated=false):Promise<Response>{
  const token=authenticated?readSession():null
  const request=(access?:string)=>fetch('/api/v1'+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...options.headers,...(access?{Authorization:'Bearer '+access}:{})}})
  let result=await request(token?.access_token)
  if(result.status===401&&token){
    const next=await refresh(token.refresh_token)
    if(next)result=await request(next.access_token)
  }
  if(!result.ok){
    const data=await result.json().catch(()=>({}))
    throw new Error(typeof data.detail==='string'?data.detail:'Không thể hoàn thành yêu cầu. Vui lòng thử lại.')
  }
  return result
}
export async function api<T>(path:string,options:RequestInit={},authenticated=false):Promise<T>{
  const response=await apiResponse(path,options,authenticated)
  return response.status===204?undefined as T:response.json()
}
export const send=(method:string,body:unknown):RequestInit=>({method,body:JSON.stringify(body)})
export const params=(values:Record<string,string|number|undefined|null>)=>{
  const search=new URLSearchParams()
  Object.entries(values).forEach(([key,value])=>{if(value!==undefined&&value!==null&&value!=='')search.set(key,String(value))})
  return search.toString()
}
export function useGet<T>(path:string,enabled=true,authenticated=false,poll?:(data:T|undefined)=>number|false){
  return useQuery({queryKey:[path,authenticated?readSession()?.user.id:0],queryFn:({signal})=>api<T>(path,{signal},authenticated),enabled,
    refetchInterval:poll?query=>poll(query.state.data):false})
}
export function useDebounced(value:string,delay=240){
  const [state,set]=useState(value)
  useEffect(()=>{const timer=setTimeout(()=>set(value),delay);return()=>clearTimeout(timer)},[value,delay])
  return state
}
