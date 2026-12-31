<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Ansprechpartner') }}</h1>
      <button :class="btnGhost" :disabled="!rows.length" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Wer ist zuständig? Verantwortliche und Kontakte aller Standorte, Räume/Racks und WAN-Leitungen auf einen Blick – Benutzer mit Standort-Rolle (Administrator, Planer) und die im Kontaktverzeichnis verknüpften Personen. Gepflegt wird am Objekt unter „Kontakte“.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="f.q" :class="inp" :placeholder="$t('Name, Firma, Telefon, E-Mail, Objekt …')" /></div>
      <div class="w-48"><label :class="lbl">{{ $t('Standort') }}</label>
        <select v-model="f.site_id" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }}</option></select></div>
      <div class="w-56"><label :class="lbl">{{ $t('Rolle') }}</label>
        <select v-model="f.role" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="r in roles" :key="r" :value="r">{{ r }}</option></select></div>
      <div class="w-44"><label :class="lbl">{{ $t('Objektart') }}</label>
        <select v-model="f.object_type" :class="inp"><option value="">{{ $t('alle') }}</option><option value="site">{{ $t('Standort') }}</option><option value="location">{{ $t('Raum / Rack') }}</option><option value="wan">{{ $t('WAN-Leitung') }}</option></select></div>
      <div class="w-44"><label :class="lbl">{{ $t('Herkunft') }}</label>
        <select v-model="f.kind" :class="inp"><option value="">{{ $t('alle') }}</option><option value="user">{{ $t('Benutzer (Standort-Rolle)') }}</option><option value="contact">{{ $t('Kontaktverzeichnis') }}</option></select></div>
      <button v-if="filtered" :class="btnLink" class="pb-2" @click="reset">{{ $t('Filter zurücksetzen') }}</button>
      <SavedFilters view="contacts" class="pb-1" :params="f" @apply="p => { f = { ...emptyF(), ...p } }" />
      <span class="text-xs text-slate-400 pb-2">{{ $t('{n} Einträge', { n: total }) }}</span>
    </div>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr>
          <th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Objekt') }}</th><th :class="th">{{ $t('Rolle') }}</th><th :class="th">{{ $t('Name') }}</th>
          <th :class="th">{{ $t('Firma') }}</th><th :class="th">{{ $t('E-Mail') }}</th><th :class="th">{{ $t('Telefon') }}</th><th :class="th">{{ $t('Mobil') }}</th>
        </tr></thead>
        <tbody>
          <tr v-if="!rows.length"><td colspan="8" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Einträge') }}{{ filtered ? ' ' + $t('für diese Filter') : '' }}.</td></tr>
          <tr v-for="(r, i) in rows" :key="i" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td" class="font-mono text-xs whitespace-nowrap">{{ r.site }}</td>
            <td :class="td" class="text-xs"><span class="text-slate-400">{{ objLabel(r.object_type) }}</span> {{ r.object }}</td>
            <td :class="td" class="text-xs">{{ r.role || '–' }}</td>
            <td :class="td" class="font-medium">{{ r.name }}<span v-if="r.kind === 'user'" class="ml-1 text-[10px] text-slate-400" :title="$t('Benutzer mit Standort-Rolle')">●</span></td>
            <td :class="td" class="text-xs">{{ r.org || '–' }}</td>
            <td :class="td" class="text-xs"><a v-if="r.email" :href="'mailto:' + r.email" class="hover:underline">{{ r.email }}</a><template v-else>–</template></td>
            <td :class="td" class="text-xs whitespace-nowrap"><a v-if="r.phone" :href="'tel:' + tel(r.phone)" class="hover:underline">{{ r.phone }}</a><template v-else>–</template></td>
            <td :class="td" class="text-xs whitespace-nowrap"><a v-if="r.mobile" :href="'tel:' + tel(r.mobile)" class="hover:underline">{{ r.mobile }}</a><template v-else>–</template></td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="total > rows.length" class="text-xs text-slate-400">{{ $t('Es werden die ersten {n} Einträge angezeigt – Filter einengen.', { n: rows.length }) }}</p>
  </div>
</template>

<script setup>
import SavedFilters from '../components/SavedFilters.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, th, td, btnGhost, btnLink } from '../ui.js'
import { t } from '../i18n.js'

/** Übersicht der Verantwortlichen und Kontakte (nur lesend); Rechte wie am Objekt, Filter werden serverseitig angewandt. */
const emptyF = () => ({ q: '', site_id: '', role: '', object_type: '', kind: '' })
const f = ref(emptyF())
const rows = ref([]), total = ref(0), roles = ref([]), sites = ref([]), err = ref('')
const filtered = computed(() => Object.values(f.value).some(Boolean))
const objLabel = o => t(({ site: 'Standort', location: 'Raum/Rack', wan: 'WAN' })[o] || o)
const tel = s => s.replace(/[^\d+]/g, '')
let timer
async function load() {
  try {
    const params = {}
    for (const [k, v] of Object.entries(f.value)) if (v) params[k] = v
    const r = await api.contactOverview(params)
    rows.value = r.rows; total.value = r.total; err.value = ''
    if (!filtered.value) { roles.value = r.roles; sites.value = r.sites }                 // Auswahllisten aus dem ungefilterten Stand
  } catch (e) { err.value = errText(e) }
}
function reset() { f.value = emptyF() }
watch(f, () => { clearTimeout(timer); timer = setTimeout(load, 250) }, { deep: true })
function exportCsv() {
  const head = ['Standort', 'Objektart', 'Objekt', 'Rolle', 'Name', 'Firma', 'E-Mail', 'Telefon', 'Mobil']
  const data = rows.value.map(r => [r.site, objLabel(r.object_type), r.object, r.role, r.name, r.org, r.email, r.phone, r.mobile])
  const cell = x => { x = x == null ? '' : String(x); if (/^[=+\-@]/.test(x)) x = "'" + x; return /[;"\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x }
  const blob = new Blob(['\ufeff' + [head, ...data].map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'ansprechpartner.csv'; a.click(); URL.revokeObjectURL(a.href)
}
onMounted(load)
</script>
