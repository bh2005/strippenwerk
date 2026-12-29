<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Kabelliste') }}</h1>
      <button :class="btnGhost" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Zeigt Kabelbündel und fest verlegte Kabel (beide Enden an Patchfeld oder Dose), keine Patchkabel zu aktiven Geräten.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="q" :class="inp" :placeholder="$t('Kabelnummer, Notiz, Messprotokoll …')" @input="debounced" /></div>
      <div class="w-48"><label :class="lbl">{{ $t('Kabelart') }}</label>
        <select v-model="type" :class="inp" @change="load"><option value="">{{ $t('alle') }}</option><option v-for="ty in types" :key="ty.name" :value="ty.name">{{ ty.name }}</option></select></div>
      <div class="w-52"><label :class="lbl">{{ $t('Standort') }}</label>
        <select v-model="siteId" :class="inp" @change="load"><option value="">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }} – {{ s.name }}</option></select></div>
      <div v-if="tags.length" class="w-44"><label :class="lbl">{{ $t('Tag') }}</label>
        <select v-model="tag" :class="inp" @change="load"><option value="">{{ $t('alle') }}</option><option v-for="g in tags" :key="g.id" :value="g.id">{{ g.name }}</option></select></div>
      <label class="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300 pb-2"><input v-model="grouped" type="checkbox" /> {{ $t('nach Standort gruppieren') }}</label>
      <div class="w-56"><label :class="lbl">{{ $t('Umfang') }}</label>
        <select v-model="scope" :class="inp" @change="load">
          <option value="fixed">{{ $t('Bündel und feste Kabel') }}</option>
          <option value="bundle">{{ $t('nur in Bündeln') }}</option>
          <option value="all">{{ $t('alle Kabel (inkl. Patchkabel)') }}</option>
        </select></div>
      <span class="text-xs text-slate-400 pb-2">{{ $t('{n} Kabel', { n: shown.length }) }}<span v-if="totalLen"> · {{ totalLen }} m</span></span>
    </div>

    <SavedFilters view="cables" :params="filterParams" @apply="applyFilter" />

    <div v-if="canWrite && selected.size" class="flex flex-wrap items-center gap-3 rounded-lg border border-ks-200 dark:border-ks-700 bg-ks-50 dark:bg-slate-700/40 px-3 py-2 text-sm">
      <span class="font-medium text-slate-700 dark:text-slate-200">{{ $t('{n} ausgewählt', { n: selected.size }) }}</span>
      <button :class="btnPrimary" @click="bulkOpen = true">{{ $t('Massenänderung …') }}</button>
      <button :class="btnLink" @click="runsOpen = true">{{ $t('Letzte Massenänderungen') }}</button>
      <button :class="btnLink" @click="selected = new Set()">{{ $t('Auswahl aufheben') }}</button>
    </div>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr>
          <th v-if="canWrite" :class="th" class="w-8"><input type="checkbox" :checked="allSelected" :title="$t('Alle angezeigten auswählen')" @change="toggleAll" /></th>
          <th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Kabel') }}</th><th :class="th">{{ $t('Bündel') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Aufbau') }}</th>
          <th :class="th">{{ $t('Länge') }}</th><th :class="th">{{ $t('Von') }}</th><th :class="th">{{ $t('Nach') }}</th><th :class="th">{{ $t('Messung') }}</th><th :class="th"></th>
        </tr></thead>
        <tbody>
          <template v-for="(c, i) in shown" :key="c.id">
          <tr v-if="grouped && (i === 0 || siteLabel(shown[i - 1]) !== siteLabel(c))" class="bg-slate-50 dark:bg-slate-800/60">
            <td :colspan="canWrite ? 11 : 10" :class="td" class="text-xs font-semibold text-slate-600 dark:text-slate-300">{{ siteLabel(c) || $t('ohne Standort') }} <span class="font-normal text-slate-400">· {{ $t('{n} Kabel', { n: shown.filter(x => siteLabel(x) === siteLabel(c)).length }) }}</span></td>
          </tr>
          <tr class="border-t border-slate-100 dark:border-slate-700">
            <td v-if="canWrite" :class="td"><input type="checkbox" :checked="selected.has(c.id)" @change="toggleOne(c.id)" /></td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ siteLabel(c) || '–' }}</td>
            <td :class="td" class="font-mono text-xs">{{ c.cable_label || '#' + c.id }}<span v-if="c.provisional" class="ml-1 text-amber-600" :title="$t('vorläufig')">●</span></td>
            <td :class="td" class="text-xs">{{ c.bundle_name || '–' }}</td>
            <td :class="td" class="text-xs">{{ c.cable_type }}<span v-if="c.fiber_count"> · {{ c.fiber_count }}</span></td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ c.spec || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ c.length_m != null ? c.length_m + ' m' : '–' }}</td>
            <td :class="td" class="text-xs"><router-link :to="'/devices/' + c.port_a.device_id" class="hover:underline">{{ c.port_a.device_hostname }}</router-link>:{{ c.port_a.name }}</td>
            <td :class="td" class="text-xs"><router-link :to="'/devices/' + c.port_b.device_id" class="hover:underline">{{ c.port_b.device_hostname }}</router-link>:{{ c.port_b.name }}</td>
            <td :class="td" class="text-xs">{{ c.measurement_ok === null ? '–' : (c.measurement_ok ? 'ok' : $t('nicht ok')) }}<span v-if="c.measurement_ref" class="text-slate-400"> · {{ c.measurement_ref }}</span></td>
            <td :class="td" class="text-right"><button :class="btnLink" :title="$t('Journal-Einträge dieses Kabels')" @click="journalFor = c">{{ $t('Journal') }}<span v-if="c.journal_count" class="ml-1 inline-block min-w-[1.25rem] rounded-full bg-ks-600 px-1 text-center text-[10px] font-semibold text-white">{{ c.journal_count }}</span></button></td>
          </tr>
          </template>
          <tr v-if="!shown.length"><td :colspan="canWrite ? 11 : 10" :class="td" class="text-slate-400">{{ $t('Keine Kabel.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <BulkEditDialog v-if="bulkOpen" kind="cable" :ids="[...selected]" @close="bulkOpen = false" @done="bulkDone" />
    <BulkRuns v-if="runsOpen" @close="runsOpen = false" @changed="load" />

    <SidePanel :open="!!journalFor" :title="$t('Journal') + ' – ' + (journalFor?.cable_label || '#' + journalFor?.id)" @close="journalFor = null; load()">
      <p v-if="journalFor" class="text-xs text-slate-500">{{ journalFor.port_a.device_hostname }}:{{ journalFor.port_a.name }} ↔ {{ journalFor.port_b.device_hostname }}:{{ journalFor.port_b.name }}</p>
      <MetaPanel v-if="journalFor" object-type="cable" :object-id="journalFor.id" />
      <JournalPanel v-if="journalFor" object-type="cable" :object-id="journalFor.id" />
      <AttachmentsPanel v-if="journalFor" object-type="cable" :object-id="journalFor.id" />
    </SidePanel>
  </div>
</template>

<script setup>
import { t } from '../i18n.js'
import { computed, onMounted, ref } from 'vue'
import { api, errText, getToken, canWriteMaster } from '../api.js'
import { inp, lbl, card, th, td, btnGhost, btnLink, btnPrimary } from '../ui.js'
import BulkEditDialog from '../components/BulkEditDialog.vue'
import BulkRuns from '../components/BulkRuns.vue'
import SidePanel from '../components/SidePanel.vue'
import JournalPanel from '../components/JournalPanel.vue'
import AttachmentsPanel from '../components/AttachmentsPanel.vue'
import MetaPanel from '../components/MetaPanel.vue'
import SavedFilters from '../components/SavedFilters.vue'

const canWrite = canWriteMaster()
const selected = ref(new Set()), bulkOpen = ref(false), runsOpen = ref(false)
const allSelected = computed(() => shown.value.length > 0 && shown.value.every(c => selected.value.has(c.id)))
function toggleOne(id) { const s = new Set(selected.value); s.has(id) ? s.delete(id) : s.add(id); selected.value = s }
function toggleAll() { const s = new Set(selected.value); if (allSelected.value) shown.value.forEach(c => s.delete(c.id)); else shown.value.forEach(c => s.add(c.id)); selected.value = s }
function bulkDone() { bulkOpen.value = false; selected.value = new Set(); load() }
const rows = ref([]), types = ref([]), sites = ref([]), err = ref('')
const siteId = ref(''), grouped = ref(false)
const q = ref(''), type = ref(''), scope = ref('fixed'), journalFor = ref(null), tag = ref(''), tags = ref([])
const filterParams = computed(() => ({ q: q.value, type: type.value, siteId: siteId.value, scope: scope.value === 'fixed' ? '' : scope.value, grouped: grouped.value, tag: tag.value }))
function applyFilter(p) { q.value = p.q ?? ''; type.value = p.type ?? ''; siteId.value = p.siteId ?? ''; scope.value = p.scope || 'fixed'; grouped.value = !!p.grouped; tag.value = p.tag ?? ''; load() }
let timer
const debounced = () => { clearTimeout(timer); timer = setTimeout(load, 300) }
const siteLabel = c => c.site_a === c.site_b || !c.site_b ? c.site_a : c.site_a + ' ↔ ' + c.site_b
const base = computed(() => scope.value === 'bundle' ? rows.value.filter(c => c.bundle_id) : rows.value)
const shown = computed(() => grouped.value ? [...base.value].sort((a, b) => siteLabel(a).localeCompare(siteLabel(b)) || (a.cable_label || '').localeCompare(b.cable_label || '')) : base.value)
const totalLen = computed(() => Math.round(shown.value.reduce((s, c) => s + (c.length_m || 0), 0) * 10) / 10)

async function load() {
  try {
    const p = {}
    if (scope.value !== 'all') p.fixed = true
    if (type.value) p.cable_type = type.value
    if (q.value.trim()) p.q = q.value.trim()
    if (siteId.value) p.site_id = siteId.value
    if (tag.value) p.tag = tag.value
    rows.value = await api.cables(p); err.value = ''
  } catch (e) { err.value = errText(e) }
}
async function exportCsv() {
  const r = await fetch(`/api/cables/export.csv?fixed=${scope.value !== 'all'}${siteId.value ? '&site_id=' + siteId.value : ''}`, { headers: { 'X-Auth-Token': getToken() } })
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = 'kabelliste.csv'; a.click(); URL.revokeObjectURL(a.href)
}
onMounted(async () => { try { types.value = await api.cableTypes() } catch {} ; try { sites.value = await api.sites() } catch {} ; try { tags.value = await api.tags() } catch {} ; load() })
</script>
