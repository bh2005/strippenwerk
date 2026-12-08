<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Port-Reservierungen') }}</h1>
      <div class="flex gap-2 items-center flex-wrap">
        <input v-model="q" :class="inp" class="!w-56 !py-1.5" :placeholder="$t('Zweck, Gerät, Person …')" @input="debouncedLoad" />
        <select v-model="filter" :class="inp" class="!w-40 !py-1.5" @change="load">
          <option value="">{{ $t('alle') }}</option><option value="valid">{{ $t('gültig') }}</option><option value="expired">{{ $t('abgelaufen') }}</option>
        </select>
      </div>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">
      {{ $t('Reservierte Ports gelten in den Assistenten nicht als frei. Wer sie verbinden oder in einem Auftrag verplanen will, bekommt eine Rückfrage. Reservieren: auf der Geräteseite Ports ankreuzen → „Reservieren“. Abgelaufene Reservierungen blockieren nichts mehr.') }}
    </p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
    <p v-if="msg" class="text-sm text-green-600 dark:text-green-400">{{ msg }}</p>

    <div v-for="g in groups" :key="g.purpose" :class="card" class="overflow-hidden">
      <div class="px-4 py-2 flex items-center gap-3 flex-wrap border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-700/40">
        <input v-if="canReserve" type="checkbox" :checked="g.rows.every(r => picked.has(r.id))" @change="pickGroup(g, $event.target.checked)" />
        <span class="font-medium text-slate-800 dark:text-slate-100">{{ g.purpose }}</span>
        <span class="text-xs text-slate-400">{{ $t('{n} Port(s)', { n: g.rows.length }) }}</span>
      </div>
      <table class="w-full text-sm">
        <tbody>
          <tr v-for="r in g.rows" :key="r.id" class="border-t first:border-t-0 border-slate-100 dark:border-slate-700" :class="r.expired ? 'text-slate-400' : ''">
            <td v-if="canReserve" :class="td" class="w-6"><input type="checkbox" :checked="picked.has(r.id)" @change="toggle(r.id)" /></td>
            <td :class="td" class="font-mono text-xs"><router-link :to="`/devices/${r.device_id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ r.hostname }}:{{ r.port }}</router-link></td>
            <td :class="td" class="text-xs text-slate-500">{{ r.location }}</td>
            <td :class="td" class="text-xs">{{ r.reserved_by }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">
              <span v-if="r.expired" class="text-red-500 dark:text-red-400">{{ $t('abgelaufen {d}', { d: fmtDate(r.until) }) }}</span>
              <span v-else-if="r.until">{{ $t('bis {d}', { d: fmtDate(r.until) }) }}</span><span v-else class="text-slate-400">{{ $t('unbefristet') }}</span>
            </td>
            <td :class="td" class="text-xs">
              <router-link v-if="r.workorder" :to="`/workorders/${r.workorder.id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ r.workorder.number }}</router-link>
              <span v-if="r.busy" class="ml-2 text-amber-600 dark:text-amber-400" :title="$t('An diesem Port steckt bereits ein Kabel')">{{ $t('belegt') }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!loading && !rows.length" class="text-sm text-slate-400">{{ $t('Keine Reservierungen.') }}</p>

    <div :class="card" class="overflow-hidden">
      <div class="px-4 py-2 flex items-center gap-3 flex-wrap bg-slate-50 dark:bg-slate-700/40">
        <span class="font-medium text-slate-800 dark:text-slate-100">{{ $t('HE-Reservierungen (Rack)') }}</span>
        <span class="text-xs text-slate-400">{{ $t('Höheneinheiten für ein Projekt freihalten – beim Einbau eines Geräts kommt eine Rückfrage.') }}</span>
      </div>
      <div v-if="canReserve" class="p-3 grid grid-cols-2 md:grid-cols-7 gap-2 items-end border-b border-slate-100 dark:border-slate-700">
        <div class="md:col-span-2"><label class="text-xs text-slate-500">{{ $t('Rack') }}</label>
          <select v-model="rr.location_id" :class="inp"><option :value="null">–</option><option v-for="l in racks" :key="l.id" :value="l.id">{{ l.path }}</option></select></div>
        <div><label class="text-xs text-slate-500">{{ $t('ab HE') }}</label><input v-model.number="rr.position" type="number" min="1" :class="inp" /></div>
        <div><label class="text-xs text-slate-500">{{ $t('Höhe (HE)') }}</label><input v-model.number="rr.height_u" type="number" min="1" :class="inp" /></div>
        <div><label class="text-xs text-slate-500">{{ $t('Seite') }}</label>
          <select v-model="rr.mount_side" :class="inp"><option value="both">{{ $t('beide') }}</option><option value="front">{{ $t('vorne') }}</option><option value="rear">{{ $t('hinten') }}</option></select></div>
        <div><label class="text-xs text-slate-500">{{ $t('Zweck') }}</label><input v-model="rr.purpose" :class="inp" maxlength="200" /></div>
        <div class="flex gap-2 items-end"><div class="flex-1"><label class="text-xs text-slate-500">{{ $t('bis') }}</label><input v-model="rr.until" type="date" :class="inp" /></div>
          <button :class="btnPrimary" @click="addRack">{{ $t('Reservieren') }}</button></div>
      </div>
      <table v-if="rackRows.length" class="w-full text-sm">
        <tbody>
          <tr v-for="r in rackRows" :key="r.id" class="border-t first:border-t-0 border-slate-100 dark:border-slate-700" :class="r.expired ? 'text-slate-400' : ''">
            <td :class="td" class="text-xs">{{ r.location }}</td>
            <td :class="td" class="font-mono text-xs whitespace-nowrap">HE {{ r.position }}–{{ r.position + r.height_u - 1 }} · {{ r.mount_side === 'both' ? $t('beide') : r.mount_side === 'front' ? $t('vorne') : $t('hinten') }}</td>
            <td :class="td">{{ r.purpose }}</td>
            <td :class="td" class="text-xs">{{ r.reserved_by }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ r.until ? $t('bis {d}', { d: fmtDate(r.until) }) : $t('unbefristet') }}</td>
            <td v-if="canReserve" :class="td" class="text-right"><button :class="btnLink" @click="delRack(r)">{{ $t('Freigeben') }}</button></td>
          </tr>
        </tbody>
      </table>
      <p v-else class="p-3 text-sm text-slate-400">{{ $t('Keine HE-Reservierungen.') }}</p>
    </div>

    <div v-if="canReserve && picked.size" class="sticky bottom-2 flex items-center gap-3 p-3 rounded-xl shadow bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
      <span class="text-sm text-slate-600 dark:text-slate-300">{{ $t('{n} gewählt', { n: picked.size }) }}</span>
      <button :class="btnPrimary" @click="releasePicked">{{ $t('Freigeben') }}</button>
      <button :class="btnGhost" @click="editPicked">{{ $t('Zweck / Frist ändern') }}</button>
      <button :class="btnLink" @click="picked = new Set()">{{ $t('Auswahl aufheben') }}</button>
    </div>
  </div>
</template>

<script setup>
import { t } from '../i18n.js'
import { computed, onMounted, ref } from 'vue'
import { api, errText, hasRole } from '../api.js'
import { inp, card, td, btnPrimary, btnGhost, btnLink } from '../ui.js'

const rows = ref([]), q = ref(''), filter = ref('valid'), err = ref(''), msg = ref(''), loading = ref(true)
const picked = ref(new Set()), canReserve = hasRole('planer')
const fmtDate = s => s ? s.split('-').reverse().join('.') : ''

const groups = computed(() => {
  const m = new Map()
  for (const r of rows.value) { if (!m.has(r.purpose)) m.set(r.purpose, []); m.get(r.purpose).push(r) }
  return [...m].map(([purpose, rs]) => ({ purpose, rows: rs }))
})

async function load() {
  loading.value = true
  try {
    const params = { q: q.value || undefined, expired: filter.value === 'expired' ? true : filter.value === 'valid' ? false : undefined }
    rows.value = await api.reservations(params); err.value = ''
    const ids = new Set(rows.value.map(r => r.id)); picked.value = new Set([...picked.value].filter(i => ids.has(i)))
  } catch (e) { err.value = errText(e) } finally { loading.value = false }
}
let timer
function debouncedLoad() { clearTimeout(timer); timer = setTimeout(load, 300) }

function toggle(id) { const s = new Set(picked.value); s.has(id) ? s.delete(id) : s.add(id); picked.value = s }
function pickGroup(g, on) { const s = new Set(picked.value); g.rows.forEach(r => on ? s.add(r.id) : s.delete(r.id)); picked.value = s }

async function releasePicked() {
  if (!confirm(`${picked.value.size} Reservierung(en) freigeben?`)) return
  try { const r = await api.releaseReservations([...picked.value]); msg.value = `${r.released} freigegeben.`; picked.value = new Set(); await load() }
  catch (e) { err.value = errText(e) }
}
async function editPicked() {
  const first = rows.value.find(r => picked.value.has(r.id))
  const purpose = prompt(t('Wofür (Projekt, Zweck):'), first?.purpose || '')
  if (!purpose || !purpose.trim()) return
  const until = prompt(t('Reserviert bis (JJJJ-MM-TT, leer = unbefristet):'), first?.until || '')
  if (until === null) return
  try {
    for (const id of picked.value) {
      const r = rows.value.find(x => x.id === id)
      await api.updateReservation(id, { purpose: purpose.trim(), until: until.trim() || null, workorder_id: r?.workorder?.id || null })
    }
    msg.value = t('Geändert.'); await load()
  } catch (e) { err.value = errText(e) }
}

const rackRows = ref([]), racks = ref([])
const rr = ref({ location_id: null, position: 1, height_u: 1, mount_side: 'both', purpose: '', until: '' })
async function loadRack() {
  try { rackRows.value = await api.rackReservations({ expired: false }) } catch (e) { err.value = errText(e) }
}
async function addRack() {
  try {
    await api.createRackReservation({ ...rr.value, until: rr.value.until || null })
    rr.value.purpose = ''; msg.value = t('HE reserviert.'); err.value = ''; await loadRack()
  } catch (e) { err.value = errText(e) }
}
async function delRack(r) {
  try { await api.deleteRackReservation(r.id); await loadRack() } catch (e) { err.value = errText(e) }
}
onMounted(async () => {
  load(); loadRack()
  try {
    const sites = await api.sites()
    const all = (await Promise.all(sites.map(s => api.locations(s.id)))).flat()
    racks.value = all.filter(l => ['rack', 'wallrack', 'cabinet'].includes(l.kind)).map(l => ({ id: l.id, path: l.path || l.name }))
  } catch { /* Auswahl bleibt leer */ }
})
</script>
