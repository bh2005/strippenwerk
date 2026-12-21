<template>
  <div class="max-w-6xl space-y-4">
    <div class="flex items-start justify-between gap-3">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100 whitespace-nowrap">{{ $t('Geräte') + ' ' }}<span class="text-sm font-normal text-slate-400">({{ total }})</span></h1>
      <div v-if="canWrite || canOrder" class="flex flex-wrap justify-end gap-2 [&>button]:whitespace-nowrap">
        <button @click="wizard = 'switch'" :class="btnPrimary">{{ $t('Assistent: Gerät platzieren') }}</button>
        <button @click="wizard = 'patchpanel'" :class="btnPrimary">{{ $t('Assistent: Patchfeld') }}</button>
        <button @click="wizard = 'vertical'" :class="btnGhost">{{ $t('Hochkant (PDU …)') }}</button>
        <button @click="cableWizard = true" :class="btnPrimary">{{ $t('Assistent: Kabel einbauen') }}</button>
        <button @click="bulkWizard = true" :class="btnPrimary">{{ $t('Assistent: Massenverkabelung') }}</button>
        <button @click="wizard = 'placeholder'" :class="btnGhost">{{ $t('Platzhalter einplanen') }}</button>
        <button v-if="opEnabled && (canOrder || canWrite)" @click="opDevices = true" :class="btnGhost" :title="$t('Geräte aus einem Geräte-Rollout in OpenPlan als „geplant“ übernehmen')">{{ $t('Aus OpenPlan …') }}</button>
        <button v-if="canWrite" @click="openNew" :class="btnGhost">{{ $t('+ Gerät (einfach)') }}</button>
      </div>
    </div>

    <div class="flex flex-wrap gap-2">
      <input v-model="f.q" :placeholder="$t('Suchen (Hostname, Modell, Seriennummer, IP …)')" :class="inp" class="!w-72" @input="reloadSoon" />
      <select v-model="f.type" :class="inp" class="!w-40" @change="reload"><option value="">{{ $t('Alle Typen') }}</option><option v-for="[k, l] in DEVICE_TYPES" :key="k" :value="k">{{ $t(l) }}</option></select>
      <select v-model="f.status" :class="inp" class="!w-36" @change="reload"><option value="">{{ $t('Alle Status') }}</option><option v-for="[k, l] in DEVICE_STATUS" :key="k" :value="k">{{ $t(l) }}</option></select>
      <select v-model="f.source" :class="inp" class="!w-36" @change="reload"><option value="">{{ $t('Alle Quellen') }}</option><option v-for="[k, l] in SOURCES" :key="k" :value="k">{{ $t(l) }}</option></select>
      <select v-model="f.site_id" :class="inp" class="!w-40" @change="reload"><option value="">{{ $t('Alle Standorte') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }}</option></select>
      <select v-if="tags.length" v-model="f.tag" :class="inp" class="!w-40" @change="reload"><option value="">{{ $t('Alle Tags') }}</option><option v-for="g in tags" :key="g.id" :value="g.id">{{ g.name }}</option></select>
      <button :class="btnGhost" class="ml-auto whitespace-nowrap" :disabled="!total || exporting" :title="$t('Alle Treffer der gesetzten Filter als CSV')" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
    </div>
    <SavedFilters view="devices" :params="filterParams" @apply="applyFilter" />
    <div v-if="canWrite && selected.size" class="flex flex-wrap items-center gap-3 rounded-lg border border-ks-200 dark:border-ks-700 bg-ks-50 dark:bg-slate-700/40 px-3 py-2 text-sm">
      <span class="font-medium text-slate-700 dark:text-slate-200">{{ $t('{n} ausgewählt', { n: selected.size }) }}</span>
      <button :class="btnPrimary" @click="bulkOpen = true">{{ $t('Massenänderung …') }}</button>
      <button :class="btnLink" @click="runsOpen = true">{{ $t('Letzte Massenänderungen') }}</button>
      <button v-if="total > items.length && total <= 500 && selected.size < total" :class="btnLink" @click="selectAllMatching">{{ $t('alle {n} Treffer auswählen', { n: total }) }}</button>
      <span v-else-if="total > 500" class="text-xs text-slate-400">{{ $t('Mehr als 500 Treffer: Filter eingrenzen, um alle auszuwählen.') }}</span>
      <button :class="btnLink" @click="selected = new Set()">{{ $t('Auswahl aufheben') }}</button>
    </div>
    <p v-if="error" class="text-sm text-red-500 dark:text-red-400">{{ error }}</p>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr class="bg-slate-50 dark:bg-slate-700/40">
          <th v-if="canWrite" :class="th" class="w-8"><input type="checkbox" :checked="pageAllSelected" :title="$t('Alle auf dieser Seite auswählen')" @change="togglePage" /></th>
          <th :class="th">{{ $t('Hostname') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Modell') }}</th><th :class="th">{{ $t('Mgmt-IP') }}</th>
          <th :class="th">{{ $t('Location') }}</th><th :class="th">{{ $t('Ports') }}</th><th :class="th">{{ $t('Status') }}</th><th v-if="cmkEnabled" :class="th">Checkmk</th><th :class="th">{{ $t('Quelle') }}</th></tr></thead>
        <tbody>
          <tr v-if="!items.length"><td :colspan="8 + (canWrite ? 1 : 0) + (cmkEnabled ? 1 : 0)" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Geräte gefunden.') }}</td></tr>
          <tr v-for="d in items" :key="d.id" class="border-t border-slate-100 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700/30">
            <td v-if="canWrite" :class="td"><input type="checkbox" :checked="selected.has(d.id)" @change="toggleOne(d.id)" /></td>
            <td :class="td"><router-link :to="`/devices/${d.id}`" class="text-ks-600 dark:text-ks-400 hover:underline font-medium">{{ d.hostname }}</router-link>
              <div v-if="d.cluster_id" class="text-[11px] text-slate-400">{{ d.node_label || $t('Node') }} · {{ $t('Cluster') }} {{ d.cluster_name }}</div>
              <div v-else-if="d.nodes && d.nodes.length" class="text-[11px] text-slate-400">{{ $t('Cluster mit {n} Nodes', { n: d.nodes.length + 1 }) }}</div>
              <div v-if="d.former_hostname" class="text-[11px] text-slate-400">{{ $t('ehemals {name}', { name: d.former_hostname }) }}</div>
              <div v-else-if="d.planned_hostname" class="text-[11px] text-amber-600 dark:text-amber-400">{{ $t('wird nach dem Rückbau zu „{name}“', { name: d.planned_hostname }) }}</div></td>
            <td :class="td">{{ typeLabel(d.type) }}</td>
            <td :class="td" class="text-slate-500">{{ [d.vendor, d.model].filter(Boolean).join(' ') || '–' }}</td>
            <td :class="td" class="font-mono text-xs">{{ d.mgmt_ip || '–' }}</td>
            <td :class="td" class="text-slate-500">{{ d.location_path || '–' }}</td>
            <td :class="td">{{ d.port_count }}</td>
            <td :class="td"><span class="text-[11px] px-2 py-0.5 rounded-full" :class="statusClass(d.status)">{{ statusLabel(d.status) }}</span></td>
            <td v-if="cmkEnabled" :class="td">
              <span v-if="CMK[cmk[d.id]]" class="text-[11px] px-2 py-0.5 rounded-full whitespace-nowrap" :class="CMK[cmk[d.id]].cls" :title="$t(CMK[cmk[d.id]].hint)">{{ $t(CMK[cmk[d.id]].label) }}</span>
              <span v-else class="text-slate-400">–</span></td>
            <td :class="td" class="text-slate-500">{{ sourceLabel(d.source) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <BulkEditDialog v-if="bulkOpen" :ids="[...selected]" @close="bulkOpen = false" @done="bulkDone2" />
    <BulkRuns v-if="runsOpen" @close="runsOpen = false" @changed="load" />

    <div v-if="total > limit" class="flex items-center justify-between text-sm text-slate-500">
      <span>{{ $t('{a}–{b} von {n}', { a: offset + 1, b: Math.min(offset + limit, total), n: total }) }}</span>
      <div class="flex gap-2">
        <button :class="btnGhost" :disabled="offset === 0" @click="page(-1)">{{ $t('Zurück') }}</button>
        <button :class="btnGhost" :disabled="offset + limit >= total" @click="page(1)">{{ $t('Weiter') }}</button>
      </div>
    </div>

    <ModalDialog v-if="form" :title="$t('Neues Gerät')" :error="formError" @close="form = null">
      <div><label :class="lbl">{{ $t('Hostname') }}</label><input v-model="form.hostname" :class="inp" /></div>
      <div class="grid grid-cols-2 gap-3">
        <div><label :class="lbl">{{ $t('Typ') }}</label><select v-model="form.type" :class="inp"><option v-for="[k, l] in DEVICE_TYPES" :key="k" :value="k" :disabled="!!lockedAreaOf(k)">{{ $t(l) }}{{ lockedAreaOf(k) ? ' 🔒' : '' }}</option></select></div>
        <div><label :class="lbl">{{ $t('Status') }}</label><select v-model="form.status" :class="inp"><option v-for="[k, l] in DEVICE_STATUS" :key="k" :value="k">{{ $t(l) }}</option></select></div>
        <div><label :class="lbl">{{ $t('Hersteller') }}</label><input v-model="form.vendor" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Modell') }}</label><input v-model="form.model" :class="inp" /></div>
      </div>
      <template #footer>
        <button @click="form = null" :class="btnGhost">{{ $t('Abbrechen') }}</button>
        <button @click="create" :class="btnPrimary" :disabled="!form.hostname">{{ $t('Anlegen') }}</button>
      </template>
    </ModalDialog>
    <CableWizard v-if="cableWizard" @close="cableWizard = false" @done="cableDone" />
    <BulkCableWizard v-if="bulkWizard" @close="bulkWizard = false" @done="bulkDone" />
    <OpenPlanDevicesDialog v-if="opDevices" @close="opDevices = false; reload()" @done="reload" />
    <DeviceWizard v-if="wizard" :kind="wizard" :title="TITLES[wizard]" @close="wizard = null" @done="wizardDone" />
  </div>
</template>

<script setup>
import { t } from '../i18n.js'
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import ModalDialog from '../components/ModalDialog.vue'
import SavedFilters from '../components/SavedFilters.vue'
import BulkEditDialog from '../components/BulkEditDialog.vue'
import BulkRuns from '../components/BulkRuns.vue'
import { api, errText, canWriteMaster, hasRole, lockedAreaOf } from '../api.js'
import DeviceWizard from '../components/DeviceWizard.vue'
import CableWizard from '../components/CableWizard.vue'
import BulkCableWizard from '../components/BulkCableWizard.vue'
import OpenPlanDevicesDialog from '../components/OpenPlanDevicesDialog.vue'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnLink, DEVICE_TYPES, DEVICE_STATUS, SOURCES, typeLabel, statusLabel, sourceLabel, statusClass } from '../ui.js'

const router = useRouter(), route = useRoute()
const canWrite = canWriteMaster()
const canOrder = hasRole('planer')
const wizard = ref(null), cableWizard = ref(false), bulkWizard = ref(false), opDevices = ref(false), opEnabled = ref(false)
function bulkDone(r) { bulkWizard.value = false; if (r.workorder) router.push(`/workorders/${r.workorder.id}`); else reload() }
async function cableDone() { cableWizard.value = false; reload() }
const TITLES = { switch: t('Assistent: Gerät platzieren'), patchpanel: t('Assistent: Patchfeld platzieren'), placeholder: t('Assistent: Platzhalter einplanen'), vertical: t('Assistent: Hochkant-Gerät (PDU …) platzieren') }
async function wizardDone() { wizard.value = null; reload() }
// Up/Down aus Checkmk (nur Geräte mit Quelle „checkmk“); fällt Checkmk aus, bleibt die Liste ohne diese Angabe nutzbar
const cmkEnabled = ref(false), cmk = ref({})
const CMK = {
  up:      { label: 'Up', hint: 'Host antwortet', cls: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' },
  down:    { label: 'Down', hint: 'Host antwortet nicht', cls: 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400' },
  unreach: { label: 'nicht erreichbar', hint: 'Weg zum Host gestört (Parent ist down)', cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400' },
  pending: { label: 'offen', hint: 'Noch nicht geprüft', cls: 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-400' },
  missing: { label: 'unbekannt', hint: 'Kein Host mit diesem Namen in Checkmk', cls: 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-400' },
}
async function loadStates() {
  const list = items.value, ids = list.filter(d => d.source === 'checkmk').map(d => d.id)
  if (!cmkEnabled.value || !ids.length) return
  try { const r = await api.checkmkStates(ids); if (list === items.value) cmk.value = r } catch { cmk.value = {} }
}
const limit = 50
const items = ref([]), total = ref(0), offset = ref(0), sites = ref([]), error = ref('')
const f = reactive({ q: '', type: '', status: '', source: '', site_id: '', tag: '', location_id: route.query.location_id || '' })
const tags = ref([])
const selected = ref(new Set()), bulkOpen = ref(false), runsOpen = ref(false)
const pageAllSelected = computed(() => items.value.length > 0 && items.value.every(d => selected.value.has(d.id)))
function toggleOne(id) { const s = new Set(selected.value); s.has(id) ? s.delete(id) : s.add(id); selected.value = s }
function togglePage() { const s = new Set(selected.value); if (pageAllSelected.value) items.value.forEach(d => s.delete(d.id)); else items.value.forEach(d => s.add(d.id)); selected.value = s }
async function selectAllMatching() {
  try { const p = { limit: 500, offset: 0 }; for (const [k, v] of Object.entries(f)) if (v) p[k] = v; const r = await api.devices(p); selected.value = new Set(r.items.map(d => d.id)) } catch (e) { error.value = errText(e) }
}
function bulkDone2() { bulkOpen.value = false; selected.value = new Set(); load() }
const filterParams = computed(() => ({ q: f.q, type: f.type, status: f.status, source: f.source, site_id: f.site_id, tag: f.tag }))   // ohne Location: gilt nur für den Aufruf
function applyFilter(p) { for (const k of ['q', 'type', 'status', 'source', 'site_id', 'tag']) f[k] = p[k] ?? ''; reload() }
const form = ref(null), formError = ref('')
const exporting = ref(false)

function queryParams(extra) {
  const params = { ...extra }
  for (const [k, v] of Object.entries(f)) if (v) params[k] = v
  return params
}

async function load() {
  try {
    const params = queryParams({ limit, offset: offset.value })
    const r = await api.devices(params)
    items.value = r.items; total.value = r.total; error.value = ''
    cmk.value = {}; loadStates()
  } catch (e) { error.value = errText(e) }
}
function reload() { offset.value = 0; load() }
let timer
function reloadSoon() { clearTimeout(timer); timer = setTimeout(reload, 300) }
function page(dir) { offset.value = Math.max(0, offset.value + dir * limit); load() }

// Alle Treffer der Filter (nicht nur die angezeigte Seite); der Checkmk-Status wird dafür frisch geholt
async function exportCsv() {
  exporting.value = true
  try {
    const filters = queryParams({ limit: 1000 }), all = []
    for (let start = 0, n = 1; start < n; start += 1000) {
      const r = await api.devices({ ...filters, offset: start })
      all.push(...r.items); n = r.total
    }
    const states = {}
    let statesMissing = false
    if (cmkEnabled.value) {
      const ids = all.filter(d => d.source === 'checkmk').map(d => d.id)
      try {
        for (let i = 0; i < ids.length; i += 500) Object.assign(states, await api.checkmkStates(ids.slice(i, i + 500)))
      } catch { statesMissing = true }
    }
    const head = ['Hostname', 'Typ', 'Hersteller', 'Modell', 'Seriennummer', 'Mgmt-IP', 'Location', 'Ports', 'Status', ...(cmkEnabled.value ? ['Checkmk'] : []), 'Quelle'].map(h => t(h))
    const rows = [head, ...all.map(d => [d.hostname, typeLabel(d.type), d.vendor, d.model, d.serial, d.mgmt_ip, d.location_path, d.port_count, statusLabel(d.status),
      ...(cmkEnabled.value ? [CMK[states[d.id]] ? t(CMK[states[d.id]].label) : ''] : []), sourceLabel(d.source)])]
    const cell = x => { x = x == null ? '' : String(x); if (/^[=+\-@]/.test(x)) x = "'" + x; return /[;"\r\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x }
    const blob = new Blob(['\ufeff' + rows.map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'geraete.csv'; a.click(); URL.revokeObjectURL(a.href)
    error.value = statesMissing ? t('Checkmk nicht erreichbar – CSV ohne Up/Down exportiert') : ''
  } catch (e) { error.value = errText(e) }
  finally { exporting.value = false }
}

function openNew() { formError.value = ''; form.value = { hostname: '', type: 'switch', status: 'active', vendor: '', model: '' } }
async function create() {
  try { const d = await api.createDevice(form.value); form.value = null; router.push(`/devices/${d.id}`) }
  catch (e) { formError.value = errText(e) }
}

onMounted(async () => {
  try { sites.value = await api.sites() } catch {} ; try { tags.value = await api.tags() } catch {} ; load()
  api.checkmkStatus().then(s => { cmkEnabled.value = s.enabled; loadStates() }).catch(() => {})
  api.openplanStatus().then(s => { opEnabled.value = s.enabled }).catch(() => {})
})
</script>
