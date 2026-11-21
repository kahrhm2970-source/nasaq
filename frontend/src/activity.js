const countFormat = new Intl.NumberFormat('ar-SA')

const toolActions = {
  search_providers: ['بحثت عن مزوّدين للخدمات المعتمدة', 'تعذّر البحث عن مزوّدين'],
  providers_search: ['بحثت عن مزوّدين للخدمات المعتمدة', 'تعذّر البحث عن مزوّدين'],
  rank_candidates: ['رتّبت المرشحين حسب ملاءمتهم للخدمات المطلوبة', 'تعذّر ترتيب المرشحين'],
  candidates_rank: ['رتّبت المرشحين حسب ملاءمتهم للخدمات المطلوبة', 'تعذّر ترتيب المرشحين'],
  inspect_provider: ['راجعت ملف المزوّد وأعماله السابقة', 'تعذّرت مراجعة سجل أعمال المزوّد'],
  provider_inspect: ['راجعت ملف المزوّد وأعماله السابقة', 'تعذّرت مراجعة سجل أعمال المزوّد'],
  alternatives_search: ['بحثت عن بدائل للخدمات المعتمدة', 'تعذّر البحث عن بدائل'],
  catalog_service_get: ['راجعت الخدمات المسجّلة في الدليل', 'تعذّرت قراءة دليل الخدمات'],
  context_project_get: ['راجعت وصف المشروع', 'تعذّرت قراءة وصف المشروع'],
}

const finalMessages = {
  completed: 'وجدت تطابقًا يستند إلى أعمال سابقة.',
  partial_results: 'وجدت تطابقًا موثّقًا لبعض الخدمات المعتمدة.',
  no_suitable_match: 'انتهى البحث دون تطابق موثّق.',
  needs_input: 'أحتاج إلى توضيح قبل متابعة المطابقة.',
  failed: 'تعذّر إكمال المطابقة.',
}

function searchDetail(summary) {
  // Older runs include the search count in their Arabic summary.
  const count = summary.match(/(?:عدد السجلات:\s*|أعاد\s+)(\d+)/)?.[1]
  if (count == null) return ''
  return Number(count) === 0
    ? 'لم تظهر نتائج في هذه المحاولة.'
    : `عدد نتائج البحث: ${countFormat.format(Number(count))}.`
}

export function activityCopy(event, resultStatus) {
  const { event_type: type, tool_name: tool, status, summary_ar, reason_summary_ar } = event
  const summary = summary_ar || ''
  const reason = reason_summary_ar || ''
  if (type === 'finish') return [finalMessages[resultStatus] || 'انتهت هذه المحاولة.', '']
  if (status === 'failed') return [toolActions[tool]?.[1] || 'تعذّرت متابعة هذه الخطوة.', '']
  if (type === 'plan') return ['جهّزت البحث باستخدام الخدمات التي اعتمدتها.', '']
  if (type === 'analyze') return ['حدّدت احتياجات المشروع من وصفك.', '']
  if (type === 'await_confirmation') return ['بانتظار موافقتك على الاحتياجات قبل البحث.', '']
  if (status === 'waiting') return ['هذه الخطوة بانتظار معلومات إضافية.', '']
  if (tool === 'finish_matching') return [summary, reason]
  if (type === 'evaluate') {
    const count = summary.match(/(?:المرشحين|المؤهلة:)\s*(\d+)/)?.[1]
    const label = summary.includes('المؤهلة') ? 'عدد النتائج المؤهلة' : 'عدد المرشحين'
    const result = count == null ? '' : `${label}: ${countFormat.format(Number(count))}.`
    return ['راجعت نتائج البحث لتحديد مدى كفايتها.', result]
  }
  const isSearch = tool === 'search_providers' || tool === 'providers_search'
  if (status === 'completed' || status === 'success') {
    if (type === 'search_revised' || (isSearch && reason.includes('توسيع البحث'))) {
      const action = reason.includes('خيار آخر')
        ? 'بحثت في أعمال سابقة عن خيار إضافي للمقارنة.'
        : 'النتائج الأولى لم تكفِ، فوسّعت البحث ليشمل أعمال المزوّدين السابقة.'
      return [action, searchDetail(summary)]
    }
    if (isSearch && reason.includes('بدأ البحث من سجلات')) return ['بحثت مباشرةً في الأعمال السابقة للمزوّدين.', searchDetail(summary)]
    const action = toolActions[tool]
    if (action) return [`${action[0]}.`, isSearch ? searchDetail(summary) : '']
  }
  return ['سجّل الوكيل تحديثًا على المطابقة.', '']
}
