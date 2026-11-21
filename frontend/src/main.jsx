import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowLeft, ArrowRight, BookOpen, BriefcaseBusiness, Building2, Check, ChevronDown,
  CircleHelp, ClipboardList, Clock3, Compass, ExternalLink, FileCheck2, House,
  Info, LoaderCircle, Menu, Minus, Plus, Search, Sparkles, UserRound, X,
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
const modes = { level_project: 'جهة واحدة', level_service: 'متخصصون' }
const projectTypes = { documentary: 'فيلم وثائقي', action_film: 'فيلم أكشن', film: 'فيلم', exhibition: 'معرض ثقافي' }
const cities = { Riyadh: 'الرياض', Jeddah: 'جدة', Dammam: 'الدمام', Khobar: 'الخبر' }
const services = {
  'production.film': 'إنتاج الأفلام',
  'editing.film': 'مونتاج الفيلم',
  'film.editing': 'مونتاج الفيلم',
  'scriptwriting.film': 'كتابة السيناريو',
  'film.scriptwriting': 'كتابة السيناريو',
  'film.cinematography': 'التصوير السينمائي',
  'film.location_sound': 'الصوت الميداني',
  'film.sound_post': 'معالجة الصوت',
  'film.color_grading': 'تصحيح الألوان',
  'film.music_composition': 'تأليف الموسيقى',
  'film.subtitling': 'الترجمة النصية',
  'film.motion_graphics': 'الرسوم المتحركة',
  'film.directing': 'الإخراج',
  'film.production_management': 'إدارة الإنتاج',
  'film.production_logistics': 'لوجستيات الإنتاج',
  'exhibition.design': 'تصميم المعرض',
  'exhibition.spatial_design': 'تصميم مساحة المعرض',
  'exhibition.production': 'تجهيز المعرض',
  'exhibition.fabrication': 'تصنيع وتجهيز وحدات العرض',
  'exhibition.installation': 'التركيب',
  'exhibition.lighting': 'الإضاءة',
  'exhibition.curatorial': 'تنسيق المحتوى المعروضي',
  'exhibition.transport': 'نقل التجهيزات',
  'exhibition.wayfinding': 'لوحات التوجيه',
  'exhibition.interactive_media': 'وسائط تفاعلية',
  'exhibition.exhibit_mounting': 'تثبيت المعروضات',
  'exhibition.conservation_support': 'دعم حفظ القطع',
  'exhibition.graphic_production': 'إنتاج المواد الرسومية',
  'exhibition.project_logistics': 'لوجستيات تنفيذ المعرض',
}
const constraintLabels = { city: 'الموقع', budget: 'الميزانية', deadline: 'المهلة', availability: 'التوفّر' }
const constraintStatuses = {
  budget: { met: 'يحتاج عرض سعر', unknown: 'يحتاج عرض سعر', failed: 'يتجاوز الميزانية' },
  availability: { met: 'متاح حسب السجل', unknown: 'التوفّر غير مؤكد', failed: 'يتأخر عن البدء' },
  city: { met: 'يغطي مدينة المشروع', unknown: 'الموقع غير مؤكد', failed: 'خارج نطاق التغطية' },
  deadline: { met: 'ضمن المهلة حسب السجل', unknown: 'مدة التنفيذ غير مؤكدة', failed: 'يتجاوز المهلة' },
}
const resultStates = {
  completed: 'تمت المطابقة',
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

function ModeSwitch({ mode, choose, disabled }) {
  return (
    <fieldset className="mode-field" disabled={disabled}>
      <legend>طريقة التنفيذ</legend>
      <div className="mode-switch">
        {Object.entries(modes).map(([value, label]) => (
          <label className={mode === value ? 'active' : ''} key={value}>
            <input type="radio" name="mode" value={value} checked={mode === value} onChange={() => choose(value)} />
            {value === 'level_project' ? <Building2 size={17} /> : <UserRound size={17} />}
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function ProjectContext({ proposal, projectType, setProjectType, busy }) {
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

  const heading = projectType && projectType !== type ? 'تفاصيل المشروع' : 'تفاصيل فهمها نسق من وصفك'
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
      </dl>
    </section>
  )
}

function Review({ proposal, selected, toggle, mode, choose, projectType, setProjectType, submit, busy }) {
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
          <ProjectContext proposal={proposal} projectType={projectType} setProjectType={setProjectType} busy={busy} />
          {proposal.clarifying_question && (
            <div className="notice"><Info size={20} /><p>{proposal.clarifying_question}</p></div>
          )}
          <RequirementGroup title="ذكرتها في طلبك" description="الخدمات التي استخرجها نسق من وصفك."
                            icon={ClipboardList} rows={requested} selected={selected} toggle={toggle} kind="explicit" />
          <RequirementGroup title="اقترحها الوكيل" description="أضف ما يناسب مشروعك إلى البحث."
                            icon={Sparkles} rows={inferred} selected={selected} toggle={toggle} kind="inferred" />
          <RequirementGroup title="أعمال مكتملة" description="تُستبعد من نطاق البحث."
                            icon={FileCheck2} rows={completed} selected={selected} toggle={toggle} kind="completed" />
          <RequirementGroup title="خارج نطاق العمل" description="خدمات استبعدتها من طلبك."
                            icon={X} rows={excluded} selected={selected} toggle={toggle} kind="excluded" />
          <RequirementGroup title="خدمات مشروطة" description="عدّل الوصف إذا تحقق الشرط وأردت إضافتها للبحث."
                            icon={Clock3} rows={conditional} selected={selected} toggle={toggle} kind="conditional" />
          {proposal.unmapped_requirements?.length > 0 && (
            <section className="requirement-group">
              <h2>طلبات خارج دليل الخدمات</h2>
              <ul>{proposal.unmapped_requirements.map(quote => <li key={quote}>{quote}</li>)}</ul>
            </section>
          )}
          {!requested.length && !inferred.length && (
            <div className="notice"><Info size={20} /><p>أضف الخدمات المطلوبة إلى وصف المشروع، ثم أعد التحليل.</p></div>
          )}
        </div>
        <aside className="review-options">
          <h2>إعدادات البحث</h2>
          <ModeSwitch mode={mode} choose={choose} disabled={busy} />
          <Action className="full-width" icon={busy ? LoaderCircle : ArrowLeft} disabled={busy || !selected.length || !mode || !projectType}>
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

function ConstraintCard({ name, check }) {
  if (!check) return null
  const status = constraintStatus(check)
  const style = name === 'budget' && status === 'met' ? 'unknown' : status
  return (
    <div className={`constraint-card ${style}`} data-constraint={name}>
      <h3>{constraintLabels[name]}</h3>
      <strong>{constraintStatuses[name][status]}</strong>
      {check.note && <p>{check.note}</p>}
    </div>
  )
}

function ProviderCard({ provider, hasComparison, onSelect }) {
  const primary = provider.recommendation_type === 'primary'
  const score = provider.technical_fit_score
  const closest = provider.target_service_code
    ? `الأقرب لخدمة ${serviceLabel(provider.target_service_code)}`
    : 'الخيار الأقرب حسب البيانات'
  const role = primary ? (hasComparison ? closest : 'مطابقة أساسية') : 'خيار إضافي للمقارنة'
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
        {typeof score === 'number' && <span className="score">ملاءمة فنية {arNumber.format(score * 100)}٪</span>}
      </div>
      {reason && <div className="match-reason"><h3>لماذا هذا الترشيح؟</h3><p>{reason}</p></div>}
      {provider.difference_note && <p className="option-comparison">{provider.difference_note}</p>}
      {coverage.length > 0 && <ul className="service-list" aria-label="الخدمات المغطاة">{coverage.map(code => <li key={code}>{serviceLabel(code)}</li>)}</ul>}
      {provider.gap_service_codes?.length > 0 && <p className="gap-text">خدمات غير مغطاة · {provider.gap_service_codes.map(serviceLabel).join('، ')}</p>}
      <div className="checks">
        <ConstraintCard name="budget" check={checks.budget} />
        <ConstraintCard name="availability" check={checks.availability} />
      </div>
      <details>
        <summary>الأدلة والقيود <ChevronDown size={16} aria-hidden="true" /></summary>
        <div className="checks">
          <ConstraintCard name="city" check={checks.city} />
          <ConstraintCard name="deadline" check={checks.deadline} />
        </div>
        {provider.score_criteria?.length > 0 && (
          <div className="evidence">
            <strong>معايير الملاءمة الفنية</strong>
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
              {evidenceDetails.map(work => <li key={work.id}>{work.title}{work.year && ` · ${arNumber.format(work.year)}`}</li>)}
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

function Results({ result, onSelect, revisit, newProject, canReview }) {
  const recommendations = result.recommendations || []
  return (
    <>
      <div className="page-heading">
        <span className="accent-icon"><Search size={24} /></span>
        <h1>نتائج المطابقة<span>.</span></h1>
        <p>{resultStates[result.status_run] || 'نتيجة البحث'} · {modes[result.mode_matching] || 'مشروع ثقافي'}</p>
      </div>
      {result.is_synthetic_demo && (
        <p className="notice demo-directory"><Info size={18} aria-hidden="true" /> أسماء المزوّدين وأعمالهم بيانات خيالية للتجربة.</p>
      )}
      <div className="results-layout">
        <section className="provider-list" aria-label="الجهات المقترحة">
          {result.status_run === 'no_suitable_match' && recommendations.length > 0 && (
            <div className="notice"><Info size={20} /><div><h2>لم نجد تطابقًا موثّقًا</h2><p>راجع قيود البدائل قبل الاختيار.</p></div></div>
          )}
          {recommendations.length
            ? recommendations.map(row => (
                <ProviderCard key={`${row.provider_id}-${row.target_service_code}`} provider={row} onSelect={onSelect}
                  hasComparison={recommendations.some(option => option.recommendation_type === 'alternative'
                    && option.target_service_code === row.target_service_code)} />
              ))
            : <div className="empty-state"><span className="accent-icon"><Search size={24} /></span>
                <h2>{resultStates[result.status_run] || 'لا توجد نتائج'}</h2>
                <p>{result.stop_reason_ar || 'بإمكانك مراجعة احتياجاتك أو بدء مشروع جديد.'}</p>
                <Action className="secondary" onClick={canReview ? revisit : newProject}>
                  {canReview ? 'مراجعة الاحتياجات' : 'مشروع جديد'}
                </Action>
              </div>}
        </section>
        <aside className="activity">
          <h2><Compass size={21} aria-hidden="true" /> ماذا فعل الوكيل؟</h2>
          {result.is_simulated === true && <p className="notice compact"><Info size={17} /> نتائج تشغيل تجريبي</p>}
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
  const [mode, setMode] = useState('')
  const [projectType, setProjectType] = useState('')
  const [result, setResult] = useState(null)
  const [provider, setProvider] = useState(null)
  const [runId, setRunId] = useState(latestRun)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [help, setHelp] = useState(false)
  const [menu, setMenu] = useState(false)
  const main = useRef(null)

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
      setSelected(next.requirements.filter(row => row.state === 'confirmed').map(row => row.code))
      setMode(next.mode_matching || '')
      setProjectType(next.project_type || '')
      navigate('review')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  async function confirmAndMatch(event) {
    event.preventDefault()
    if (busy || !selected.length || !projectType || !mode) return
    setBusy(true)
    setError('')
    const requirements = proposal.requirements.flatMap(row => {
      if (row.state === 'completed') return [{ code: row.code, state: 'completed' }]
      return selected.includes(row.code) ? [{ code: row.code, state: 'confirmed' }] : []
    })
    try {
      await api.confirm(proposal.project_id, requirements, mode, projectType)
      const next = await api.match(proposal.project_id)
      setResult(next)
      setRunId(next.run_id)
      try { localStorage.setItem('nasaq.latestRun', next.run_id) } catch { /* session state still works */ }
      navigate('results')
    } catch (failure) {
      setError(failure.message)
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
        {stage === 'review' && <Review proposal={proposal} selected={selected} toggle={toggle} mode={mode} choose={setMode}
                                      projectType={projectType} setProjectType={setProjectType} submit={confirmAndMatch} busy={busy} />}
        {stage === 'results' && result && <Results result={result} onSelect={selectProvider} revisit={() => navigate('review')}
                                                   newProject={newProject} canReview={proposal?.project_id === result.project_id} />}
        {stage === 'saved' && provider && <Saved provider={provider} returnToResults={() => navigate('results')} newProject={newProject} />}
        {stage === 'projects' && (
          <section className="projects-page">
            <div className="page-heading"><span className="accent-icon"><BriefcaseBusiness size={24} /></span><h1>مشاريعي<span>.</span></h1>
              <p>ارجع إلى آخر نتيجة مطابقة من هذا المتصفح.</p></div>
            {busy ? <p role="status">جارٍ استرجاع نتيجة المطابقة…</p> : result?.run_id === runId && result
              ? <button type="button" className="project-link" onClick={() => navigate('results')}>
                  <BookOpen size={24} /><span><strong>{resultStates[result.status_run] || 'نتائج المطابقة'}</strong>
                    <small>{modes[result.mode_matching] || 'مشروع ثقافي'}</small></span><ExternalLink size={19} />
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
