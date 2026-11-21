const baseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

const messages = {
  agent_analysis_failed: 'تعذّر تحليل المشروع الآن. جرّب مرة أخرى.',
  agent_failed: 'تعذّر إكمال المطابقة. يمكنك إعادة المحاولة.',
  contract_validation_failed: 'تعذّر التحقق من نتائج المطابقة. جرّب مرة أخرى.',
  inactive_requirement: 'عدّل وصف المشروع أولًا إذا أردت البحث عن خدمة استبعدتها أو ربطتها بشرط.',
  invalid_input: 'راجع المدخلات وحاول مرة أخرى.',
  mode_not_set: 'اختر طريقة التنفيذ ثم أعد المحاولة.',
  project_not_found: 'المشروع غير موجود في الخادم الحالي.',
  requirements_not_confirmed: 'اعتمد خدمة واحدة على الأقل قبل البحث.',
  run_not_found: 'نتيجة البحث غير موجودة في الخادم الحالي.',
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

export function confirm(projectId, requirements, mode, projectType) {
  return request(`/projects/${encodeURIComponent(projectId)}/requirements`, 'PUT', {
    requirements,
    mode_matching: mode,
    project_type: projectType,
  })
}

export function match(projectId) {
  return request(`/projects/${encodeURIComponent(projectId)}/match`, 'POST')
}

export function retrieve(runId) {
  return request(`/matching-runs/${encodeURIComponent(runId)}`)
}
