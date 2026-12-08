import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowLeft, ArrowRight, BookOpen, BriefcaseBusiness, Building2, CalendarCheck, Check, ChevronDown,
  CircleCheck, CircleHelp, CircleX, ClipboardList, Clock3, Compass, ExternalLink, FileCheck2, FlaskConical,
  Globe, Hourglass, House, Info, LoaderCircle, MapPin, Menu, Minus, Plus, Search, Sparkles, UserRound, Wallet, X,
} from 'lucide-react'
import '@fontsource/tajawal/400.css'
import '@fontsource/tajawal/500.css'
import '@fontsource/tajawal/700.css'
import '@fontsource/tajawal/800.css'
import '@fontsource/tajawal/900.css'
import './styles.css'
import * as api from './api.js'
import { activityCopy } from './activity.js'
import { projectExamples } from './examples.js'
// Matching level actually used by the agent for the returned evidence (never chosen by the user).
const modes = { level_project: 'على مستوى المشروع (جهة واحدة)', level_service: 'على مستوى الخدمات (خيار لكل خدمة)' }
const projectTypes = {
  documentary: 'فيلم وثائقي', action_film: 'فيلم أكشن', film: 'فيلم', exhibition: 'معرض ثقافي',
  museum_exhibition: 'معرض متحفي', heritage_restoration: 'ترميم تراثي', music_production: 'إنتاج موسيقي',
  theatre_production: 'إنتاج مسرحي',
}
// Display labels for the canonical names in nasaq_contract/cities.py (the backend normalises the value).
const cities = {
  Riyadh: 'الرياض', Jeddah: 'جدة', Makkah: 'مكة المكرمة', Madinah: 'المدينة المنورة', Dammam: 'الدمام',
  Khobar: 'الخبر', Dhahran: 'الظهران', Taif: 'الطائف', Abha: 'أبها', Tabuk: 'تبوك', Hail: 'حائل',
  Buraydah: 'بريدة', Jazan: 'جازان', Najran: 'نجران', AlUla: 'العلا',
}
// Service labels come from GET /api/catalog (data/catalog/services.json): one source of truth.
let services = {}
const constraintLabels = { city: 'الموقع', budget: 'الميزانية', deadline: 'المهلة', availability: 'التوفّر', provider_type: 'نوع المزوّد' }
// A hard constraint only when the user stated it in the description (or kept it at review).
const providerTypes = { freelancer: 'ممارس مستقل', company: 'شركة أو جهة' }
// Short chip labels; the full explanation (check.note) goes to the tooltip and the details list.
const constraintStatuses = {
  budget: { met: 'عرض سعر', unknown: 'عرض سعر', failed: 'فوق الميزانية' },
  availability: { met: 'متاح', unknown: 'غير مؤكد', failed: 'يتأخر' },
  city: { met: 'يغطي المدينة', unknown: 'غير مؤكد', failed: 'خارج التغطية' },
  deadline: { met: 'ضمن المهلة', unknown: 'غير مؤكدة', failed: 'يتجاوز المهلة' },
  provider_type: { met: 'كما طلبت', unknown: 'غير مسجّل', failed: 'نوع مختلف' },
}
const resultStates = {
  completed: 'اكتملت المطابقة',
  partial_results: 'تطابق جزئي',
  no_suitable_match: 'لم نجد تطابقًا موثّقًا',
  needs_input: 'تحتاج المطابقة إلى توضيح',
  failed: 'توقفت المطابقة',
}
const arNumber = new Intl.NumberFormat('ar-SA', { maximumFractionDigits: 1 })
const arMoney = new Intl.NumberFormat('ar-SA', { maximumFractionDigits: 2 })
const arDays = new Intl.NumberFormat('ar-SA', { style: 'unit', unit: 'day', unitDisplay: 'long' })
const arRelative = new Intl.RelativeTimeFormat('ar-SA', { numeric: 'auto' })
const arMonth = new Intl.DateTimeFormat('ar-SA', { calendar: 'gregory', month: 'long', year: 'numeric', timeZone: 'UTC' })
const serviceLabel = code => services[code] || code
const constraintStatus = check => typeof check === 'string' ? check : check.status

function latestRun() {
  try {
    return localStorage.getItem('nasaq.latestRun')
  } catch {
    return null
  }
}

function Brand({ onClick }) {
  return (
    <button className="brand" type="button" onClick={onClick} aria-label="نسق، الصفحة الرئيسية">
      <span className="brand-mark"><i /><i /><i /><i /></span>
      <span>نسق<span className="brand-dot">.</span></span>
    </button>
  )
}

function Action({ children, icon: Icon = ArrowLeft, className = '', ...props }) {
  return <button className={`action ${className}`} {...props}>{children}<Icon size={18} aria-hidden="true" /></button>
}

function Progress({ stage, resultStatus }) {
  const steps = ['وصف المشروع', 'مراجعة الاحتياجات', 'نتائج المطابقة']
  const active = stage === 'results' || stage === 'saved' ? 2 : stage === 'review' ? 1 : 0
  return (
    <ol className="progress" aria-label="مراحل المطابقة">
      {steps.map((step, index) => {
        const done = index < active || (index === 2 && active === 2 && resultStatus === 'completed')
        return (
          <li key={step} className={done ? 'done' : index === active ? 'current' : ''}
              aria-current={index === active ? 'step' : undefined}>
            <span>{done ? <Check size={15} aria-label="اكتملت الخطوة" /> : arNumber.format(index + 1)}</span>
            <small>{step}</small>
          </li>
        )
      })}
    </ol>
  )
}

function Help({ close }) {
  const dialog = useRef(null)
  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])
  return (
    <dialog ref={dialog} className="help-dialog" onCancel={close} aria-labelledby="help-title">
      <button type="button" className="icon-button dialog-close" onClick={close} aria-label="إغلاق"><X size={20} /></button>
      <span className="accent-icon"><CircleHelp size={24} /></span>
      <h2 id="help-title">كيف يعمل نسق؟</h2>
      <ol>
        <li>اكتب وصف مشروعك الثقافي والخدمات التي تحتاجها.</li>
        <li>راجع الاحتياجات المقترحة واعتمد ما يدخل في نطاق العمل.</li>
        <li>قارن النتائج وأدلة الخبرة، ثم اختر الجهة المناسبة.</li>
      </ol>
    </dialog>
  )
}

function Home({ description, setDescription, submit, busy }) {
  return (
    <div className="home-grid">
      <section className="hero" aria-labelledby="home-title">
        <div className="hero-copy">
          <span className="eyebrow"><span /> للمشاريع الثقافية في السعودية</span>
          <h1 id="home-title">أهلًا بك في نسق<span>.</span></h1>
          <p>حدّد احتياجات مشروعك واعثر على الجهة أو المختص المناسب.</p>
        </div>
        <div className="hero-art" role="img" aria-label="رسم معماري لأفق الرياض وأشجار النخيل" />
      </section>

      <section className="start-card" aria-labelledby="start-title">
        <div className="accent-icon"><Sparkles size={23} /></div>
        <h2 id="start-title">ابدأ مشروعك</h2>
        <p className="subtle">صف فكرتك، وأضف المدينة والميزانية والموعد إذا كانت محددة.</p>
        <form onSubmit={submit}>
          <label htmlFor="description">وصف المشروع</label>
          <div className="textarea-wrap">
            <textarea id="description" value={description} onChange={event => setDescription(event.target.value)}
                      placeholder="مثال: أحتاج إلى مونتاج فيلم وثائقي في الرياض…" maxLength={2000} required disabled={busy} />
            <span className="counter">{arNumber.format(description.length)} / {arNumber.format(2000)}</span>
          </div>
          <fieldset className="examples">
            <legend>أمثلة جاهزة للتجربة</legend>
            <div>
              {projectExamples.map(({ label, description: example }) => (
                <button key={label} type="button" className="example-button" onClick={() => setDescription(example)} disabled={busy}>
                  {label}
                </button>
              ))}
            </div>
          </fieldset>
          <Action className="full-width" icon={busy ? LoaderCircle : ArrowLeft} disabled={busy || !description.trim()}>
            {busy ? 'جارٍ تحليل المشروع…' : 'حلّل مشروعي'}
          </Action>
        </form>
      </section>
    </div>
  )
}

function RequirementGroup({ title, description, icon: Icon, rows, selected, toggle, kind }) {
  if (!rows.length) return null
  return (
    <section className={`requirement-group ${kind}`}>
      <div className="section-heading"><span className="section-icon"><Icon size={20} /></span><div><h2>{title}</h2><p>{description}</p></div></div>
      <ul className="requirement-list">
        {rows.map((row) => {
          const active = selected.includes(row.code)
          const note = row.note?.trim()
          const noteId = note ? `requirement-${row.code}` : undefined
          return (
            <li key={row.code}>
              {row.state !== 'proposed' && row.state !== 'confirmed'
                ? <span className="chip">{kind === 'completed' && <Check size={16} />}{serviceLabel(row.code)}</span>
                : <button type="button" className={`chip ${active ? 'active' : ''}`} aria-pressed={active}
                          aria-describedby={noteId} onClick={() => toggle(row.code)}>
                    {active ? <Minus size={16} /> : <Plus size={16} />}{serviceLabel(row.code)}
                  </button>}
              {note && <p className="requirement-note" id={noteId}>{note}</p>}
              {row.evidence_quote && <p className="requirement-note">من وصفك «{row.evidence_quote}»</p>}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

const preferenceLabels = {
  end_to_end: 'ذكرت في وصفك أنك تريد جهة واحدة تتولى النطاق كاملًا، وسيلتزم الوكيل بذلك.',
  specialists: 'ذكرت في وصفك أنك تريد متخصصًا لكل خدمة، وسيلتزم الوكيل بذلك.',
}

function StrategyNote({ preference }) {
  return (
    <div className="strategy-note">
      {preference ? <UserRound size={17} aria-hidden="true" /> : <Building2 size={17} aria-hidden="true" />}
      <p>{preferenceLabels[preference]
        || 'يختار الوكيل جهة واحدة أو خيارًا لكل خدمة بحسب نطاق العمل والأدلة، ويذكر السبب في النتائج.'}</p>
    </div>
  )
}

function ProjectContext({ proposal, projectType, setProjectType, providerType, setProviderType, busy }) {
  const [editingType, setEditingType] = useState(false)
  const { project_type: type, project_type_label_ar: typeLabel, city, budget_sar: budget, deadline_days: deadline,
    start_in_days: start, start_month: month, duration_minutes: runtime } = proposal
  const startTiming = start != null ? arRelative.format(start, 'day')
    : month ? arMonth.format(new Date(`${month}-01T00:00:00Z`)) : null
  const knownLabel = Object.hasOwn(projectTypes, type) ? projectTypes[type] : 'مشروع ثقافي'
  const types = type ? { ...projectTypes, [type]: typeLabel || knownLabel } : projectTypes
  const facts = [
    ['المدينة', Object.hasOwn(cities, city) ? cities[city] : city],
    ['الميزانية', budget != null && `${arMoney.format(budget)} ريال`],
    ['موعد البدء', startTiming],
    ['مهلة الإنجاز', deadline != null && arDays.format(deadline)],
    ['مدة المحتوى', runtime != null && `${arNumber.format(runtime)} دقيقة`],
  ].filter(([, value]) => value)

  const heading = projectType && projectType !== type ? 'تفاصيل المشروع' : 'ما فهمه نسق من وصفك'
  return (
    <section className="project-context" aria-labelledby="project-context-heading">
      <h2 id="project-context-heading">{heading}</h2>
      <dl>
        <div>
          <dt>نوع المشروع</dt>
          <dd className="project-type">
            {editingType || !projectType ? (
              <>
                <select id="project-type" aria-label="نوع المشروع" value={projectType} disabled={busy}
                        required onChange={event => {
                          setProjectType(event.target.value)
                          setEditingType(false)
                        }}>
                  <option value="" disabled>اختر نوع المشروع</option>
                  {Object.entries(types).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
                </select>
                {editingType && <button type="button" className="text-button" disabled={busy}
                                        onClick={() => setEditingType(false)}>إلغاء التعديل</button>}
              </>
            ) : (
              <>
                <span>{types[projectType]}</span>
                <button type="button" className="text-button" disabled={busy}
                        aria-label="تعديل نوع المشروع" onClick={() => setEditingType(true)}>تعديل</button>
              </>
            )}
          </dd>
        </div>
        {facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
        {proposal.required_provider_type && (
          <div>
            <dt>نوع المزوّد</dt>
            <dd className="project-type">
              {providerType ? (
                <>
                  <span>{providerTypes[providerType]} فقط</span>
                  <button type="button" className="text-button" disabled={busy}
                          onClick={() => setProviderType(null)}>إزالة الشرط</button>
                </>
              ) : (
                <>
                  <span>بلا شرط</span>
                  <button type="button" className="text-button" disabled={busy}
                          onClick={() => setProviderType(proposal.required_provider_type)}>إعادة الشرط</button>
                </>
              )}
            </dd>
            {providerType && proposal.required_provider_type_quote && (
              <p className="requirement-note">من وصفك «{proposal.required_provider_type_quote}»</p>
            )}
          </div>
        )}
      </dl>
    </section>
  )
}

// Services the user asked for start selected (they can untick); agent suggestions start unselected.
function defaultSelection(requirements) {
  return requirements
    .filter(row => row.state === 'confirmed' || (row.origin === 'explicit' && row.state === 'proposed'))
    .map(row => row.code)
}

function Review({ proposal, selected, toggle, projectType, setProjectType, providerType, setProviderType,
  supportedOnly, setSupportedOnly, editDescription, submit, busy }) {
  const unmapped = proposal.unmapped_requirements || []
  const decided = !unmapped.length || supportedOnly
  const selectable = proposal.requirements.filter(row => ['proposed', 'confirmed'].includes(row.state))
  const requested = selectable.filter(row => row.origin === 'explicit')
  const inferred = selectable.filter(row => row.origin === 'inferred')
  const completed = proposal.requirements.filter(row => row.state === 'completed')
  const excluded = proposal.requirements.filter(row => row.state === 'excluded')
  const conditional = proposal.requirements.filter(row => row.state === 'conditional')

  return (
    <>
      <div className="page-heading">
        <span className="accent-icon"><ClipboardList size={24} /></span>
        <h1>احتياجات مشروعك<span>.</span></h1>
        <p>راجع المقترح واعتمد الخدمات التي تريد البحث عنها.</p>
      </div>
      <form className="review-layout" onSubmit={submit}>
        <div className="review-sections">
          <ProjectContext proposal={proposal} projectType={projectType} setProjectType={setProjectType}
                          providerType={providerType} setProviderType={setProviderType} busy={busy} />
          {proposal.clarifying_question && (
            <div className="notice"><Info size={20} /><div><p>{proposal.clarifying_question}</p>
              <p>للإجابة أضف التوضيح إلى الوصف، ثم أعد التحليل.{' '}
                <button type="button" className="text-button" disabled={busy} onClick={editDescription}>تعديل الوصف</button></p>
            </div></div>
          )}
          <RequirementGroup title="ذكرتها في طلبك" description="محددة تلقائيًا لأنك ذكرتها. ألغِ تحديد ما لا تريده."
                            icon={ClipboardList} rows={requested} selected={selected} toggle={toggle} kind="explicit" />
          <RequirementGroup title="اقترحها الوكيل" description="حدّد ما تريد إضافته إلى البحث."
                            icon={Sparkles} rows={inferred} selected={selected} toggle={toggle} kind="inferred" />
          <RequirementGroup title="أعمال مكتملة" description="تُستبعد من نطاق البحث."
                            icon={FileCheck2} rows={completed} selected={selected} toggle={toggle} kind="completed" />
          <RequirementGroup title="خارج نطاق العمل" description="خدمات استبعدتها من طلبك."
                            icon={X} rows={excluded} selected={selected} toggle={toggle} kind="excluded" />
          <RequirementGroup title="خدمات مشروطة" description="أضفها إلى الوصف إن تحقق الشرط."
                            icon={Clock3} rows={conditional} selected={selected} toggle={toggle} kind="conditional" />
          {unmapped.length > 0 && (
            <section className="requirement-group unmapped">
              <div className="section-heading"><span className="section-icon"><Info size={20} /></span><div>
                <h2>طلبات خارج دليل الخدمات</h2>
                <p>لا يوجد لها رمز في الدليل، فلا يستطيع نسق البحث عن مزوّدين لها.</p></div></div>
              <ul className="requirement-list">{unmapped.map(quote => <li key={quote}><span className="chip">«{quote}»</span></li>)}</ul>
              <label className="decision">
                <input type="checkbox" checked={supportedOnly} disabled={busy}
                       onChange={event => setSupportedOnly(event.target.checked)} />
                <span>ابحث عن الخدمات المدعومة فقط، وأبقِ هذه الطلبات ظاهرة في النتائج دون مزوّدين.</span>
              </label>
              <p className="requirement-note">أو <button type="button" className="text-button" disabled={busy}
                onClick={editDescription}>عدّل الوصف</button> وأعد التحليل.</p>
            </section>
          )}
          {!requested.length && !inferred.length && (
            <div className="notice"><Info size={20} /><p>أضف الخدمات المطلوبة إلى وصف المشروع، ثم أعد التحليل.</p></div>
          )}
        </div>
        <aside className="review-options">
          <h2>طريقة البحث</h2>
          <StrategyNote preference={proposal.user_delivery_preference} />
          {!decided && <p className="requirement-note">قرّر أولًا ما يحدث للطلبات الخارجة عن الدليل.</p>}
          <Action className="full-width" icon={busy ? LoaderCircle : ArrowLeft} disabled={busy || !selected.length || !projectType || !decided}>
            {busy ? 'جارٍ البحث عن المزوّدين…' : 'تأكيد وابدأ البحث'}
          </Action>
        </aside>
      </form>
    </>
  )
}

function ProviderIcon({ type }) {
  const Icon = type === 'primary' ? Sparkles : Building2
  return <span className={`provider-icon ${type === 'primary' ? 'primary' : ''}`}><Icon size={24} /></span>
}

const constraintIcons = { budget: Wallet, availability: CalendarCheck, deadline: Hourglass, city: MapPin, provider_type: UserRound }
// Plain words for an ordinary user, not contract jargon.
const statusMarks = {
  met: { icon: CircleCheck, label: 'مناسب' },
  failed: { icon: CircleX, label: 'غير مناسب' },
  unknown: { icon: CircleHelp, label: 'يحتاج تأكيدًا' },
}
const SEVERITY = { failed: 0, unknown: 1, met: 2 }
const CONSTRAINT_ORDER = ['provider_type', 'budget', 'availability', 'deadline', 'city']

// Budget is never shown as "met": a recorded minimum price is an estimate, so it needs a quote.
const chipStyle = (name, status) => (name === 'budget' && status === 'met' ? 'unknown' : status)

const arCompact = new Intl.NumberFormat('ar-SA', { notation: 'compact', maximumFractionDigits: 1 })
const arDate = new Intl.DateTimeFormat('ar-SA', { calendar: 'gregory', day: 'numeric', month: 'long', timeZone: 'Asia/Riyadh' })
const sar = value => `${arCompact.format(value)} ريال`
const dateIn = days => arDate.format(new Date(Date.now() + days * 86400000))
const monthLabel = ym => arMonth.format(new Date(`${ym}-01T00:00:00Z`))
const pct = (value, max) => `${Math.max(0, Math.min(100, (value / max) * 100))}%`

function TileHeader({ name, style }) {
  const Icon = constraintIcons[name]
  const { icon: Mark, label: generic } = statusMarks[style] || statusMarks.unknown
  // Budget wording: an estimate is never "met", so say what the user must do.
  const label = name === 'budget' ? (style === 'failed' ? 'فوق الميزانية' : 'يحتاج عرض سعر') : generic
  return (
    <div className="tile-head">
      <Icon size={16} aria-hidden="true" />
      <span>{constraintLabels[name]}</span>
      <span className={`tile-mark ${style}`}><Mark size={14} aria-hidden="true" /> {label}</span>
    </div>
  )
}

// Two labelled bars on one scale: the user reads both values without a legend.
function CompareBars({ rows, label }) {
  const max = Math.max(...rows.map(row => row.value)) || 1
  return (
    <div className="compare" role="img" aria-label={label}>
      {rows.map(row => (
        <div className="compare-row" key={row.name}>
          <span className="compare-name">{row.name}</span>
          <span className="compare-track"><span className={`compare-fill ${row.tone}`} style={{ width: pct(row.value, max) }} /></span>
          <b className="compare-value">{row.text}</b>
        </div>
      ))}
    </div>
  )
}

// Price: the provider's recorded minimum (always an estimate) against the user's budget.
function BudgetVisual({ values }) {
  const { budget_sar: budget, minimum_price_sar: price, price_status: priceStatus } = values
  if (price == null) {
    return <p className="tile-caption">لا يوجد سعر مسجّل{priceStatus === 'quote_required' ? ' · يتطلب عرض سعر' : ''}</p>
  }
  if (budget == null) {
    return <p className="tile-caption">يبدأ من <b>{sar(price)}</b> تقديريًا · الميزانية الكلية لا تُقسَّم على الخدمات</p>
  }
  const over = price > budget
  return (
    <>
      <CompareBars label={`أقل سعر للجهة ${sar(price)}، وميزانيتك ${sar(budget)}`} rows={[
        { name: 'أقل سعر للجهة', value: price, text: sar(price), tone: over ? 'failed' : 'estimate' },
        { name: 'ميزانيتك', value: budget, text: sar(budget), tone: 'limit' },
      ]} />
      <p className="tile-caption">
        {over ? <>أعلى من ميزانيتك بـ<b>{sar(price - budget)}</b></> : <>أقل من ميزانيتك بـ<b>{sar(budget - price)}</b> تقديريًا · السعر النهائي يحتاج عرضًا</>}
      </p>
    </>
  )
}

// Availability: project start vs the date the provider is free, as two dates on one line.
function AvailabilityVisual({ values, status }) {
  const { start_in_days: start, start_month: month, available_from_days: from } = values
  if (from == null) return <p className="tile-caption">لا توجد بيانات توفّر مسجّلة</p>
  const startText = start != null ? dateIn(start) : month ? monthLabel(month) : null
  const gap = start != null ? start - from : null
  return (
    <>
      {/* points are shown in time order (RTL: earliest on the right) */}
      <div className="timeline" aria-hidden="true">
        <span className={`tl-point provider ${status}`} style={{ order: gap != null && gap < 0 ? 2 : 0 }}><i />متاحة<b>{dateIn(from)}</b></span>
        <span className="tl-line" style={{ order: 1 }} />
        <span className="tl-point project" style={{ order: gap != null && gap < 0 ? 0 : 2 }}><i />بدء مشروعك<b>{startText || 'غير محدد'}</b></span>
      </div>
      <p className="tile-caption">
        {gap == null ? 'موعد البدء غير محدد، فلا يمكن الحكم'
          : gap >= 0 ? <>متاحة قبل البدء بـ<b>{arDays.format(gap)}</b></>
          : <>تتأخر عن موعد البدء <b>{arDays.format(-gap)}</b></>}
      </p>
    </>
  )
}

// Deadline: the provider's recorded lead time against the user's deadline.
function DeadlineVisual({ values }) {
  const { deadline_days: deadline, lead_time_days: lead } = values
  if (lead == null) return <p className="tile-caption">مدة التنفيذ غير مسجّلة</p>
  if (deadline == null) return <p className="tile-caption">مدة التنفيذ <b>{arDays.format(lead)}</b> · لم تحدد مهلة</p>
  const over = lead > deadline
  return (
    <>
      <CompareBars label={`مدة التنفيذ ${arDays.format(lead)}، ومهلتك ${arDays.format(deadline)}`} rows={[
        { name: 'مدة التنفيذ', value: lead, text: arDays.format(lead), tone: over ? 'failed' : 'met' },
        { name: 'مهلتك', value: deadline, text: arDays.format(deadline), tone: 'limit' },
      ]} />
      <p className="tile-caption">{over ? <>تتجاوز مهلتك بـ<b>{arDays.format(lead - deadline)}</b></> : <>تنتهي قبل مهلتك بـ<b>{arDays.format(deadline - lead)}</b></>}</p>
    </>
  )
}

function CityVisual({ values, status }) {
  const { project_city: project, provider_city: provider } = values
  const label = city => (city ? cities[city] || city : 'غير محدد')
  const same = project && provider && project === provider
  return (
    <>
      <div className="city-row">
        <span><MapPin size={14} aria-hidden="true" /> مشروعك <b>{label(project)}</b></span>
        <span className="city-arrow" aria-hidden="true">←</span>
        <span><Building2 size={14} aria-hidden="true" /> مقر الجهة <b>{label(provider)}</b></span>
      </div>
      <p className="tile-caption">
        {status === 'met' ? (same ? 'في نفس المدينة' : 'تعلن الجهة تغطية مدينتك')
          : status === 'failed' ? 'خارج نطاق تغطية الجهة' : 'تغطية المدينة غير مؤكدة'}
      </p>
    </>
  )
}

function ProviderTypeVisual({ values, status }) {
  const { required_provider_type: required, provider_type: actual } = values
  return (
    <>
      <div className="city-row">
        <span><UserRound size={14} aria-hidden="true" /> طلبت <b>{providerTypes[required] || 'غير محدد'}</b></span>
        <span className="city-arrow" aria-hidden="true">←</span>
        <span><Building2 size={14} aria-hidden="true" /> المسجّل <b>{providerTypes[actual] || 'غير مسجّل'}</b></span>
      </div>
      <p className="tile-caption">
        {status === 'met' ? 'يطابق شرطك' : status === 'failed' ? 'لا يطابق شرطك' : 'نوع الجهة غير مسجّل في الدليل'}
      </p>
    </>
  )
}

const constraintVisuals = { budget: BudgetVisual, availability: AvailabilityVisual, deadline: DeadlineVisual, city: CityVisual, provider_type: ProviderTypeVisual }

function ConstraintTile({ name, check, values }) {
  if (!check) return null
  const status = constraintStatus(check)
  const style = chipStyle(name, status)
  const Visual = constraintVisuals[name]
  return (
    <li className={`tile ${style}`} data-constraint={name} title={check.note || undefined}>
      <TileHeader name={name} style={style} />
      <Visual values={values || {}} status={status} />
    </li>
  )
}

// One plain sentence per constraint, with the number that matters.
function constraintSummary(name, status, v) {
  const city = c => (c ? cities[c] || c : '')
  if (name === 'budget') {
    if (status === 'failed' && v.minimum_price_sar != null && v.budget_sar != null) return `أعلى من ميزانيتك بـ${sar(v.minimum_price_sar - v.budget_sar)}`
    if (status === 'failed') return 'السعر أعلى من ميزانيتك'
    if (v.minimum_price_sar != null) return `السعر يحتاج عرضًا · يبدأ من ${sar(v.minimum_price_sar)}`
    return 'السعر يحتاج عرضًا'
  }
  if (name === 'availability') {
    const gap = v.start_in_days != null && v.available_from_days != null ? v.start_in_days - v.available_from_days : null
    if (status === 'failed') return gap != null ? `تتأخر عن موعدك ${arDays.format(-gap)}` : 'تتأخر عن موعد البدء'
    if (status === 'met') return gap != null && gap > 0 ? `متاحة قبل موعدك بـ${arDays.format(gap)}` : 'متاحة في موعدك'
    return 'التوفر يحتاج تأكيدًا'
  }
  if (name === 'deadline') {
    const gap = v.deadline_days != null && v.lead_time_days != null ? v.deadline_days - v.lead_time_days : null
    if (status === 'failed') return gap != null ? `تتجاوز المهلة بـ${arDays.format(-gap)}` : 'تتجاوز المهلة'
    if (status === 'met') return gap != null && gap > 0 ? `تنجز قبل المهلة بـ${arDays.format(gap)}` : 'تنجز ضمن المهلة'
    return 'مدة التنفيذ تحتاج تأكيدًا'
  }
  if (name === 'provider_type') {
    const wanted = providerTypes[v.required_provider_type] || 'النوع المطلوب'
    if (status === 'met') return `${wanted} كما طلبت`
    if (status === 'failed') return `ليست ${wanted}`
    return 'نوع الجهة يحتاج تأكيدًا'
  }
  if (status === 'failed') return `لا تغطي ${city(v.project_city) || 'مدينة المشروع'}`
  if (status === 'met') return v.provider_city && v.provider_city === v.project_city ? `في ${city(v.project_city)}` : `تغطي ${city(v.project_city) || 'مدينتك'}`
  return 'تغطية المدينة تحتاج تأكيدًا'
}

function ConstraintSummary({ checks, values }) {
  const items = CONSTRAINT_ORDER.filter(name => checks[name])
    .map(name => ({ name, status: constraintStatus(checks[name]) }))
    .map(item => ({ ...item, style: chipStyle(item.name, item.status) }))
    .sort((a, b) => SEVERITY[a.style] - SEVERITY[b.style])
  if (!items.length) return null
  return (
    <ul className="summary-line" aria-label="ملخص القيود">
      {items.map(({ name, status, style }) => {
        const { icon: Mark, label } = statusMarks[style] || statusMarks.unknown
        return (
          <li key={name} className={style} title={checks[name].note || undefined}>
            <Mark size={15} aria-label={label} />
            <span>{constraintSummary(name, status, values || {})}</span>
          </li>
        )
      })}
    </ul>
  )
}

function ConstraintTiles({ checks, values, only }) {
  const names = CONSTRAINT_ORDER.filter(name => checks[name] && (!only || only.includes(name)))
  if (!names.length) return null
  return (
    <ul className="tiles" aria-label="تفاصيل القيود">
      {names.map(name => <ConstraintTile key={name} name={name} check={checks[name]} values={values} />)}
    </ul>
  )
}

function SourceBadge({ provider }) {
  if (provider.is_synthetic_demo !== false) {
    return (
      <p className="source-badge synthetic" title="سجل خيالي أُنشئ للتجربة، ولا يمثل جهة حقيقية.">
        <FlaskConical size={15} aria-hidden="true" /> بيانات تجريبية
      </p>
    )
  }
  return (
    <p className="source-badge public" title="جهة حقيقية من مصدر عام. المعلومات منشورة ذاتيًا ولم يتحقق منها نسق، والسعر والتوفر يحتاجان تواصلًا مباشرًا.">
      <Globe size={15} aria-hidden="true" /> مصدر عام · غير موثّق
      {provider.source_url && <a href={provider.source_url} target="_blank" rel="noopener noreferrer">المصدر <ExternalLink size={13} aria-hidden="true" /></a>}
    </p>
  )
}

// The fit score ranks candidates for the same service; it is not a probability. A lone candidate, or
// candidates with equal scores, gain nothing from the number, so the header shows it only when it differs.
function scoreSeparates(rows, row) {
  const peers = rows.filter(other => other.target_service_code === row.target_service_code
    && typeof other.technical_fit_score === 'number')
  return new Set(peers.map(other => other.technical_fit_score)).size > 1
}

const scoreText = score => `${arNumber.format(Math.round(score * 100))} من ١٠٠`

function ProviderCard({ provider, hasComparison, onSelect, showScore }) {
  const primary = provider.recommendation_type === 'primary'
  const score = provider.technical_fit_score
  const closest = provider.target_service_code
    ? `الأقرب لخدمة ${serviceLabel(provider.target_service_code)}`
    : 'الأقرب بحسب البيانات'
  const role = primary
    ? (hasComparison || provider.target_service_code ? closest : 'مطابقة أساسية')
    : `خيار إضافي للمقارنة${provider.target_service_code ? ` · ${serviceLabel(provider.target_service_code)}` : ''}`
  const coverage = provider.covered_service_codes || []
  const evidence = provider.refs_evidence || []
  const evidenceDetails = provider.portfolio_evidence || []
  const checks = provider.constraint_checks || {}
  const failsConstraint = Object.values(checks).some(check => constraintStatus(check) === 'failed')
  const evidenceReason = provider.reasons?.find(reason => (
    evidenceDetails.some(work => reason.includes(`«${work.title}»`))
  ))
  const reason = evidenceReason || (evidenceDetails[0] && `من الأعمال السابقة «${evidenceDetails[0].title}»`)
  return (
    <article className={`provider-card ${primary ? 'primary' : ''}`}>
      <div className="provider-heading">
        <ProviderIcon type={provider.recommendation_type} />
        <div><h2>{provider.name}</h2><p>{role}</p></div>
        {showScore && typeof score === 'number' && <span className="score">الملاءمة {scoreText(score)}</span>}
      </div>
      <SourceBadge provider={provider} />
      {reason && <div className="match-reason"><h3>لماذا هذا الترشيح؟</h3><p>{reason}</p></div>}
      {provider.difference_note && <p className="option-comparison">{provider.difference_note}</p>}
      {coverage.length > 0 && <ul className="service-list" aria-label="الخدمات المغطاة">{coverage.map(code => <li key={code}>{serviceLabel(code)}</li>)}</ul>}
      {provider.gap_service_codes?.length > 0 && <p className="gap-text">خدمات غير مغطاة · {provider.gap_service_codes.map(serviceLabel).join('، ')}</p>}
      <ConstraintSummary checks={checks} values={provider.constraint_values} />
      {/* A chart appears up front only where something is wrong; everything else is on demand. */}
      <ConstraintTiles checks={checks} values={provider.constraint_values}
                       only={CONSTRAINT_ORDER.filter(name => checks[name] && constraintStatus(checks[name]) === 'failed')} />
      <details>
        <summary>الأرقام والأدلة <ChevronDown size={16} aria-hidden="true" /></summary>
        <ConstraintTiles checks={checks} values={provider.constraint_values} />
        {provider.score_criteria?.length > 0 && (
          <div className="evidence">
            <strong>معايير الملاءمة الفنية{typeof score === 'number' && ` · المجموع ${scoreText(score)}`}</strong>
            <p className="subtle">ترتيب نسبي بين المرشحين وفق أوزان معلنة، وليس احتمال نجاح.</p>
            <ul className="detail-list">
              {provider.score_criteria.map(item => (
                <li key={item.label_ar}>{item.label_ar} · {arNumber.format(item.points)} من {arNumber.format(item.weight * 100)} نقطة
                  {item.note_ar && <p>{item.note_ar}</p>}
                </li>
              ))}
            </ul>
          </div>
        )}
        {evidenceDetails.length > 0 && (
          <div className="evidence">
            <strong>أعمال سابقة في الدليل</strong>
            <ul className="detail-list">
              {evidenceDetails.map(work => (
                <li key={work.id}>{work.title}{work.year && ` · ${arNumber.format(work.year)}`}
                  {work.scope_ar && <p>{work.scope_ar}</p>}
                  {work.source_url && <p><a href={work.source_url} target="_blank" rel="noopener noreferrer">مصدر العمل (منشور ذاتيًا)</a></p>}
                </li>
              ))}
            </ul>
          </div>
        )}
        {evidence.length > 0 && <p className="evidence">مراجع الأعمال <bdi>{evidence.join('، ')}</bdi></p>}
      </details>
      {failsConstraint
        ? <p className="gap-text">هذا البديل لا يستوفي أحد قيود المشروع.</p>
        : <Action className={primary ? 'full-width' : 'full-width secondary'} type="button" onClick={() => onSelect(provider)}>
            {primary ? 'اختيار هذه الجهة' : 'اختيار هذا البديل'}
          </Action>}
    </article>
  )
}

const activityStates = {
  completed: { icon: Check, label: 'مكتمل', style: 'complete' },
  success: { icon: Check, label: 'مكتمل', style: 'complete' },
  failed: { icon: X, label: 'فشل', style: 'failed' },
  waiting: { icon: Clock3, label: 'قيد الانتظار', style: 'waiting' },
}
const unknownActivity = { icon: Info, label: 'الحالة غير محددة', style: 'unknown' }

function ActivityEvent({ event, resultStatus }) {
  const [title, detail] = activityCopy(event, resultStatus)
  const { icon: Icon, label, style } = activityStates[event.status] || unknownActivity
  return (
    <li>
      <span className={`event-dot ${style}`} role="img" aria-label={label} title={label}>
        <Icon size={13} aria-hidden="true" />
      </span>
      <div><p>{title}</p>{detail && <p className="event-detail">{detail}</p>}</div>
    </li>
  )
}

function strategySummary(strategy) {
  if (!strategy) return null
  if (strategy.strategy_source === 'user_preference') return 'التزم الوكيل بطريقة التنفيذ التي ذكرتها في وصفك.'
  if (strategy.replanned) return 'جرّب الوكيل طريقتي البحث لأن أدلة الأولى لم تكفِ، واعتمد الأقوى أدلةً.'
  return null
}

const explanationSteps = {
  select_matching_strategy: 'سبب اختيار طريقة البحث',
  switch_strategy: 'سبب تغيير طريقة البحث',
  finish_matching: 'سبب الاكتفاء بالنتيجة',
}

function AgentExplanations({ strategy }) {
  const items = (strategy?.agent_explanations || []).filter(item => item?.text_ar)
  if (!items.length) return null
  return (
    <aside className="agent-explanation" aria-label="شرح الوكيل بكلماته">
      <p className="agent-explanation-label"><Sparkles size={16} aria-hidden="true" /> شرح الوكيل بكلماته · نص مولَّد آليًا وغير متحقق منه</p>
      {items.map((item, index) => (
        <p key={index}><strong>{explanationSteps[item.step] || 'شرح'}:</strong> {item.text_ar}</p>
      ))}
    </aside>
  )
}

// What the stored scope holds beyond the matched services, so the result never hides part of the request.
function ScopeNotes({ result }) {
  const unmapped = result.unmapped_requirements || []
  const required = result.required_provider_type
  if (!unmapped.length && !required) return null
  return (
    <div className="notice compact"><Info size={17} aria-hidden="true" /><div>
      {unmapped.length > 0 && <p>طلبات لم يُبحث لها لأنها خارج دليل الخدمات، باختيارك عند الاعتماد: {unmapped.map(item => `«${item.text}»`).join('، ')}.</p>}
      {required && <p>اشترطتَ {providerTypes[required]}؛ لا يُرشَّح من سُجّل بنوع آخر.</p>}
    </div></div>
  )
}

function Results({ result, onSelect, revisit, newProject, canReview, retry, busy }) {
  const recommendations = result.recommendations || []
  const serviceLevel = result.mode_matching === 'level_service'
  const covered = new Set(recommendations.filter(row => row.recommendation_type === 'primary').map(row => row.target_service_code))
  const uncovered = serviceLevel
    ? (result.confirmed_requirements || []).map(row => row.service_code).filter(code => !covered.has(code))
    : []
  return (
    <>
      <div className="page-heading">
        <span className="accent-icon"><Search size={24} /></span>
        <h1>نتائج المطابقة<span>.</span></h1>
        <p>{resultStates[result.status_run] || 'نتيجة البحث'}{modes[result.mode_matching] ? ` · ${modes[result.mode_matching]}` : ''}</p>
        {strategySummary(result.strategy) && <p className="subtle">{strategySummary(result.strategy)}</p>}
      </div>
      <ScopeNotes result={result} />
      {serviceLevel && recommendations.length > 0 && (
        <p className="notice compact"><Info size={17} aria-hidden="true" /> الخيارات لكل خدمة مستقلة، وليست فريقًا متعاقدًا أو منسّقًا.
          {uncovered.length > 0 && ` خدمات بلا مرشح موثّق: ${uncovered.map(serviceLabel).join('، ')}.`}</p>
      )}
      <div className="results-layout">
        <section className="provider-list" aria-label="الجهات المقترحة">
          {result.status_run === 'failed' && (
            <div className="notice"><Info size={20} /><div><h2>توقفت المطابقة</h2>
              <p>{result.stop_reason_ar || 'تعذّر إكمال المطابقة.'} احتياجاتك المعتمدة محفوظة.</p>
              {canReview && <Action className="secondary" onClick={retry} disabled={busy} icon={busy ? LoaderCircle : ArrowLeft}>
                {busy ? 'جارٍ إعادة المحاولة…' : 'إعادة المحاولة'}</Action>}
            </div></div>
          )}
          {result.status_run === 'no_suitable_match' && recommendations.length > 0 && (
            <div className="notice"><Info size={20} /><div><h2>لم نجد تطابقًا موثّقًا</h2><p>راجع قيود البدائل قبل الاختيار.</p></div></div>
          )}
          {recommendations.length
            ? recommendations.map(row => (
                <ProviderCard key={`${row.provider_id}-${row.target_service_code}`} provider={row} onSelect={onSelect}
                  showScore={scoreSeparates(recommendations, row)}
                  hasComparison={recommendations.some(option => option.recommendation_type === 'alternative'
                    && option.target_service_code === row.target_service_code)} />
              ))
            : result.status_run !== 'failed' && <div className="empty-state"><span className="accent-icon"><Search size={24} /></span>
                <h2>{resultStates[result.status_run] || 'لا توجد نتائج'}</h2>
                <p>{result.stop_reason_ar || 'بإمكانك مراجعة احتياجاتك أو بدء مشروع جديد.'}</p>
                <Action className="secondary" onClick={canReview ? revisit : newProject}>
                  {canReview ? 'مراجعة الاحتياجات' : 'مشروع جديد'}
                </Action>
              </div>}
        </section>
        <aside className="activity">
          <h2><Compass size={21} aria-hidden="true" /> ماذا فعل الوكيل؟</h2>
          {result.is_simulated === true && <p className="notice compact"><Info size={17} /> قرارات الوكيل في هذا التشغيل محاكاة (نموذج اختبار)، وليست نموذجًا لغويًا حيًا.</p>}
          <AgentExplanations strategy={result.strategy} />
          <ol>
            {(result.events || []).map(event => (
              <ActivityEvent key={event.sequence} event={event} resultStatus={result.status_run} />
            ))}
          </ol>
          {recommendations.length > 0 && canReview && (
            <button type="button" className="text-button" onClick={revisit}><ArrowRight size={16} aria-hidden="true" /> تعديل البحث</button>
          )}
        </aside>
      </div>
    </>
  )
}

function Saved({ provider, returnToResults, newProject }) {
  return (
    <section className="saved-card">
      <div className="success-mark"><Check size={38} strokeWidth={2.5} /></div>
      <h1>تم اختيار الجهة<span>.</span></h1>
      <p className="subtle">اختيارك محفوظ في هذه الجلسة. يمكنك الرجوع للنتائج ومراجعة الأدلة.</p>
      <div className="saved-provider"><ProviderIcon type={provider.recommendation_type} /><div><h2>{provider.name}</h2>
        <p>{provider.covered_service_codes?.map(serviceLabel).join('، ')}</p></div></div>
      <Action className="full-width" onClick={returnToResults}>العودة إلى النتائج</Action>
      <button className="text-button new-project" type="button" onClick={newProject}><Plus size={17} /> مشروع جديد</button>
    </section>
  )
}

function App() {
  const [stage, setStage] = useState('home')
  const [description, setDescription] = useState('')
  const [proposal, setProposal] = useState(null)
  const [selected, setSelected] = useState([])
  const [, setCatalogVersion] = useState(null)
  const [projectType, setProjectType] = useState('')
  const [providerType, setProviderType] = useState(null)
  const [supportedOnly, setSupportedOnly] = useState(false)
  const [result, setResult] = useState(null)
  const [provider, setProvider] = useState(null)
  const [runId, setRunId] = useState(latestRun)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [help, setHelp] = useState(false)
  const [menu, setMenu] = useState(false)
  const main = useRef(null)

  useEffect(() => {
    // Labels for service codes; without them the UI shows the raw code instead of inventing a label.
    api.catalog().then(data => {
      services = Object.fromEntries(data.services.map(row => [row.code, row.name_ar]))
      setCatalogVersion(data.catalog_version)
    }).catch(() => {})
  }, [])

  useEffect(() => {
    window.scrollTo(0, 0)
    main.current?.focus({ preventScroll: true })
  }, [stage])

  function navigate(next) {
    setError('')
    setMenu(false)
    setStage(next)
  }

  function newProject() {
    setProposal(null)
    setDescription('')
    navigate('home')
  }

  async function submit(descriptionEvent) {
    descriptionEvent.preventDefault()
    if (busy || !description.trim()) return
    setBusy(true)
    setError('')
    try {
      const next = await api.analyze(description.trim())
      setProposal(next)
      setSelected(defaultSelection(next.requirements))
      setProjectType(next.project_type || '')
      setProviderType(next.required_provider_type || null)
      setSupportedOnly(false)
      navigate('review')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  async function confirmAndMatch(event) {
    event.preventDefault()
    const unmapped = proposal.unmapped_requirements || []
    if (busy || !selected.length || !projectType || (unmapped.length && !supportedOnly)) return
    setBusy(true)
    setError('')
    const requirements = proposal.requirements.flatMap(row => {
      if (row.state === 'completed') return [{ code: row.code, state: 'completed' }]
      return selected.includes(row.code) ? [{ code: row.code, state: 'confirmed' }] : []
    })
    try {
      await api.confirm(proposal.project_id, requirements, projectType, {
        required_provider_type: providerType,
        ...(unmapped.length ? { unmapped_decision: 'search_supported_only' } : {}),
      })
    } catch (failure) {
      setError(failure.message)
      setBusy(false)
      return
    }
    await runMatch()
  }

  // Runs matching for the already-confirmed requirements. On failure the description and the
  // confirmed requirements stay as they are, and no older result is shown as if it were new.
  async function runMatch() {
    setBusy(true)
    setError('')
    try {
      const next = await api.match(proposal.project_id)
      setResult(next)
      setRunId(next.run_id)
      try { localStorage.setItem('nasaq.latestRun', next.run_id) } catch { /* session state still works */ }
      navigate('results')
    } catch (failure) {
      setResult(current => (current?.project_id === proposal.project_id ? null : current))
      setError(`${failure.message} احتياجاتك المعتمدة محفوظة، ويمكنك إعادة المحاولة.`)
    } finally {
      setBusy(false)
    }
  }

  async function openProjects() {
    navigate('projects')
    if (!runId || result?.run_id === runId) return
    setBusy(true)
    try {
      const saved = await api.retrieve(runId)
      if (!saved.result) throw new Error('لا تتوفر نتيجة مكتملة لهذا البحث.')
      setResult(saved.result)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  const selectProvider = choice => {
    setProvider(choice)
    navigate('saved')
  }

  const toggle = code => {
    if (!busy) setSelected(current => current.includes(code) ? current.filter(item => item !== code) : [...current, code])
  }

  return (
    <>
      <header className="site-header">
        <div className="header-inner">
          <Brand onClick={() => !busy && navigate('home')} />
          <nav className={`top-nav ${menu ? 'open' : ''}`} aria-label="القائمة الرئيسية">
            <button type="button" disabled={busy} onClick={() => navigate('home')} className={stage === 'home' ? 'active' : ''}><House size={17} /> الرئيسية</button>
            <button type="button" disabled={busy} onClick={openProjects} className={stage === 'projects' ? 'active' : ''}><BriefcaseBusiness size={17} /> مشاريعي</button>
            <button type="button" onClick={() => { setMenu(false); setHelp(true) }}><CircleHelp size={17} /> كيف يعمل نسق؟</button>
          </nav>
          <button type="button" className="icon-button menu-button" onClick={() => setMenu(!menu)} aria-label="القائمة" aria-expanded={menu}>
            {menu ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </header>

      <main className={`shell ${stage === 'home' ? 'home-shell' : ''}`} ref={main} tabIndex={-1} aria-busy={busy}>
        {stage !== 'home' && stage !== 'projects' && (
          <div className="flow-nav">
            <button type="button" className="text-button back-button" disabled={busy}
                    onClick={() => navigate(stage === 'saved' ? 'results' : stage === 'results' && proposal?.project_id === result?.project_id ? 'review' : 'home')}>
              <ArrowRight size={17} /> رجوع
            </button>
            <Progress stage={stage} resultStatus={result?.status_run} />
          </div>
        )}
        {error && <p className="error" role="alert"><Info size={19} />{error}</p>}
        {stage === 'home' && <Home description={description} setDescription={setDescription} submit={submit} busy={busy} />}
        {stage === 'review' && <Review proposal={proposal} selected={selected} toggle={toggle}
                                      projectType={projectType} setProjectType={setProjectType}
                                      providerType={providerType} setProviderType={setProviderType}
                                      supportedOnly={supportedOnly} setSupportedOnly={setSupportedOnly}
                                      editDescription={() => navigate('home')} submit={confirmAndMatch} busy={busy} />}
        {stage === 'results' && result && <Results result={result} onSelect={selectProvider} revisit={() => navigate('review')}
                                                   newProject={newProject} canReview={proposal?.project_id === result.project_id}
                                                   retry={runMatch} busy={busy} />}
        {stage === 'saved' && provider && <Saved provider={provider} returnToResults={() => navigate('results')} newProject={newProject} />}
        {stage === 'projects' && (
          <section className="projects-page">
            <div className="page-heading"><span className="accent-icon"><BriefcaseBusiness size={24} /></span><h1>مشاريعي<span>.</span></h1>
              <p>ارجع إلى آخر نتيجة مطابقة من هذا المتصفح.</p></div>
            {busy ? <p role="status">جارٍ استرجاع نتيجة المطابقة…</p> : result?.run_id === runId && result
              ? <button type="button" className="project-link" onClick={() => navigate('results')}>
                  <BookOpen size={24} /><span><strong>{resultStates[result.status_run] || 'نتائج المطابقة'}</strong>
                    <small>{modes[result.mode_matching] || 'لم يُحدد مستوى المطابقة'}</small></span><ExternalLink size={19} />
                </button>
              : <div className="empty-state"><p>لا توجد نتيجة محفوظة للعرض.</p><Action onClick={newProject}>ابدأ مشروعًا</Action></div>}
          </section>
        )}
      </main>

      {help && <Help close={() => setHelp(false)} />}
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
