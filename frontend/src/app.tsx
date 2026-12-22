import { lazy,Suspense,useEffect,useState } from 'react'
import { Link,NavLink,Route,Routes,useLocation } from 'react-router-dom'
import { GitCompareArrows, Menu, MessageCircle, UserRound, X } from 'lucide-react'
import { MotionConfig,motion,useReducedMotion } from 'motion/react'
import { ForecastPage,PricingPage,ProductPage } from './market'
import { Catalog } from './catalog'
import { Home } from './home'
import { CatalogShortcut } from './search'
import { useGet } from './api'
import { Button } from './components/ui/button'
import { Empty,Loading,useWorkspace } from './ui'
import type { Summary } from './types'

const routes=[['/','Tổng quan'],['/linh-kien','Linh kiện'],['/theo-doi-gia','Theo dõi giá'],['/pc-builder','PC Builder']]
const Account=lazy(()=>import('./account').then(module=>({default:module.Account})))
const Admin=lazy(()=>import('./admin').then(module=>({default:module.Admin})))
const Builder=lazy(()=>import('./builder').then(module=>({default:module.Builder})))
const Compare=lazy(()=>import('./builder').then(module=>({default:module.Compare})))
const Recommend=lazy(()=>import('./builder').then(module=>({default:module.Recommend})))
const Assistant=lazy(()=>import('./chat').then(module=>({default:module.Assistant})))
function Brand(){
  return <Link className="brand" aria-label="Trang chủ PC Insight AI" to="/">
    <img className="brand-mark" src="/pc-insight-mark.svg" width="38" height="38" alt=""/>
    <span>PC Insight <small>AI</small></span>
  </Link>
}
function AppLayout(){
  const location=useLocation()
  const {compared,session,selected}=useWorkspace()
  const summary=useGet<Summary>('/analytics/summary')
  const [menu,setMenu]=useState(false)
  const reduced=useReducedMotion()
  useEffect(()=>{window.scrollTo(0,0);setMenu(false)},[location.pathname])
  return <div className="shell">
    <a className="skip-link" href="#main">Đến nội dung chính</a>
    <header className="topbar"><div className="wrap topbar-inner"><Brand/>
      <button className="mobile-menu button button-icon" onClick={()=>setMenu(!menu)} aria-label={menu?'Đóng menu':'Mở menu'} aria-expanded={menu}>{menu?<X size={21}/>:<Menu size={22}/>}</button>
      <nav className={'main-nav '+(menu?'open':'')} aria-label="Điều hướng chính">{routes.map(([path,name])=><NavLink key={path} to={path} end={path==='/'}>{name}</NavLink>)}</nav>
      <div className="topbar-actions"><CatalogShortcut/><Button asChild size="icon" variant="quiet" className="top-compare"><Link aria-label="So sánh linh kiện" title="So sánh linh kiện" to="/so-sanh"><GitCompareArrows size={18}/>{compared.length>0&&<span className="count">{compared.length}</span>}</Link></Button>
        <Button asChild variant="quiet" size="small" className="top-assistant"><Link to="/tro-ly" aria-label="Trợ lý AI"><MessageCircle size={17}/><span>Trợ lý AI</span></Link></Button>
        <Button asChild size="icon" variant="secondary" className="top-account" aria-label={session?.user.name||'Tài khoản'}><Link to="/tai-khoan" title={session?.user.name||'Tài khoản'}><UserRound size={17}/></Link></Button></div>
    </div></header>
    <main id="main" className={'wrap main '+(location.pathname==='/'?'home-main':'inner-main')} tabIndex={-1}>
      <motion.div key={location.pathname} initial={reduced||location.pathname==='/'?false:{opacity:0,y:5}}
        animate={{opacity:1,y:0}} transition={{duration:.23,ease:'easeOut'}}>
        <Suspense fallback={<Loading/>}><Routes>
        <Route path="/" element={<Home/>}/>
        <Route path="/linh-kien" element={<Catalog/>}/>
        <Route path="/linh-kien/:id" element={<ProductPage key={location.pathname}/>}/>
        <Route path="/theo-doi-gia" element={<PricingPage/>}/>
        <Route path="/du-bao-gia" element={<ForecastPage/>}/>
        <Route path="/pc-builder" element={<Builder key={location.pathname}/>}/>
        <Route path="/cau-hinh/:shareCode" element={<Builder key={location.pathname}/>}/>
        <Route path="/goi-y-cau-hinh" element={<Recommend/>}/>
        <Route path="/so-sanh" element={<Compare/>}/>
        <Route path="/tro-ly" element={<Assistant/>}/>
        <Route path="/tai-khoan" element={<Account/>}/>
        <Route path="/quan-tri" element={<Admin/>}/>
        <Route path="*" element={<Empty title="Không tìm thấy trang."><Button asChild><Link to="/">Về trang chủ</Link></Button></Empty>}/>
        </Routes></Suspense>
      </motion.div>
    </main>
    {compared.length>0&&location.pathname!=='/so-sanh'&&<div className="compare-float"><Button asChild variant="primary"><Link to="/so-sanh"><GitCompareArrows size={17}/> So sánh ({compared.length})</Link></Button></div>}
    <footer className="footer"><div className="wrap footer-inner"><div><Brand/><p>Theo dõi giá linh kiện tại Việt Nam.</p></div><nav aria-label="Điều hướng cuối trang">
      <div><strong>Thị trường</strong><Link to="/linh-kien">Danh mục</Link><Link to="/theo-doi-gia">Biến động giá</Link>{summary.data?.has_forecasts&&<Link to="/du-bao-gia">Dự báo giá</Link>}</div>
      <div><strong>Công cụ</strong><Link to="/pc-builder">Cấu hình{selected.length>0?' ('+selected.length+')':''}</Link><Link to="/so-sanh">So sánh</Link><Link to="/tro-ly" aria-label="Mở trang trợ lý">Trợ lý AI</Link>{session?.user.role==='admin'&&<Link to="/quan-tri">Quản trị</Link>}</div>
    </nav></div></footer>
  </div>
}

export default function App(){
  return <MotionConfig reducedMotion="user"><AppLayout/></MotionConfig>
}
