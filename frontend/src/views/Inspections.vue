<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Prüffristen') }}</h1>
      <button :class="btnGhost" :disabled="view === 'plans' ? !items.length : !faults.length" @click="view === 'plans' ? exportCsv() : exportDefects()">{{ $t('CSV exportieren') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Wartungen und Prüfungen aller Geräte, die Sie sehen: überfällige zuerst, dann nach Termin. Prüfpläne und Protokolle pflegen Sie auf der Geräteseite unter „Wartung und Prüfung“. Montags geht eine Übersicht der fälligen Prüfungen an die Administratoren des Standorts.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div class="flex gap-1 border-b border-slate-200 dark:border-slate-700">
      <button v-for="[k, l] in [['plans', 'Fristen'], ['defects', 'Mängel']]" :key="k" class="text-sm px-3 py-2 border-b-2 -mb-px"
              :class="view === k ? 'border-ks-600 text-ks-700 dark:text-ks-300 font-medium' : 'border-transparent text-slate-500'"
              @click="view = k">{{ $t(l) }}<span v-if="k === 'defects' && faultCounts.open" class="ml-1 opacity-75">({{ faultCounts.open }})</span></button>
    </div>

    <template v-if="view === 'defects'">
      <div class="flex gap-2 flex-wrap">
        <button v-for="[k, l] in DEFECT_TABS" :key="k" class="text-xs font-medium px-3 py-1.5 rounded-full border transition-colors"
                :class="df.state === k ? 'bg-ks-600 text-white border-ks-600' : 'border-slate-200 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700'"
                @click="df.state = k">{{ $t(l) }} <span class="opacity-75">({{ k ? faultCounts[k] || 0 : (faultCounts.open || 0) + (faultCounts.done || 0) }})</span></button>
      </div>
      <div class="flex items-end gap-3 flex-wrap">
        <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="df.q" :class="inp" :placeholder="$t('Mangel, Gerät, Verantwortliche …')" /></div>
        <div class="w-40"><label :class="lbl">{{ $t('Standort') }}</label>
          <select v-model="df.site_id" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }}</option></select></div>
      </div>
      <DefectList v-if="faults.length" :items="faults" show-device @changed="loadDefects(); load()" />
      <p v-else class="text-sm text-slate-400">{{ $t('Keine Mängel für diese Auswahl.') }}</p>
    </template>

    <template v-else>

    <div class="flex gap-2 flex-wrap">
      <button v-for="[k, l] in TABS" :key="k" class="text-xs font-medium px-3 py-1.5 rounded-full border transition-colors"
              :class="f.status === k ? 'bg-ks-600 text-white border-ks-600' : 'border-slate-200 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700'"
              @click="f.status = k">{{ $t(l) }} <span class="opacity-75">({{ tabCount(k) }})</span></button>
    </div>

    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="f.q" :class="inp" :placeholder="$t('Gerät, Bezeichnung, Norm, Firma …')" /></div>
      <div class="w-40"><label :class="lbl">{{ $t('Standort') }}</label>
        <select v-model="f.site_id" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }}</option></select></div>
      <div class="w-56"><label :class="lbl">{{ $t('Art') }}</label>
        <select v-model="f.kind" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="[k, l] in INSPECTION_KINDS" :key="k" :value="k">{{ $t(l) }}</option></select></div>
    </div>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr>
          <th :class="th">{{ $t('Status') }}</th><th :class="th">{{ $t('Fällig') }}</th><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Gerät') }}</th>
          <th :class="th">{{ $t('Prüfplan') }}</th><th :class="th">{{ $t('Art') }}</th><th :class="th">{{ $t('Intervall') }}</th><th :class="th">{{ $t('Zuletzt') }}</th><th :class="th">{{ $t('Firma / Prüfer') }}</th>
        </tr></thead>
        <tbody>
          <tr v-if="!items.length"><td colspan="9" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Prüfpläne für diese Auswahl.') }}</td></tr>
          <tr v-for="x in items" :key="x.id" class="border-t border-slate-100 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700/30">
            <td :class="td" class="whitespace-nowrap">
              <span class="text-[11px] font-medium px-2 py-0.5 rounded-full" :class="inspectionStatusClass(x.status)">{{ inspectionStatusLabel(x.status) }}</span>
              <span v-if="x.defects_open" class="ml-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400">{{ $t('Mängel offen') }}</span>
            </td>
            <td :class="td" class="whitespace-nowrap text-xs" :title="x.days_left !== null ? daysText(x.days_left) : ''">
              <span :class="x.status === 'overdue' ? 'text-red-600 dark:text-red-400 font-medium' : ''">{{ x.next_due ? fmtDate(x.next_due) : '–' }}</span>
              <div v-if="x.days_left !== null" class="text-[11px] text-slate-400">{{ daysText(x.days_left) }}</div>
            </td>
            <td :class="td" class="font-mono text-xs">{{ x.site_code || '–' }}</td>
            <td :class="td"><router-link :to="`/devices/${x.object_id}`" class="text-ks-600 dark:text-ks-400 hover:underline font-medium">{{ x.hostname }}</router-link>
              <div class="text-[11px] text-slate-400">{{ typeLabel(x.device_type) }}</div></td>
            <td :class="td">{{ x.title }}<div v-if="x.standard" class="text-[11px] text-slate-400">{{ x.standard }}</div></td>
            <td :class="td" class="text-xs">{{ $t(inspectionKindLabel(x.kind)) }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ $t('{n} Monate', { n: x.interval_months }) }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ x.last_done ? fmtDate(x.last_done) : '–' }}</td>
            <td :class="td" class="text-xs">{{ x.contractor || '–' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import { t, locale } from '../i18n.js'
import DefectList from '../components/DefectList.vue'
import { inp, lbl, card, th, td, btnGhost, typeLabel, INSPECTION_KINDS, inspectionKindLabel, inspectionStatusLabel, inspectionStatusClass } from '../ui.js'

/** Übersicht der Wartungs- und Prüffristen über alle sichtbaren Geräte; Filter werden serverseitig angewandt. */
const TABS = [['attention', 'Handlungsbedarf'], ['overdue', 'überfällig'], ['due', 'bald fällig'], ['never', 'noch nie geprüft'], ['ok', 'in Ordnung'], ['inactive', 'abgeschaltet'], ['', 'alle']]
const f = ref({ status: 'attention', q: '', site_id: '', kind: '' })
const items = ref([]), counts = ref({}), sites = ref([]), err = ref('')
const DEFECT_TABS = [['open', 'offen'], ['overdue', 'überfällig'], ['done', 'behoben'], ['', 'alle']]
const view = ref('plans'), df = ref({ state: 'open', q: '', site_id: '' }), faults = ref([]), faultCounts = ref({})
let defectTimer
async function loadDefects() {
  try {
    const params = { state: df.value.state }           // leer = alle
    if (df.value.q) params.q = df.value.q
    if (df.value.site_id) params.site_id = df.value.site_id
    const r = await api.defectOverview(params)
    faults.value = r.items; faultCounts.value = r.counts; err.value = ''
  } catch (e) { err.value = errText(e) }
}
watch(df, () => { clearTimeout(defectTimer); defectTimer = setTimeout(loadDefects, 250) }, { deep: true })
const fmtDate = s => new Date(s + 'T00:00:00').toLocaleDateString(locale())
const daysText = n => (n < 0 ? t('seit {n} Tagen', { n: -n }) : n === 0 ? t('heute') : t('in {n} Tagen', { n }))
const tabCount = k => {
  const c = counts.value
  if (k === 'attention') return (c.overdue || 0) + (c.due || 0) + (c.never || 0)
  if (!k) return Object.values(c).reduce((a, b) => a + b, 0)
  return c[k] || 0
}
let timer
async function load() {
  try {
    const params = {}
    for (const [k, v] of Object.entries(f.value)) if (v) params[k] = v
    const r = await api.inspectionOverview(params)
    items.value = r.items; counts.value = r.counts; err.value = ''
  } catch (e) { err.value = errText(e) }
}
watch(f, () => { clearTimeout(timer); timer = setTimeout(load, 250) }, { deep: true })
function download(name, head, data) {
  const cell = v => { v = v == null ? '' : String(v); if (/^[=+\-@]/.test(v)) v = "'" + v; return /[;"\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v }
  const blob = new Blob(['﻿' + [head, ...data].map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href)
}
function exportCsv() {
  const head = ['Status', 'Mängel offen', 'Fällig', 'Standort', 'Gerät', 'Prüfplan', 'Art', 'Grundlage / Norm', 'Intervall (Monate)', 'Zuletzt', 'Firma / Prüfer'].map(h => t(h))
  const data = items.value.map(x => [inspectionStatusLabel(x.status), x.defects_open ? t('ja') : '', x.next_due || '', x.site_code || '', x.hostname, x.title,
    t(inspectionKindLabel(x.kind)), x.standard, x.interval_months, x.last_done || '', x.contractor])
  download('pruefristen.csv', head, data)
}
function exportDefects() {
  const head = ['Standort', 'Gerät', 'Prüfplan', 'Mangel', 'Festgestellt', 'Frist', 'Verantwortlich', 'Behoben am', 'Behoben durch', 'Notiz'].map(h => t(h))
  download('maengel.csv', head, faults.value.map(x => [x.site_code || '', x.hostname, x.plan_title, x.title, x.found_on, x.due_on || '', x.assignee, x.done_on || '', x.done_by, x.done_note]))
}
onMounted(async () => { try { sites.value = await api.sites() } catch {} ; load(); loadDefects() })
</script>
