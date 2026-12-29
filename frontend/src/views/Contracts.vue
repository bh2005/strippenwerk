<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Wartungsverträge') }}</h1>
      <div class="flex gap-2">
        <button :class="btnGhost" :disabled="!items.length" @click="exportCsv">{{ $t('CSV exportieren') }}</button>
        <button v-if="canCreate && !form" :class="btnPrimary" @click="openNew">{{ $t('+ Vertrag') }}</button>
      </div>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Verträge mit Wartungsfirmen: Laufzeit, Kündigungsfrist, automatische Verlängerung und die Geräte, die sie abdecken. Prüfpläne an den Geräten können auf den Vertrag verweisen. Kündigungstermine und auslaufende Verträge stehen in der Wochenmail der Prüffristen.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <!-- Vertrag anlegen / bearbeiten -->
    <div v-if="form" :class="card" class="p-4 space-y-3">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ form.id ? $t('Vertrag bearbeiten') : $t('Neuer Vertrag') }}</h2>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        <div class="lg:col-span-2"><label :class="lbl">{{ $t('Bezeichnung') }}</label><input v-model="form.title" :class="inp" maxlength="200" :placeholder="$t('z. B. Wartung Brandmeldeanlage')" /></div>
        <div><label :class="lbl">{{ $t('Vertragsnummer') }}</label><input v-model="form.number" :class="inp" maxlength="80" /></div>
        <div><label :class="lbl">{{ $t('Standort') }}</label>
          <select v-model="form.site_id" :class="inp"><option :value="null">{{ $t('standortübergreifend') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }} – {{ s.name }}</option></select></div>
        <div><label :class="lbl">{{ $t('Firma (Kontakt)') }}</label>
          <select v-model="form.contact_id" :class="inp"><option :value="null">{{ $t('– kein Kontakt –') }}</option><option v-for="c in contacts" :key="c.id" :value="c.id">{{ c.org ? `${c.org} (${c.name})` : c.name }}</option></select></div>
        <div><label :class="lbl">{{ $t('Firma (Text, ohne Kontakt)') }}</label><input v-model="form.contractor" :class="inp" maxlength="200" :disabled="!!form.contact_id" /></div>
        <div><label :class="lbl">{{ $t('Beginn') }}</label><input v-model="form.start_date" type="date" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Ende der Laufzeit') }}</label><input v-model="form.end_date" type="date" :class="inp" /><p class="text-[11px] text-slate-400 mt-1">{{ $t('leer = unbefristet') }}</p></div>
        <div><label :class="lbl">{{ $t('Verlängerung (Monate)') }}</label><input v-model.number="form.renew_months" type="number" min="0" max="120" :class="inp" /><p class="text-[11px] text-slate-400 mt-1">{{ $t('0 = keine automatische Verlängerung') }}</p></div>
        <div><label :class="lbl">{{ $t('Kündigungsfrist (Monate)') }}</label><input v-model.number="form.notice_months" type="number" min="0" max="60" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Erinnern (Tage vorher)') }}</label><input v-model.number="form.remind_days" type="number" min="0" max="730" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Reaktionszeit') }}</label><input v-model="form.response_time" :class="inp" maxlength="120" :placeholder="$t('z. B. 4 h, 24/7')" /></div>
        <div><label :class="lbl">{{ $t('Kosten pro Jahr (€)') }}</label><input v-model.number="form.annual_cost" type="number" min="0" step="0.01" :class="inp" /></div>
        <div class="lg:col-span-2"><label :class="lbl">{{ $t('Ablage des Vertrags') }}</label><input v-model="form.document_ref" :class="inp" maxlength="500" :placeholder="$t('Pfad, DMS-Nummer oder Link')" /></div>
        <div class="sm:col-span-2 lg:col-span-3"><label :class="lbl">{{ $t('Leistungsumfang') }}</label><textarea v-model="form.scope" rows="2" :class="inp" maxlength="4000" /></div>
        <div class="sm:col-span-2 lg:col-span-3"><label :class="lbl">{{ $t('Notiz') }}</label><textarea v-model="form.note" rows="2" :class="inp" maxlength="4000" /></div>
        <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300"><input v-model="form.active" type="checkbox" /> {{ $t('aktiv (wird erinnert)') }}</label>
      </div>
      <div class="flex gap-2 justify-end">
        <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
        <button :class="btnPrimary" :disabled="!form.title.trim() || busy" @click="save">{{ $t('Speichern') }}</button>
      </div>
    </div>

    <div class="flex gap-2 flex-wrap">
      <button v-for="[k, l] in TABS" :key="k" class="text-xs font-medium px-3 py-1.5 rounded-full border transition-colors"
              :class="f.status === k ? 'bg-ks-600 text-white border-ks-600' : 'border-slate-200 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700'"
              @click="f.status = k">{{ $t(l) }} <span class="opacity-75">({{ tabCount(k) }})</span></button>
    </div>
    <div class="flex items-end gap-3 flex-wrap">
      <div class="w-64"><label :class="lbl">{{ $t('Suche') }}</label><input v-model="f.q" :class="inp" :placeholder="$t('Bezeichnung, Nummer, Firma, Leistung …')" /></div>
      <div class="w-40"><label :class="lbl">{{ $t('Standort') }}</label>
        <select v-model="f.site_id" :class="inp"><option value="">{{ $t('alle') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }}</option></select></div>
    </div>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr>
          <th :class="th">{{ $t('Status') }}</th><th :class="th">{{ $t('Nächster Termin') }}</th><th :class="th">{{ $t('Vertrag') }}</th><th :class="th">{{ $t('Firma') }}</th>
          <th :class="th">{{ $t('Standort') }}</th><th :class="th">{{ $t('Laufzeit') }}</th><th :class="th">{{ $t('Geräte') }}</th><th :class="th">{{ $t('Kosten/Jahr') }}</th><th :class="th"></th>
        </tr></thead>
        <tbody>
          <tr v-if="!items.length"><td colspan="9" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Verträge für diese Auswahl.') }}</td></tr>
          <template v-for="c in items" :key="c.id">
            <tr class="border-t border-slate-100 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700/30 cursor-pointer" @click="toggle(c)">
              <td :class="td"><span class="text-[11px] font-medium px-2 py-0.5 rounded-full whitespace-nowrap" :class="contractStatusClass(c.status)">{{ contractStatusLabel(c.status) }}</span></td>
              <td :class="td" class="text-xs whitespace-nowrap">
                <template v-if="c.action_date"><span :class="c.status === 'expired' ? 'text-red-600 dark:text-red-400 font-medium' : ''">{{ fmtDate(c.action_date) }}</span>
                  <div class="text-[11px] text-slate-400">{{ c.notice_by ? $t('Kündigung bis') : $t('Vertragsende') }}<template v-if="c.days_left !== null"> · {{ daysText(c.days_left) }}</template></div></template>
                <template v-else>{{ $t('unbefristet') }}</template>
              </td>
              <td :class="td"><span class="font-medium">{{ c.title }}</span><div v-if="c.number" class="text-[11px] text-slate-400 font-mono">{{ c.number }}</div></td>
              <td :class="td" class="text-xs">{{ c.company || '–' }}<div v-if="c.response_time" class="text-[11px] text-slate-400">{{ $t('Reaktion') }}: {{ c.response_time }}</div></td>
              <td :class="td" class="font-mono text-xs">{{ c.site_code || $t('alle') }}</td>
              <td :class="td" class="text-xs whitespace-nowrap">{{ c.start_date ? fmtDate(c.start_date) : '–' }} – {{ c.term_end ? fmtDate(c.term_end) : $t('offen') }}
                <div v-if="c.renew_months" class="text-[11px] text-slate-400">{{ $t('verlängert sich um {n} Monate', { n: c.renew_months }) }}</div></td>
              <td :class="td" class="text-xs">{{ c.object_count }}</td>
              <td :class="td" class="text-xs whitespace-nowrap">{{ c.annual_cost != null ? money(c.annual_cost) : '–' }}</td>
              <td :class="td" class="text-right whitespace-nowrap" @click.stop>
                <button v-if="c.can_write" :class="btnLink" @click="openEdit(c)">{{ $t('Bearbeiten') }}</button>
                <button v-if="c.can_write" :class="btnDanger" class="ml-2" @click="remove(c)">{{ $t('Löschen') }}</button>
              </td>
            </tr>
            <tr v-if="detail && detail.id === c.id" class="bg-slate-50 dark:bg-slate-700/30">
              <td colspan="9" class="px-4 py-3 space-y-3">
                <div class="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-slate-600 dark:text-slate-300">
                  <div v-if="detail.scope"><div :class="lbl">{{ $t('Leistungsumfang') }}</div><div class="whitespace-pre-wrap">{{ detail.scope }}</div></div>
                  <div v-if="detail.contact_name"><div :class="lbl">{{ $t('Kontakt') }}</div>{{ detail.contact_name }}
                    <div v-if="detail.contact_phone"><a :href="'tel:' + detail.contact_phone" class="hover:underline">{{ detail.contact_phone }}</a></div>
                    <div v-if="detail.contact_email"><a :href="'mailto:' + detail.contact_email" class="hover:underline">{{ detail.contact_email }}</a></div></div>
                  <div v-if="detail.document_ref"><div :class="lbl">{{ $t('Ablage des Vertrags') }}</div>
                    <a v-if="/^https?:\/\//.test(detail.document_ref)" :href="detail.document_ref" target="_blank" rel="noopener" class="hover:underline break-all">{{ detail.document_ref }}</a>
                    <span v-else class="break-all">{{ detail.document_ref }}</span></div>
                  <div v-if="detail.note"><div :class="lbl">{{ $t('Notiz') }}</div><div class="whitespace-pre-wrap">{{ detail.note }}</div></div>
                </div>
                <div>
                  <div :class="lbl">{{ $t('Abgedeckte Geräte') }} ({{ detail.objects.length }})</div>
                  <div class="flex flex-wrap gap-2">
                    <span v-for="o in detail.objects" :key="o.object_id" class="inline-flex items-center gap-1 text-xs rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 px-2 py-0.5">
                      <router-link :to="`/devices/${o.object_id}`" class="hover:underline">{{ o.hostname }}</router-link>
                      <button v-if="detail.can_write" class="text-slate-400 hover:text-red-500" :title="$t('Aus dem Vertrag nehmen')" @click="unlink(o)">×</button>
                    </span>
                    <span v-if="!detail.objects.length" class="text-xs text-slate-400">{{ $t('Noch keine Geräte zugeordnet.') }}</span>
                  </div>
                  <div v-if="detail.can_write" class="flex gap-2 mt-2 items-center">
                    <input v-model="devQ" :class="inp" class="!w-64" :placeholder="$t('Gerät suchen (Hostname) …')" @input="searchDevices" />
                    <select v-if="devHits.length" v-model="devPick" :class="inp" class="!w-64"><option v-for="d in devHits" :key="d.id" :value="d.id">{{ d.hostname }} ({{ typeLabel(d.type) }})</option></select>
                    <button :class="btnGhost" :disabled="!devPick" @click="link">{{ $t('Zuordnen') }}</button>
                  </div>
                </div>
                <AttachmentsPanel object-type="contract" :object-id="detail.id" />
                <div v-if="detail.plans.length">
                  <div :class="lbl">{{ $t('Prüfpläne unter diesem Vertrag') }}</div>
                  <ul class="text-xs space-y-0.5"><li v-for="p in detail.plans" :key="p.id"><router-link :to="`/devices/${p.object_id}`" class="hover:underline">{{ p.hostname }}</router-link>: {{ p.title }}</li></ul>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <div v-if="uncovered.length" :class="card" class="p-4 space-y-2">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Geräte ohne gültigen Vertrag') }} <span class="text-xs font-normal text-slate-400">({{ uncovered.length }})</span></h2>
      <p class="text-xs text-slate-500 dark:text-slate-400">{{ $t('Diese Geräte stehen in einem Vertrag, der abgelaufen, abgeschaltet oder noch nicht begonnen ist, und in keinem gültigen.') }}</p>
      <ul class="text-sm space-y-1">
        <li v-for="g in uncovered" :key="g.device_id"><span class="font-mono text-xs text-slate-400 mr-2">{{ g.site_code || '–' }}</span>
          <router-link :to="`/devices/${g.device_id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ g.hostname }}</router-link>
          <span class="text-xs text-slate-400"> – {{ g.contracts.map(c => `${c.title} (${contractStatusLabel(c.status)})`).join(', ') }}</span></li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import AttachmentsPanel from '../components/AttachmentsPanel.vue'
import { t, locale } from '../i18n.js'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnLink, btnDanger, typeLabel, contractStatusLabel, contractStatusClass } from '../ui.js'

/** Wartungsverträge: Liste mit Status und nächstem Termin, Anlegen/Bearbeiten, Geräte zuordnen, Geräte ohne gültigen Vertrag. */
const TABS = [['attention', 'Handlungsbedarf'], ['expired', 'abgelaufen'], ['notice', 'Kündigungstermin naht'], ['ending', 'läuft aus'], ['active', 'läuft'], ['inactive', 'abgeschaltet'], ['', 'alle']]
const f = ref({ status: '', q: '', site_id: '' })
const items = ref([]), counts = ref({}), uncovered = ref([]), canCreate = ref(false), sites = ref([]), contacts = ref([]), err = ref(''), busy = ref(false)
const form = ref(null), detail = ref(null), devQ = ref(''), devHits = ref([]), devPick = ref(null)
const fmtDate = s => new Date(s + 'T00:00:00').toLocaleDateString(locale())
const money = v => new Intl.NumberFormat(locale(), { style: 'currency', currency: 'EUR' }).format(v)
const daysText = n => (n < 0 ? t('seit {n} Tagen', { n: -n }) : n === 0 ? t('heute') : t('in {n} Tagen', { n }))
const tabCount = k => {
  const c = counts.value
  if (k === 'attention') return (c.expired || 0) + (c.notice || 0) + (c.ending || 0)
  if (!k) return Object.values(c).reduce((a, b) => a + b, 0)
  return c[k] || 0
}
let timer, devTimer
async function load() {
  try {
    const params = {}
    for (const [k, v] of Object.entries(f.value)) if (v) params[k] = v
    const r = await api.contracts(params)
    items.value = r.items; counts.value = r.counts; uncovered.value = r.uncovered; canCreate.value = r.can_create; err.value = ''
    if (detail.value) detail.value = await api.contract(detail.value.id).catch(() => null)
  } catch (e) { err.value = errText(e) }
}
watch(f, () => { clearTimeout(timer); timer = setTimeout(load, 250) }, { deep: true })
const EMPTY = { id: null, title: '', number: '', site_id: null, contact_id: null, contractor: '', start_date: '', end_date: '', renew_months: 0, notice_months: 0,
  remind_days: 90, response_time: '', annual_cost: null, document_ref: '', scope: '', note: '', active: true }
function openNew() { form.value = { ...EMPTY } }
function openEdit(c) {
  form.value = { ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map(k => [k, c[k] ?? EMPTY[k]])), active: !!c.active }
  window.scrollTo({ top: 0, behavior: 'smooth' })
}
async function save() {
  busy.value = true
  const { id, ...body } = form.value
  body.start_date = body.start_date || null; body.end_date = body.end_date || null
  if (body.annual_cost === '' ) body.annual_cost = null
  try {
    const r = id ? await api.updateContract(id, body) : await api.addContract(body)
    form.value = null; detail.value = r; await load()
  } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function remove(c) {
  if (!confirm(t('Vertrag „{n}“ löschen? Die Zuordnung von {d} Geräten und der Verweis von {p} Prüfplänen gehen verloren.', { n: c.title, d: c.object_count, p: c.plan_count }))) return
  try { await api.deleteContract(c.id); if (detail.value?.id === c.id) detail.value = null; await load() } catch (e) { err.value = errText(e) }
}
async function toggle(c) {
  if (detail.value?.id === c.id) { detail.value = null; return }
  try { detail.value = await api.contract(c.id); devQ.value = ''; devHits.value = []; devPick.value = null } catch (e) { err.value = errText(e) }
}
function searchDevices() {
  clearTimeout(devTimer)
  devTimer = setTimeout(async () => {
    if (devQ.value.trim().length < 2) { devHits.value = []; devPick.value = null; return }
    const params = { q: devQ.value.trim(), limit: 20 }
    if (detail.value.site_id) params.site_id = detail.value.site_id
    try {
      const have = new Set(detail.value.objects.map(o => o.object_id))
      devHits.value = (await api.devices(params)).items.filter(d => !have.has(d.id)); devPick.value = devHits.value[0]?.id || null
    } catch (e) { err.value = errText(e) }
  }, 250)
}
async function link() {
  try { detail.value = await api.addContractObject(detail.value.id, devPick.value); devQ.value = ''; devHits.value = []; devPick.value = null; await load() }
  catch (e) { err.value = errText(e) }
}
async function unlink(o) {
  try { detail.value = await api.removeContractObject(detail.value.id, o.object_id); await load() } catch (e) { err.value = errText(e) }
}
function exportCsv() {
  const head = ['Status', 'Nächster Termin', 'Vertragsnummer', 'Bezeichnung', 'Firma', 'Standort', 'Beginn', 'Ende der Laufzeit', 'Verlängerung (Monate)',
    'Kündigungsfrist (Monate)', 'Reaktionszeit', 'Geräte', 'Kosten pro Jahr (€)'].map(h => t(h))
  const data = items.value.map(c => [contractStatusLabel(c.status), c.action_date || '', c.number, c.title, c.company, c.site_code || t('alle'), c.start_date || '',
    c.term_end || '', c.renew_months || '', c.notice_months || '', c.response_time, c.object_count, c.annual_cost ?? ''])
  const cell = v => { v = v == null ? '' : String(v); if (/^[=+\-@]/.test(v)) v = "'" + v; return /[;"\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v }
  const blob = new Blob(['﻿' + [head, ...data].map(r => r.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'wartungsvertraege.csv'; a.click(); URL.revokeObjectURL(a.href)
}
onMounted(async () => {
  try { sites.value = await api.sites() } catch {}
  try { contacts.value = await api.contacts() } catch {}                                   // aktive Kontakte; nur für Schreibende abrufbar
  load()
})
</script>
