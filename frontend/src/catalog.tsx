import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, GitCompareArrows, LayoutGrid, List, Plus, Search, SlidersHorizontal, Store, X } from 'lucide-react'
import { params, useDebounced, useGet } from './api'
import { Button } from './components/ui/button'
import type { Product, Retailer, SearchResult, Summary } from './types'
import { CategoryIcon, Empty, Failure, labels, money, number, priceLabel, ProductIcon, Select, stockLabels, useWorkspace } from './ui'

const categories = [
  ['cpu', 'CPU'], ['gpu', 'Card đồ họa'], ['mainboard', 'Bo mạch chủ'], ['ram', 'RAM'],
  ['ssd', 'SSD'], ['hdd', 'HDD'], ['psu', 'Bộ nguồn'], ['case', 'Vỏ máy'],
  ['cooler', 'Tản nhiệt'], ['monitor', 'Màn hình'],
] as const

const categoryFilters = ['brand', 'socket', 'ddr', 'min_capacity']
const filterKeys = ['q', 'category', 'brand', 'retailer', 'stock', 'socket', 'ddr', 'min_capacity', 'min_price', 'max_price']
const priceKeys = ['min_price', 'max_price'] as const
const sockets = ['AM4', 'AM5', 'LGA1200', 'LGA1700', 'LGA1851', 'LGA2011-3', 'LGA2066']

function updateSearch(search: URLSearchParams, key: string, value: string) {
  const next = new URLSearchParams(search)
  if (value) next.set(key, value)
  else next.delete(key)
  if (key !== 'page') next.delete('page')
  if (key === 'category') categoryFilters.forEach(filter => next.delete(filter))
  return next
}

function CatalogFilters({ search, stores, open, onChange, onRange, onClear, active }: {
  search: URLSearchParams
  stores: Retailer[]
  open: boolean
  onChange: (key: string, value: string) => void
  onRange: (range: [string, string]) => void
  onClear: () => void
  active: boolean
}) {
  const category = search.get('category') || ''
  const min = search.get('min_price') || ''
  const max = search.get('max_price') || ''
  const [range, setRange] = useState<[string, string]>([min, max])
  const [rangeError, setRangeError] = useState(false)
  const brands = useGet<string[]>('/brands?' + params({ category }))
  const capacity = category === 'gpu' ? [4, 6, 8, 12, 16] : category === 'ram' ? [8, 16, 32, 64] : [128, 256, 512, 1024, 2048]
  const hasCapacity = ['gpu', 'ram', 'ssd', 'hdd'].includes(category)
  const hasSocket = ['cpu', 'mainboard'].includes(category)
  const hasMemory = ['mainboard', 'ram'].includes(category)

  useEffect(() => {
    setRange([min, max])
    setRangeError(false)
  }, [min, max])

  function applyPrice(event: FormEvent) {
    event.preventDefault()
    if (range[0] && range[1] && Number(range[0]) > Number(range[1])) {
      setRangeError(true)
      return
    }
    setRangeError(false)
    onRange(range)
  }

  const fields = [
    { key: 'brand', label: 'Thương hiệu', empty: 'Tất cả thương hiệu', choices: (brands.data ?? []).map(brand => [brand, brand]) },
    { key: 'retailer', label: 'Nhà bán lẻ', empty: 'Tất cả cửa hàng', choices: stores.map(store => [store.code, store.label]) },
    { key: 'stock', label: 'Tình trạng hàng', empty: 'Tất cả trạng thái', choices: Object.entries(stockLabels) },
  ]

  return <aside id="catalog-filters" className={'catalog-filters panel' + (open ? ' is-open' : '')} aria-labelledby="catalog-filter-title">
    <div className="catalog-filter-heading">
      <h2 id="catalog-filter-title"><SlidersHorizontal size={18} aria-hidden="true" /> Bộ lọc</h2>
      {active && <button className="text-button" onClick={() => {
        setRange(['', ''])
        setRangeError(false)
        onClear()
      }}>Xóa bộ lọc</button>}
    </div>
    <div className="catalog-filter-fields">
      <label className="catalog-category-select">Danh mục
        <Select aria-label="Danh mục" value={category} onChange={event => onChange('category', event.target.value)}>
          <option value="">Tất cả linh kiện</option>
          {categories.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
        </Select>
      </label>
      {fields.map(field => <label key={field.key}>{field.label}
        <Select aria-label={field.label} value={search.get(field.key) || ''} onChange={event => onChange(field.key, event.target.value)}>
          <option value="">{field.empty}</option>
          {field.choices.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
        </Select>
      </label>)}
    </div>
    {(hasSocket || hasMemory || hasCapacity) && <fieldset className="catalog-filter-group catalog-technical-filters">
      <legend>Thông số kỹ thuật</legend>
      {hasSocket && <label>Socket<Select aria-label="Socket" value={search.get('socket') || ''} onChange={event => onChange('socket', event.target.value)}>
        <option value="">Tất cả socket</option>{sockets.map(socket => <option key={socket}>{socket}</option>)}
      </Select></label>}
      {hasMemory && <label>Chuẩn RAM<Select aria-label="Chuẩn RAM" value={search.get('ddr') || ''} onChange={event => onChange('ddr', event.target.value)}>
        <option value="">Tất cả chuẩn RAM</option>{['DDR3', 'DDR4', 'DDR5'].map(ddr => <option key={ddr}>{ddr}</option>)}
      </Select></label>}
      {hasCapacity && <label>{category === 'gpu' ? 'VRAM tối thiểu' : 'Dung lượng tối thiểu'}
        <Select aria-label={category === 'gpu' ? 'VRAM tối thiểu' : 'Dung lượng tối thiểu'} value={search.get('min_capacity') || ''} onChange={event => onChange('min_capacity', event.target.value)}>
          <option value="">Tất cả dung lượng</option>{capacity.map(size => <option key={size} value={size}>{size} GB</option>)}
        </Select>
      </label>}
    </fieldset>}
    <form onSubmit={applyPrice}>
      <fieldset className="catalog-filter-group">
        <legend>Khoảng giá</legend>
        <div className="catalog-range">
          {['Giá từ', 'Giá đến'].map((label, index) => <label key={label}>{label} (₫)
            <input aria-label={label + ' (₫)'} type="number" inputMode="numeric" min="0" max="10000000000" step="1"
              placeholder={index === 0 ? 'Tối thiểu' : 'Tối đa'} value={range[index]}
              aria-invalid={rangeError || undefined} aria-describedby={rangeError ? 'catalog-price-error' : undefined}
              onChange={event => {
                setRange(index === 0 ? [event.target.value, range[1]] : [range[0], event.target.value])
                setRangeError(false)
              }}/>
          </label>)}
        </div>
        {rangeError && <p className="catalog-price-error" id="catalog-price-error" role="alert">Giá tối đa phải lớn hơn hoặc bằng giá tối thiểu.</p>}
        <Button type="submit" className="catalog-price-submit">Áp dụng khoảng giá</Button>
      </fieldset>
    </form>
  </aside>
}

const factFields: Record<string, string[]> = {
  cpu: ['socket', 'cores', 'tdp_w'], gpu: ['vram_gb', 'length_mm', 'tdp_w'], mainboard: ['socket', 'ddr', 'chipset'],
  ram: ['capacity_gb', 'ddr', 'modules'], ssd: ['capacity_gb', 'interface', 'form_factor'], hdd: ['capacity_gb', 'interface', 'form_factor'],
  psu: ['wattage', 'efficiency', 'form_factor'], case: ['supported_form_factors', 'gpu_max_mm', 'cooler_max_mm'],
  cooler: ['type', 'radiator_mm', 'height_mm'], monitor: ['panel', 'resolution', 'refresh_hz'],
}
const factLabels: Record<string, string> = {
  socket: 'Socket', cores: 'Số nhân', tdp_w: 'Công suất', vram_gb: 'VRAM', length_mm: 'Chiều dài', ddr: 'Chuẩn RAM',
  chipset: 'Chipset', capacity_gb: 'Dung lượng', modules: 'Số thanh', interface: 'Giao tiếp', form_factor: 'Kích thước',
  wattage: 'Công suất', efficiency: 'Chứng nhận', supported_form_factors: 'Bo mạch', gpu_max_mm: 'Giới hạn GPU',
  cooler_max_mm: 'Giới hạn tản nhiệt', type: 'Loại', radiator_mm: 'Radiator', height_mm: 'Chiều cao', panel: 'Tấm nền',
  resolution: 'Độ phân giải', refresh_hz: 'Tần số quét',
}
const factUnits: Record<string, string> = {
  tdp_w: 'W', vram_gb: 'GB', length_mm: 'mm', capacity_gb: 'GB', wattage: 'W', gpu_max_mm: 'mm',
  cooler_max_mm: 'mm', radiator_mm: 'mm', height_mm: 'mm', refresh_hz: 'Hz',
}

function CatalogCard({ item, compared, onCompare, onAdd }: {
  item: Product
  compared: boolean
  onCompare: () => void
  onAdd: () => void
}) {
  const facts = (factFields[item.category] ?? []).flatMap(key => {
    const raw = item.specs[key]
    if (raw == null || raw === '' || typeof raw === 'boolean') return []
    const value = Array.isArray(raw) ? raw.join(', ') : key === 'interface' ? String(raw).toUpperCase() : String(raw)
    return value ? [{ key, value: factUnits[key] ? value + ' ' + factUnits[key] : value }] : []
  })
  const discount = item.discount_pct && item.discount_pct > 0 ? number(item.discount_pct) : null

  return <article className={'catalog-card' + (compared ? ' is-compared' : '')}>
    <div className="catalog-card-media">
      <ProductIcon product={item}/>
      <span>{labels[item.category]}</span>
    </div>
    <div className="catalog-card-content">
      {item.brand && <p className="catalog-card-brand">{item.brand}</p>}
      <h3><Link to={'/linh-kien/' + item.id} title={item.name}>{item.name}</Link></h3>
      {facts.length > 0 && <dl className="catalog-card-facts">
        {facts.map(({ key, value }) => <div key={key}><dt>{factLabels[key]}</dt><dd title={value}>{value}</dd></div>)}
      </dl>}
    </div>
    <div className="catalog-card-footer">
      <div className="catalog-card-price">
        {item.min_price !== null && <span className="catalog-price-caption">Giá thấp nhất</span>}
        <div className="catalog-price-line"><strong>{priceLabel(item)}</strong>
          {discount && <span className="catalog-discount" title="So với giá niêm yết đã ghi nhận">−{discount}%</span>}
        </div>
        {item.retailer_count > 0 && <span className="catalog-card-stores"><Store size={14} aria-hidden="true" /> {number(item.retailer_count)} cửa hàng có giá</span>}
      </div>
      <div className="catalog-card-actions">
        <Button size="icon" variant="secondary" onClick={onCompare} aria-pressed={compared}
          aria-label={'So sánh ' + item.name} title={compared ? 'Bỏ so sánh' : 'So sánh linh kiện'}><GitCompareArrows size={17} aria-hidden="true"/></Button>
        <Button size="icon" variant="secondary" onClick={onAdd}
          aria-label={'Thêm ' + item.name + ' vào cấu hình'} title="Thêm vào cấu hình"><Plus size={18} aria-hidden="true"/></Button>
      </div>
    </div>
  </article>
}

export function Catalog() {
  const [search, setSearch] = useSearchParams()
  const urlQuery = search.get('q') || ''
  const [q, setQ] = useState(urlQuery)
  const [layout, setLayout] = useState<'grid' | 'list'>('grid')
  const [filtersOpen, setFiltersOpen] = useState(false)
  const section = useRef<HTMLElement>(null)
  const query = useDebounced(q)
  const category = search.get('category') || ''
  const { compared, put, toggle } = useWorkspace()

  useEffect(() => { setQ(urlQuery) }, [urlQuery])
  useEffect(() => {
    if (query === q && query.trim() !== urlQuery) setSearch(updateSearch(search, 'q', query.trim()), { replace: true })
  }, [query]) // A debounced edit becomes a shareable URL.

  const listing = useGet<SearchResult>('/components?' + params({ ...Object.fromEntries(search), size: 24 }))
  const overview = useGet<Summary>('/analytics/summary')
  const stores = useGet<Retailer[]>('/retailers')
  const result = listing.data

  function change(key: string, value: string) {
    setSearch(updateSearch(search, key, value))
    if (key === 'page') section.current?.scrollIntoView({ block: 'start' })
  }

  function clear() {
    setQ('')
    const next = new URLSearchParams(search)
    filterKeys.forEach(key => next.delete(key))
    next.delete('page')
    setSearch(next)
  }

  const activeFilters = filterKeys.flatMap(key => {
    const value = search.get(key)
    if (!value) return []
    const chipText: Record<string, string> = {
      q: '“' + value + '”', category: labels[value] || value,
      retailer: stores.data?.find(store => store.code === value)?.label || value,
      stock: stockLabels[value as keyof typeof stockLabels] || value,
      min_capacity: 'Từ ' + number(Number(value)) + ' GB', min_price: 'Từ ' + money(Number(value)), max_price: 'Đến ' + money(Number(value)),
    }
    return [{ key, text: chipText[key] ?? value }]
  })

  return <div className="catalog-page">
    <header className="catalog-hero">
      <div className="catalog-hero-art" aria-hidden="true"/>
      <div className="catalog-hero-content">
        <h1>Danh mục linh kiện</h1>
        <p>Tra cứu thông số và so sánh giá theo cửa hàng.</p>
        {overview.data && <div className="catalog-hero-stats">
          <span><strong>{number(overview.data.components)}</strong> linh kiện</span>
          <span><strong>{number(overview.data.retailers)}</strong> nhà bán lẻ có giá</span>
        </div>}
      </div>
    </header>

    <nav className="catalog-categories" aria-label="Danh mục linh kiện">
      {[['', 'Tất cả'], ...categories].map(([code, label]) => {
        const count = code ? overview.data?.categories.find(group => group.code === code)?.count : overview.data?.components
        return <Link key={code} to={'?' + updateSearch(search, 'category', code)} aria-current={code === category ? 'true' : undefined}
          onClick={event => { if (code === category) event.preventDefault() }}>
          {code ? <CategoryIcon category={code} size={20}/> : <LayoutGrid size={19} aria-hidden="true"/>}
          <span>{label}</span>{count !== undefined && <small>{number(count)}</small>}
        </Link>
      })}
    </nav>

    <div className={'catalog-workspace' + (filtersOpen ? ' is-filter-open' : '')}>
      <div className="catalog-toolbar">
        <div className="catalog-search" role="search">
          <Search size={20} aria-hidden="true"/>
          <input aria-label="Tìm linh kiện" placeholder="Tìm tên hoặc mã model…" maxLength={125} value={q} onChange={event => setQ(event.target.value)}/>
          {q && <Button variant="quiet" size="icon" aria-label="Xóa từ khóa" onClick={() => { setQ(''); change('q', '') }}><X size={17} aria-hidden="true"/></Button>}
        </div>
        <div className="catalog-toolbar-actions">
          <Button className="catalog-filter-toggle" aria-controls="catalog-filters" aria-expanded={filtersOpen} onClick={() => setFiltersOpen(!filtersOpen)}>
            <SlidersHorizontal size={17} aria-hidden="true"/> Bộ lọc {activeFilters.length > 0 && <span className="catalog-filter-count">{activeFilters.length}</span>}
          </Button>
          <Select aria-label="Sắp xếp" value={search.get('sort') || 'featured'} onChange={event => change('sort', event.target.value)}>
            <option value="featured">Phù hợp</option><option value="price_asc">Giá tăng dần</option><option value="price_desc">Giá giảm dần</option>
            <option value="discount">Mức giảm giá</option><option value="name">Theo tên</option>
          </Select>
          <div className="segmented catalog-layout-toggle" role="group" aria-label="Kiểu hiển thị">
            <button aria-label="Dạng lưới" aria-pressed={layout === 'grid'} onClick={() => setLayout('grid')}><LayoutGrid size={18}/></button>
            <button aria-label="Dạng danh sách" aria-pressed={layout === 'list'} onClick={() => setLayout('list')}><List size={21}/></button>
          </div>
        </div>
      </div>

      <CatalogFilters search={search} stores={stores.data ?? []} open={filtersOpen} onChange={change} active={activeFilters.length > 0} onClear={clear}
        onRange={range => {
          const next = new URLSearchParams(search)
          priceKeys.forEach((key, index) => range[index] ? next.set(key, range[index]) : next.delete(key))
          next.delete('page')
          setSearch(next)
          setFiltersOpen(false)
        }}/>

      <section ref={section} className="catalog-results" aria-labelledby="catalog-results-title" aria-busy={listing.isFetching}>
        <div className="catalog-results-heading">
          <h2 id="catalog-results-title">{labels[category] || 'Tất cả linh kiện'}</h2>
          {result && <p aria-live="polite"><strong>{number(result.total)}</strong> kết quả</p>}
        </div>
        {activeFilters.length > 0 && <div className="catalog-active-filters" aria-label="Bộ lọc đang áp dụng">
          {activeFilters.map(filter => <button key={filter.key} aria-label={'Bỏ lọc ' + filter.text} onClick={() => {
            if (filter.key === 'q') setQ('')
            change(filter.key, '')
          }}>{filter.text}<X size={14} aria-hidden="true"/></button>)}
        </div>}
        {listing.isError ? <Failure error={listing.error}/> : result ? result.items.length ? <div className={'catalog-grid is-' + layout}>
          {result.items.map(item => <CatalogCard key={item.id} item={item} compared={compared.some(chosen => chosen.id === item.id)}
            onCompare={() => toggle(item)} onAdd={() => put(item)}/>)}
        </div> : <Empty title="Không tìm thấy linh kiện phù hợp.">{activeFilters.length > 0 && <Button onClick={clear}>Xóa bộ lọc</Button>}</Empty>
        : <div className={'catalog-grid is-' + layout} role="status" aria-label="Đang tải linh kiện">
          {[0, 1, 2].map(item => <div className="catalog-card catalog-placeholder skeleton" key={item} aria-hidden="true"><i/><i/><i/></div>)}
        </div>}
        {result && result.total > result.size && <nav className="catalog-pagination" aria-label="Phân trang linh kiện">
          <Button disabled={result.page === 1} onClick={() => change('page', String(result.page - 1))}><ChevronLeft size={17} aria-hidden="true"/> Trang trước</Button>
          <span>Trang <strong>{number(result.page)}</strong> / {number(Math.ceil(result.total / result.size))}</span>
          <Button disabled={result.page * result.size >= result.total} onClick={() => change('page', String(result.page + 1))}>Trang sau <ChevronRight size={17} aria-hidden="true"/></Button>
        </nav>}
      </section>
    </div>
  </div>
}
