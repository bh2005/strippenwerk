<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Energie') }}</h1>
      <button :class="btnGhost" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Einspeisungen, Transformatoren, Verteiler, USV, Sicherungen und Starkstromkabel. Die Ansichten sind lesend; geändert wird über Geräte, Kabel und Patchaufträge.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div class="flex gap-1 border-b border-slate-200 dark:border-slate-700">
      <button v-for="[k, l] in [['equipment', 'Einrichtungen'], ['capacity', 'Leistung (kVA)'], ['selectivity', 'Selektivität'], ['cables', 'Starkstromkabel']]" :key="k" @click="tab = k"
        class="px-4 py-2 text-sm font-medium -mb-px border-b-2 transition-colors"
        :class="tab === k ? 'border-ks-600 text-ks-700 dark:text-ks-400' : 'border-transparent text-slate-500 hover:text-slate-700 dark:hover:text-slate-300'">{{ $t(l) }}</button>
    </div>

    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="q" :class="inp" :placeholder="$t('Name, Hersteller, Modell, Kabelnummer …')" @input="debounced" /></div>
      <template v-if="true">
        <div class="w-56"><label :class="lbl">{{ $t('Standort') }}</label>
          <select v-model="siteId" :class="inp" @change="load"><option :value="null">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }} · {{ s.name }}</option></select></div>
        <div v-if="tab === 'equipment'" class="w-56"><label :class="lbl">{{ $t('Typ') }}</label>
          <select v-model="type" :class="inp" @change="load"><option value="">{{ $t('alle') }}</option><option v-for="k in TYPES" :key="k" :value="k">{{ typeLabel(k) }}</option></select></div>
      </template>
      <SavedFilters :view="'energy'" :params="savedParams" @apply="applyFilter" />
      <span class="text-xs text-slate-400 pb-2">{{ tab === 'equipment' ? $t('{n} Einrichtungen', { n: equipment.length }) : tab === 'capacity' ? $t('{n} Einrichtungen', { n: capacity.length }) : tab === 'selectivity' ? $t('{n} Paare', { n: pairs.length }) : $t('{n} Kabel', { n: cables.length }) }}</span>
    </div>

    <div v-if="tab === 'equipment'" :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Modell') }}</th><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Ort') }}</th><th :class="th">{{ $t('Ports belegt') }}</th><th :class="th"></th></tr></thead>
        <tbody>
          <tr v-for="d in equipment" :key="d.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td"><router-link :to="'/devices/' + d.id" class="font-medium hover:underline">{{ d.hostname }}</router-link></td>
            <td :class="td" class="text-xs">{{ typeLabel(d.type) }}</td>
            <td :class="td" class="text-xs">{{ [d.vendor, d.model].filter(Boolean).join(' ') || '–' }}</td>
            <td :class="td" class="text-xs">{{ d.site_code || '–' }}</td>
            <td :class="td" class="text-xs">{{ d.location || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ d.ports_used }} / {{ d.ports }}</td>
            <td :class="td" class="text-right"><button :class="btnLink" @click="journal = { type: 'device', id: d.id, title: d.hostname }">{{ $t('Journal') }}<span v-if="d.journal_count" class="ml-1 inline-block min-w-[1.25rem] rounded-full bg-ks-600 px-1 text-center text-[10px] font-semibold text-white">{{ d.journal_count }}</span></button></td>
          </tr>
          <tr v-if="!equipment.length"><td colspan="7" :class="td" class="text-slate-400">{{ $t('Keine Einrichtungen.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="tab === 'capacity'" :class="card" class="overflow-x-auto">
      <p class="px-3 pt-3 text-xs text-slate-500 dark:text-slate-400">{{ $t('Nennleistung und geplante Last pflegst du am Gerät (Trafo, Verteiler, Sicherung). Die Last eines Abgangs wird dem speisenden Gerät angerechnet; die Speiserichtung folgt den Kabeln (Trafo → Verteiler → Sicherung).') }}</p>
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Nennleistung') }}</th><th :class="th">{{ $t('Geplant') }}</th><th :class="th">{{ $t('Frei') }}</th><th :class="th" style="min-width:10rem">{{ $t('Auslastung') }}</th><th :class="th">{{ $t('Je Phase L1 / L2 / L3') }}</th><th :class="th">{{ $t('Speisung') }}</th><th :class="th">{{ $t('Abgänge') }}</th></tr></thead>
        <tbody>
          <tr v-for="d in capacity" :key="d.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td"><router-link :to="'/devices/' + d.id" class="font-medium hover:underline">{{ d.hostname }}</router-link></td>
            <td :class="td" class="text-xs">{{ typeLabel(d.type) }}</td>
            <td :class="td" class="text-xs">{{ d.site_code || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ d.rated_kva != null ? d.rated_kva + ' kVA' : '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ d.planned_kva }} kVA</td>
            <td :class="td" class="text-xs whitespace-nowrap font-semibold" :style="{ color: stateColor(d.state) }">{{ d.free_kva != null ? d.free_kva + ' kVA' : '–' }}</td>
            <td :class="td">
              <div v-if="d.used_pct != null" class="h-2 rounded bg-slate-200 dark:bg-slate-700" :title="d.used_pct + ' %'"><div class="h-2 rounded" :style="{ width: Math.min(100, d.used_pct) + '%', background: stateColor(d.state) }"></div></div>
              <span v-if="d.used_pct != null" class="text-[10px] text-slate-400">{{ d.used_pct }} %</span><span v-else class="text-xs text-slate-400">{{ $t('Nennleistung fehlt') }}</span>
            </td>
            <td :class="td" class="text-xs whitespace-nowrap">
              <template v-if="d.phases_kva"><span :style="d.phase_state ? { color: stateColor(d.phase_state) } : {}" class="font-semibold">{{ d.phase_pct ? d.phase_pct.map(v => v + ' %').join(' / ') : d.phases_kva.join(' / ') + ' kVA' }}</span>
                <span v-if="d.phases_estimated" class="text-slate-400" :title="$t('Abgänge ohne Phasenangabe sind gleichmäßig verteilt')"> ≈</span></template>
              <template v-else>–</template>
            </td>
            <td :class="td" class="text-xs">
              <span :class="d.supply === 'none' ? 'text-red-600 dark:text-red-400 font-semibold' : d.supply === 'single' ? 'text-amber-600 dark:text-amber-400' : ''">{{ supplyLabel(d.supply) }}</span>
              <div v-if="d.feeders.length" class="text-[10px] text-slate-400">{{ d.feeders.map(f => f.hostname).join(' + ') }}</div>
              <div v-if="d.n1_kva != null" class="text-[10px]" :class="d.n1_state === 'fail' ? 'text-red-600 dark:text-red-400 font-semibold' : 'text-slate-400'"
                :title="$t('Last, wenn eine andere Einspeisung der redundant versorgten Abgänge ausfällt')">{{ $t('N-1: {v} kVA', { v: d.n1_kva }) }}<template v-if="d.n1_state === 'fail'"> – {{ $t('Überlast') }}</template></div>
            </td>
            <td :class="td" class="text-xs">{{ d.children.map(k => k.hostname + ' (' + k.load_kva + ')').join(', ') || '–' }}</td>
          </tr>
          <tr v-if="!capacity.length"><td colspan="10" :class="td" class="text-slate-400">{{ $t('Keine Einrichtungen.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="tab === 'selectivity'" :class="card" class="overflow-x-auto">
      <p class="px-3 pt-3 text-xs text-slate-500 dark:text-slate-400">{{ $t('Grobprüfung aus Bemessungsstrom und Charakteristik am Gerät. Sie ersetzt keinen Selektivitätsnachweis nach Herstellerangaben.') }}</p>
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Ergebnis') }}</th><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Vorgeschaltet') }}</th><th :class="th">{{ $t('Nachgeschaltet') }}</th><th :class="th">{{ $t('Verhältnis') }}</th><th :class="th">{{ $t('Begründung') }}</th></tr></thead>
        <tbody>
          <tr v-for="r in pairs" :key="r.up.id + '-' + r.down.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td" class="text-xs font-semibold" :style="{ color: stateColor(PAIR[r.state][1]) }">{{ $t(PAIR[r.state][0]) }}</td>
            <td :class="td" class="text-xs">{{ r.site_code || '–' }}</td>
            <td v-for="x in [r.up, r.down]" :key="x.id" :class="td"><router-link :to="'/devices/' + x.id" class="font-medium hover:underline">{{ x.hostname }}</router-link> <span class="text-xs text-slate-400">{{ x.rated_a }} A {{ x.trip_char }}</span></td>
            <td :class="td" class="text-xs">{{ r.ratio }}</td>
            <td :class="td" class="text-xs">{{ $t(r.reason) }}</td>
          </tr>
          <tr v-if="!pairs.length"><td colspan="6" :class="td" class="text-slate-400">{{ $t('Keine Paare. Dafür brauchen mindestens zwei verbundene Schutzorgane einen Bemessungsstrom.') }}</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="tab === 'cables'" :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Kabel') }}</th><th :class="th">{{ $t('Bündel') }}</th><th :class="th">{{ $t('Typ') }}</th><th :class="th">{{ $t('Aufbau') }}</th><th :class="th">{{ $t('Länge') }}</th><th :class="th">{{ $t('Von') }}</th><th :class="th">{{ $t('Nach') }}</th><th :class="th">{{ $t('Speist') }}</th><th :class="th"></th></tr></thead>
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
            <td :class="td" class="text-xs">
              <select :value="c.feed_dir || 'auto'" :class="inp" class="!w-auto !py-0.5 text-xs" :disabled="!canFeed" :title="$t('Speiserichtung: automatisch aus Gerätetyp (Trafo → Verteiler → Sicherung) und Seite A, oder ausdrücklich festlegen')" @change="setFeed(c, $event.target.value)">
                <option value="auto">{{ $t('automatisch') }}</option><option value="a_to_b">{{ $t('Von → Nach') }}</option><option value="b_to_a">{{ $t('Nach → Von') }}</option></select>
            </td>
            <td :class="td" class="text-right"><button :class="btnLink" @click="journal = { type: 'cable', id: c.id, title: c.cable_label || '#' + c.id }">{{ $t('Journal') }}<span v-if="c.journal_count" class="ml-1 inline-block min-w-[1.25rem] rounded-full bg-ks-600 px-1 text-center text-[10px] font-semibold text-white">{{ c.journal_count }}</span></button></td>
          </tr>
          <tr v-if="!cables.length"><td colspan="10" :class="td" class="text-slate-400">{{ $t('Keine Kabel.') }}</td></tr>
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
import { t } from '../i18n.js'
import { api, errText, hasRole } from '../api.js'
import { inp, lbl, card, th, td, btnGhost, btnLink, typeLabel } from '../ui.js'
import SidePanel from '../components/SidePanel.vue'
import JournalPanel from '../components/JournalPanel.vue'
import SavedFilters from '../components/SavedFilters.vue'

const TYPES = ['transformer', 'distribution', 'fuse', 'ups', 'pdu', 'power_supply']
const tab = ref('equipment'), err = ref(''), q = ref(''), siteId = ref(null), type = ref('')
const canFeed = hasRole('planer', 'techniker')
async function setFeed(c, v) {
  try { const r = await api.setCableFeed(c.id, v); c.feed_dir = r.feed_dir; err.value = '' } catch (e) { await load(); err.value = errText(e) }
}
const SUPPLY = { source: 'Quelle', none: 'ohne Speisung', single: 'einfach', redundant: 'redundant' }
const supplyLabel = k => t(SUPPLY[k] || k)
const sites = ref([]), equipment = ref([]), cables = ref([]), capacity = ref([]), pairs = ref([]), journal = ref(null)
const PAIR = { ok: ['selektiv', 'ok'], check: ['prüfen', 'warn'], fail: ['nicht selektiv', 'over'] }
const stateColor = s => ({ over: '#dc2626', warn: '#d97706', ok: '#16a34a' }[s] || '#94a3b8')
let timer
const debounced = () => { clearTimeout(timer); timer = setTimeout(load, 300) }

/** Gespeicherte Filter: Reiter, Suche, Standort und Typ */
const savedParams = computed(() => ({ tab: tab.value, q: q.value.trim(), site_id: siteId.value, type: type.value }))
function applyFilter(p) { tab.value = p.tab || 'equipment'; q.value = p.q ?? ''; siteId.value = p.site_id ?? null; type.value = p.type ?? ''; load() }
async function load() {
  try {
    if (tab.value === 'equipment') equipment.value = await api.energyEquipment({ site_id: siteId.value || undefined, type: type.value || undefined, q: q.value.trim() || undefined })
    else if (tab.value === 'capacity') capacity.value = await api.energyCapacity({ site_id: siteId.value || undefined })
    else if (tab.value === 'selectivity') pairs.value = await api.energySelectivity({ site_id: siteId.value || undefined })
    else cables.value = await api.energyCables({ q: q.value.trim() || undefined, site_id: siteId.value || undefined })
    err.value = ''
  } catch (e) { err.value = errText(e) }
}
function exportCsv() {
  const rows = tab.value === 'equipment'
    ? [['Name', 'Typ', 'Hersteller', 'Modell', 'Standort', 'Ort', 'Ports', 'Ports belegt'], ...equipment.value.map(d => [d.hostname, typeLabel(d.type), d.vendor, d.model, d.site_code, d.location, d.ports, d.ports_used])]
    : tab.value === 'capacity'
    ? [['Name', 'Typ', 'Standort', 'Nennleistung (kVA)', 'Geplant (kVA)', 'Frei (kVA)', 'Auslastung (%)', 'Speisung', 'Einspeisungen', 'N-1 (kVA)'], ...capacity.value.map(d => [d.hostname, typeLabel(d.type), d.site_code, d.rated_kva ?? '', d.planned_kva, d.free_kva ?? '', d.used_pct ?? '', supplyLabel(d.supply), d.feeders.map(f => f.hostname).join(' + '), d.n1_kva ?? ''])]
    : tab.value === 'selectivity'
    ? [['Ergebnis', 'Standort', 'Vorgeschaltet', 'A', 'Charakteristik', 'Nachgeschaltet', 'A', 'Charakteristik', 'Begründung'], ...pairs.value.map(r => [PAIR[r.state][0], r.site_code, r.up.hostname, r.up.rated_a, r.up.trip_char, r.down.hostname, r.down.rated_a, r.down.trip_char, r.reason])]
    : [['Standort', 'Kabel', 'Bündel', 'Typ', 'Aufbau', 'Länge (m)', 'Von', 'Nach'], ...cables.value.map(c => [c.site_a === c.site_b || !c.site_b ? c.site_a : c.site_a + ' / ' + c.site_b, c.cable_label, c.bundle_name || '', c.cable_type, c.spec, c.length_m ?? '', `${c.port_a.device_hostname}:${c.port_a.name}`, `${c.port_b.device_hostname}:${c.port_b.name}`])]
  const cell = x => { x = x == null ? '' : String(x); if (/^[=+\-@]/.test(x)) x = "'" + x; return /[;"\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x }
  const blob = new Blob(['\ufeff' + rows.map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = tab.value === 'equipment' ? 'energie-einrichtungen.csv' : tab.value === 'capacity' ? 'energie-leistung.csv' : tab.value === 'selectivity' ? 'energie-selektivitaet.csv' : 'energie-kabel.csv'; a.click(); URL.revokeObjectURL(a.href)
}
watch(tab, load)
onMounted(async () => { try { sites.value = await api.sites() } catch {} ; load() })
</script>
