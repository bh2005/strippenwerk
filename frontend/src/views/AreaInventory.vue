<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t(cfg.title) }}</h1>
      <button :class="btnGhost" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t(cfg.intro) }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div class="flex gap-1 border-b border-slate-200 dark:border-slate-700">
      <button v-for="[k, l] in [['equipment', 'Einrichtungen'], ['cables', 'Verkabelung']]" :key="k" @click="tab = k"
        class="px-4 py-2 text-sm font-medium -mb-px border-b-2 transition-colors"
        :class="tab === k ? 'border-ks-600 text-ks-700 dark:text-ks-400' : 'border-transparent text-slate-500 hover:text-slate-700 dark:hover:text-slate-300'">{{ $t(l) }}</button>
    </div>

    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="q" :class="inp" :placeholder="$t('Name, Hersteller, Modell, Kabelnummer …')" @input="debounced" /></div>
      <div class="w-56"><label :class="lbl">{{ $t('Standort') }}</label>
          <select v-model="siteId" :class="inp" @change="load"><option :value="null">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }} · {{ s.name }}</option></select></div>
        <div v-if="tab === 'equipment'" class="w-56"><label :class="lbl">{{ $t('Typ') }}</label>
          <select v-model="type" :class="inp" @change="load"><option value="">{{ $t('alle') }}</option><option v-for="k in TYPES" :key="k" :value="k">{{ typeLabel(k) }}</option></select></div>
      <SavedFilters :key="area" :view="area" :params="savedParams" @apply="applyFilter" />
      <span class="text-xs text-slate-400 pb-2">{{ tab === 'equipment' ? $t('{n} Einrichtungen', { n: equipment.length }) : $t('{n} Kabel', { n: cables.length }) }}</span>
    </div>

    <div v-if="tab === 'equipment'" :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Modell') }}</th><th :class="th">{{ $t('IP') }}</th><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Ort') }}</th><th :class="th">{{ $t('Ports belegt') }}</th><th :class="th"></th></tr></thead>
        <tbody>
          <tr v-for="d in equipment" :key="d.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td"><router-link :to="'/devices/' + d.id" class="font-medium hover:underline">{{ d.hostname }}</router-link></td>
            <td :class="td" class="text-xs">{{ typeLabel(d.type) }}</td>
            <td :class="td" class="text-xs">{{ [d.vendor, d.model].filter(Boolean).join(' ') || '–' }}</td>
            <td :class="td" class="text-xs font-mono">{{ d.mgmt_ip || '–' }}</td>
            <td :class="td" class="text-xs">{{ d.site_code || '–' }}</td>
            <td :class="td" class="text-xs">{{ d.location || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ d.ports_used }} / {{ d.ports }}</td>
            <td :class="td" class="text-right"><button :class="btnLink" @click="journal = { type: 'device', id: d.id, title: d.hostname }">{{ $t('Journal') }}<span v-if="d.journal_count" class="ml-1 inline-block min-w-[1.25rem] rounded-full bg-ks-600 px-1 text-center text-[10px] font-semibold text-white">{{ d.journal_count }}</span></button></td>
          </tr>
          <tr v-if="!equipment.length"><td colspan="8" :class="td" class="text-slate-400">{{ $t('Keine Einrichtungen.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="tab === 'cables'" :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Kabel') }}</th><th :class="th">{{ $t('Bündel') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Aufbau') }}</th><th :class="th">{{ $t('Länge') }}</th><th :class="th">{{ $t('Von') }}</th><th :class="th">{{ $t('Nach') }}</th><th :class="th"></th></tr></thead>
        <tbody>
          <tr v-for="c in cables" :key="c.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td" class="text-xs whitespace-nowrap">{{ c.site_a === c.site_b || !c.site_b ? c.site_a : c.site_a + ' ↔ ' + c.site_b }}</td>
            <td :class="td" class="font-mono text-xs">{{ c.cable_label || '#' + c.id }}</td>
            <td :class="td" class="text-xs">{{ c.bundle_name || '–' }}</td>
            <td :class="td" class="text-xs">{{ c.cable_type }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ c.spec || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ c.length_m != null ? c.length_m + ' m' : '–' }}</td>
            <td :class="td" class="text-xs"><router-link :to="'/devices/' + c.port_a.device_id" class="hover:underline">{{ c.port_a.device_hostname }}</router-link>:{{ c.port_a.name }}</td>
            <td :class="td" class="text-xs"><router-link :to="'/devices/' + c.port_b.device_id" class="hover:underline">{{ c.port_b.device_hostname }}</router-link>:{{ c.port_b.name }}</td>
            <td :class="td" class="text-right"><button :class="btnLink" @click="journal = { type: 'cable', id: c.id, title: c.cable_label || '#' + c.id }">{{ $t('Journal') }}<span v-if="c.journal_count" class="ml-1 inline-block min-w-[1.25rem] rounded-full bg-ks-600 px-1 text-center text-[10px] font-semibold text-white">{{ c.journal_count }}</span></button></td>
          </tr>
          <tr v-if="!cables.length"><td colspan="9" :class="td" class="text-slate-400">{{ $t('Keine Kabel.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <SidePanel :open="!!journal" :title="$t('Journal') + ' – ' + (journal?.title || '')" @close="journal = null; load()">
      <JournalPanel v-if="journal" :object-type="journal.type" :object-id="journal.id" />
    </SidePanel>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api, errText, BUILDING_TYPES, SECURITY_TYPES } from '../api.js'
import { inp, lbl, card, th, td, btnGhost, btnLink, typeLabel } from '../ui.js'
import SidePanel from '../components/SidePanel.vue'
import JournalPanel from '../components/JournalPanel.vue'
import SavedFilters from '../components/SavedFilters.vue'

const props = defineProps({ area: { type: String, required: true } })
const AREAS = {
  building: { title: 'Gebäudetechnik', types: BUILDING_TYPES, file: 'gebaeudetechnik',
    intro: 'Gebäudeautomation, Klima, Lüftung, Heizung, Lichtsteuerung, Sensoren und Zähler mit ihrer Verkabelung (z. B. KNX). Die Ansichten sind lesend; geändert wird über Geräte, Kabel und Patchaufträge – nur mit der Freigabe für diesen Bereich.' },
  security: { title: 'Sicherheitstechnik', types: SECURITY_TYPES, file: 'sicherheitstechnik',
    intro: 'Brandmelde- und Einbruchmeldeanlagen, Zutritt und Video mit ihrer Verkabelung. Die Ansichten sind lesend; geändert wird über Geräte, Kabel und Patchaufträge – nur mit der Freigabe für diesen Bereich.' },
}
const cfg = computed(() => AREAS[props.area])
const TYPES = computed(() => cfg.value.types)
const tab = ref('equipment'), err = ref(''), q = ref(''), siteId = ref(null), type = ref('')
const sites = ref([]), equipment = ref([]), cables = ref([]), journal = ref(null)
let timer
const debounced = () => { clearTimeout(timer); timer = setTimeout(load, 300) }

/** Gespeicherte Filter: Reiter, Suche, Standort und Typ */
const savedParams = computed(() => ({ tab: tab.value, q: q.value.trim(), site_id: siteId.value, type: type.value }))
function applyFilter(p) { tab.value = p.tab || 'equipment'; q.value = p.q ?? ''; siteId.value = p.site_id ?? null; type.value = p.type ?? ''; load() }
async function load() {
  try {
    if (tab.value === 'equipment') equipment.value = await api.areaEquipment(props.area, { site_id: siteId.value || undefined, type: type.value || undefined, q: q.value.trim() || undefined })
    else cables.value = await api.areaCables(props.area, { q: q.value.trim() || undefined, site_id: siteId.value || undefined })
    err.value = ''
  } catch (e) { err.value = errText(e) }
}
function exportCsv() {
  const rows = tab.value === 'equipment'
    ? [['Name', 'Typ', 'Hersteller', 'Modell', 'IP', 'Standort', 'Ort', 'Ports', 'Ports belegt'], ...equipment.value.map(d => [d.hostname, typeLabel(d.type), d.vendor, d.model, d.mgmt_ip, d.site_code, d.location, d.ports, d.ports_used])]
    : [['Standort', 'Kabel', 'Bündel', 'Typ', 'Aufbau', 'Länge (m)', 'Von', 'Nach'], ...cables.value.map(c => [c.site_a === c.site_b || !c.site_b ? c.site_a : c.site_a + ' / ' + c.site_b, c.cable_label, c.bundle_name || '', c.cable_type, c.spec, c.length_m ?? '', `${c.port_a.device_hostname}:${c.port_a.name}`, `${c.port_b.device_hostname}:${c.port_b.name}`])]
  const cell = x => { x = x == null ? '' : String(x); if (/^[=+\-@]/.test(x)) x = "'" + x; return /[;"\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x }
  const blob = new Blob(['\ufeff' + rows.map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = cfg.value.file + (tab.value === 'equipment' ? '-einrichtungen.csv' : '-kabel.csv'); a.click(); URL.revokeObjectURL(a.href)
}
watch(tab, load)
watch(() => props.area, () => { type.value = ''; equipment.value = []; cables.value = []; load() })
onMounted(async () => { try { sites.value = await api.sites() } catch {} ; load() })
</script>
