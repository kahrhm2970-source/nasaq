const baseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

const messages = {
  agent_not_configured: 'خدمة الذكاء الاصطناعي غير مهيأة على هذا الخادم، لذلك لا يمكن التحليل أو المطابقة الآن.',
  agent_analysis_failed: 'تعذّر على الوكيل تحليل المشروع الآن. جرّب مرة أخرى.',
  catalog_out_of_sync: 'دليل الخدمات في الخادم غير محدّث. أبلغ فريق التشغيل.',
  internal_error: 'حدث خطأ غير متوقع في الخادم. جرّب مرة أخرى.',
  legacy_service_code: 'هذا المشروع يستخدم رموز خدمات قديمة لا يطابقها الوكيل. ابدأ مشروعًا جديدًا.',
  mode_not_user_selectable: 'طريقة البحث يحددها الوكيل. اذكر تفضيلك في وصف المشروع إن وجد.',
  agent_failed: 'تعذّر إكمال المطابقة. يمكنك إعادة المحاولة.',
  contract_validation_failed: 'تعذّر التحقق من نتائج المطابقة. جرّب مرة أخرى.',
  inactive_requirement: 'عدّل وصف المشروع أولًا إذا أردت البحث عن خدمة استبعدتها أو ربطتها بشرط.',
  invalid_input: 'راجع المدخلات وحاول مرة أخرى.',
  project_not_found: 'المشروع غير موجود في الخادم الحالي.',
  requirements_not_confirmed: 'اعتمد خدمة واحدة على الأقل قبل البحث.',
  run_not_found: 'نتيجة البحث غير موجودة في الخادم الحالي.',
  unmapped_requirements_pending: 'بعض طلباتك خارج دليل الخدمات. قرّر هل تبحث عن الخدمات المدعومة فقط، أو عدّل الوصف.',
}

async function request(path, method = 'GET', payload) {
  let response
  try {
    response = await fetch(`${baseUrl}/api${path}`, {
      method,
      headers: payload ? { 'Content-Type': 'application/json' } : undefined,
      body: payload ? JSON.stringify(payload) : undefined,
    })
  } catch {
    throw new Error('تعذّر الاتصال بالخادم. تأكد من اتصالك وحاول مرة أخرى.')
  }

  const json = await response.json().catch(() => null)
  if (!response.ok || !json) {
    throw new Error(messages[json?.error?.code] || 'لم يستجب الخادم كما هو متوقع. جرّب مرة أخرى.')
  }
  return json
}

export function analyze(description) {
  return request('/projects/analyze', 'POST', { description })
}

// The user confirms WHAT is needed; the matching strategy is decided by the agent.
// `decisions` carries the user's explicit choices at review: required_provider_type (kept, changed or
// removed) and unmapped_decision when some requests are outside the service catalog.
export function confirm(projectId, requirements, projectType, decisions = {}) {
  return request(`/projects/${encodeURIComponent(projectId)}/requirements`, 'PUT', {
    requirements,
    project_type: projectType,
    ...decisions,
  })
}

export function catalog() {
  return request('/catalog')
}

export function match(projectId) {
  return request(`/projects/${encodeURIComponent(projectId)}/match`, 'POST')
}

export function retrieve(runId) {
  return request(`/matching-runs/${encodeURIComponent(runId)}`)
}
