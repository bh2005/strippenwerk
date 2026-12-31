<template>
  <div :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between gap-2">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Wartung und Prüfung') }} <span class="text-xs font-normal text-slate-400">({{ plans.length }})</span></h2>
      <button v-if="canPlan && !form" :class="btnLink" @click="openNew">{{ $t('+ Prüfplan') }}</button>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <!-- Wartungsverträge des Geräts -->
    <div v-if="deals.length || choices.length" class="text-xs space-y-1">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-slate-500 dark:text-slate-400">{{ $t('Wartungsverträge') }}:</span>
        <span v-for="c in deals" :key="c.id" class="inline-flex items-center gap-1 rounded-full border border-slate-200 dark:border-slate-600 px-2 py-0.5">
          <router-link to="/contracts" class="hover:underline">{{ c.number || c.title }}</router-link>
          <span class="text-slate-400">{{ c.company }}</span>
          <span class="text-[10px] font-medium px-1.5 rounded-full" :class="contractStatusClass(c.status)">{{ contractStatusLabel(c.status) }}<template v-if="c.term_end"> · {{ fmtDate(c.term_end) }}</template></span>
          <button v-if="c.can_write" class="text-slate-400 hover:text-red-500" :title="$t('Aus dem Vertrag nehmen')" @click="unlinkDeal(c)">×</button>
        </span>
        <span v-if="!deals.length" class="text-slate-400">{{ $t('keiner') }}</span>
      </div>
      <div v-if="choices.length" class="flex items-center gap-2">
        <select v-model="dealPick" :class="inp" class="!w-72 !py-1 text-xs"><option :value="null">{{ $t('Einem Vertrag zuordnen …') }}</option>
          <option v-for="c in choices" :key="c.id" :value="c.id">{{ [c.number, c.title].filter(Boolean).join(' – ') }}{{ c.company ? ` (${c.company})` : '' }}</option></select>
        <button :class="btnLink" :disabled="!dealPick" @click="linkDeal">{{ $t('Zuordnen') }}</button>
      </div>
    </div>

    <!-- Prüfplan anlegen / bearbeiten -->
    <div v-if="form" class="rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-2">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <div class="sm:col-span-2"><label :class="lbl">{{ $t('Bezeichnung') }}</label>
          <input v-model="form.title" :class="inp" maxlength="200" :placeholder="$t('z. B. Jährliche Prüfung BMA')" /></div>
        <div><label :class="lbl">{{ $t('Art') }}</label>
          <select v-model="form.kind" :class="inp"><option v-for="[k, l] in INSPECTION_KINDS" :key="k" :value="k">{{ $t(l) }}</option></select></div>
        <div><label :class="lbl">{{ $t('Intervall (Monate)') }}</label>
          <input v-model.number="form.interval_months" type="number" min="1" max="120" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Grundlage / Norm') }}</label>
          <input v-model="form.standard" :class="inp" maxlength="200" :placeholder="$t('z. B. DIN 14675, DGUV V3')" /></div>
        <div><label :class="lbl">{{ $t('Firma / Prüfer') }}</label>
          <input v-model="form.contractor" :class="inp" maxlength="200" /></div>
        <div v-if="deals.length" class="sm:col-span-2"><label :class="lbl">{{ $t('Läuft unter Vertrag') }}</label>
          <select v-model="form.contract_id" :class="inp"><option :value="null">{{ $t('– kein Vertrag –') }}</option>
            <option v-for="c in deals" :key="c.id" :value="c.id">{{ [c.number, c.title].filter(Boolean).join(' – ') }}{{ c.company ? ` (${c.company})` : '' }}</option></select></div>
        <div><label :class="lbl">{{ $t('Erster Termin (solange nie geprüft)') }}</label>
          <input v-model="form.first_due" type="date" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Erinnern (Tage vorher)') }}</label>
          <input v-model.number="form.remind_days" type="number" min="0" max="365" :class="inp" /></div>
        <div class="sm:col-span-2"><label :class="lbl">{{ $t('Notiz') }}</label>
          <textarea v-model="form.note" rows="2" :class="inp" maxlength="4000" /></div>
        <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300"><input v-model="form.active" type="checkbox" /> {{ $t('aktiv (wird erinnert)') }}</label>
      </div>
      <div class="flex gap-2 justify-end">
        <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
        <button :class="btnPrimary" :disabled="!form.title.trim() || !form.interval_months || busy" @click="savePlan">{{ $t('Speichern') }}</button>
      </div>
    </div>

    <ul v-if="plans.length" class="space-y-3">
      <li v-for="p in plans" :key="p.id" class="rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-2">
        <div class="flex items-start gap-2 flex-wrap">
          <div class="flex-1 min-w-0">
            <div class="text-sm font-medium text-slate-800 dark:text-slate-100">{{ p.title }}</div>
            <div class="text-xs text-slate-500 dark:text-slate-400">
              {{ $t(inspectionKindLabel(p.kind)) }} · {{ $t('alle {n} Monate', { n: p.interval_months }) }}<template v-if="p.standard"> · {{ p.standard }}</template><template v-if="p.contractor"> · {{ p.contractor }}</template><template v-if="p.contract_id"> · {{ $t('Vertrag') }} {{ p.contract_number || p.contract_title }}</template>
            </div>
          </div>
          <span class="text-[11px] font-medium px-2 py-0.5 rounded-full whitespace-nowrap" :class="inspectionStatusClass(p.status)">{{ inspectionStatusLabel(p.status) }}</span>
          <span v-if="p.defects_open" class="text-[11px] font-medium px-2 py-0.5 rounded-full bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400">{{ $t('Mängel offen') }}</span>
        </div>
        <div class="text-xs text-slate-500 dark:text-slate-400">
          {{ $t('Zuletzt') }}: {{ p.last_done ? fmtDate(p.last_done) : '–' }} · {{ $t('Nächste') }}: <span :class="p.status === 'overdue' ? 'text-red-600 dark:text-red-400 font-medium' : ''">{{ p.next_due ? fmtDate(p.next_due) : '–' }}</span>
          <template v-if="p.days_left !== null"> ({{ p.days_left < 0 ? $t('seit {n} Tagen', { n: -p.days_left }) : $t('in {n} Tagen', { n: p.days_left }) }})</template>
        </div>
        <p v-if="p.note" class="text-xs text-slate-500 dark:text-slate-400 whitespace-pre-wrap">{{ p.note }}</p>
        <div class="flex gap-3 flex-wrap">
          <button v-if="canRecord" :class="btnLink" @click="openRecord(p)">{{ $t('Prüfung eintragen') }}</button>
          <button v-if="p.records.length" :class="btnLink" @click="toggle(p.id)">{{ open.has(p.id) ? $t('Protokolle ausblenden') : $t('Protokolle ({n})', { n: p.records.length }) }}</button>
          <button v-if="downtimeOk && p.active" :class="btnLink" @click="openDowntime(p)">{{ $t('Downtime in Checkmk') }}</button>
          <button v-if="canPlan" :class="btnLink" @click="openEdit(p)">{{ $t('Bearbeiten') }}</button>
          <button v-if="canPlan" :class="btnDanger" @click="removePlan(p)">{{ $t('Löschen') }}</button>
        </div>

        <!-- Wartungstermin als Downtime -->
        <div v-if="down && down.plan_id === p.id" class="rounded-lg bg-slate-50 dark:bg-slate-700/40 p-3 space-y-2">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div><label :class="lbl">{{ $t('Beginn') }}</label><input v-model="down.start" type="datetime-local" :class="inp" /></div>
            <div><label :class="lbl">{{ $t('Dauer (Stunden)') }}</label><input v-model.number="down.hours" type="number" min="0.25" max="168" step="0.25" :class="inp" /></div>
            <div><label :class="lbl">{{ $t('Kommentar') }}</label><input v-model="down.comment" :class="inp" maxlength="500" :placeholder="p.title" /></div>
          </div>
          <div class="flex flex-wrap gap-3 text-xs">
            <label v-for="d in down.devices" :key="d.device_id" class="flex items-center gap-1"><input v-model="down.picked" type="checkbox" :value="d.device_id" /> {{ d.hostname }}</label>
          </div>
          <p v-if="down.message" class="text-sm" :class="down.failed ? 'text-red-500 dark:text-red-400' : 'text-green-700 dark:text-green-400'">{{ down.message }}</p>
          <div class="flex gap-2 justify-end">
            <button :class="btnGhost" @click="down = null">{{ $t('Schließen') }}</button>
            <button :class="btnPrimary" :disabled="!down.start || !down.hours || !down.picked.length || busy" @click="saveDowntime">{{ $t('Downtime setzen') }}</button>
          </div>
        </div>

        <!-- Prüfung eintragen -->
        <div v-if="rec && rec.plan_id === p.id" class="rounded-lg bg-slate-50 dark:bg-slate-700/40 p-3 space-y-2">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div><label :class="lbl">{{ $t('Geprüft am') }}</label><input v-model="rec.done_on" type="date" :max="today" :class="inp" /></div>
            <div><label :class="lbl">{{ $t('Prüfer / Firma') }}</label><input v-model="rec.done_by" :class="inp" maxlength="200" /></div>
            <div><label :class="lbl">{{ $t('Ergebnis') }}</label>
              <select v-model="rec.result" :class="inp"><option v-for="[k, l] in INSPECTION_RESULTS" :key="k" :value="k">{{ $t(l) }}</option></select></div>
            <div v-if="rec.result !== 'ok'" class="sm:col-span-3"><label :class="lbl">{{ $t('Mängel') }}</label><textarea v-model="rec.defects" rows="3" :class="inp" maxlength="4000" :placeholder="$t('eine Zeile je Mangel')" /></div>
            <template v-if="rec.result !== 'ok'">
              <div><label :class="lbl">{{ $t('Frist zur Behebung') }}</label><input v-model="rec.defects_due" type="date" :class="inp" /></div>
              <div class="sm:col-span-2"><label :class="lbl">{{ $t('Verantwortlich') }}</label><input v-model="rec.defects_assignee" :class="inp" maxlength="200" /></div>
            </template>
            <div class="sm:col-span-3"><label :class="lbl">{{ $t('Notiz') }}</label><input v-model="rec.note" :class="inp" maxlength="4000" /></div>
          </div>
          <div class="flex gap-2 justify-end">
            <button :class="btnGhost" @click="rec = null">{{ $t('Abbrechen') }}</button>
            <button :class="btnPrimary" :disabled="!rec.done_on || (rec.result !== 'ok' && !rec.defects.trim()) || busy" @click="saveRecord">{{ $t('Eintragen') }}</button>
          </div>
        </div>

        <!-- Mängel: offene immer, behobene zusammen mit den Protokollen -->
        <DefectList v-if="shownDefects(p).length" :items="shownDefects(p)" :can-edit="canRecord" @changed="load" />

        <table v-if="open.has(p.id)" class="w-full text-xs">
          <thead><tr><th :class="th">{{ $t('Datum') }}</th><th :class="th">{{ $t('Ergebnis') }}</th><th :class="th">{{ $t('Prüfer / Firma') }}</th><th :class="th">{{ $t('Mängel / Notiz') }}</th><th :class="th"></th></tr></thead>
          <tbody>
            <tr v-for="r in p.records" :key="r.id" class="border-t border-slate-100 dark:border-slate-700">
              <td :class="td" class="whitespace-nowrap">{{ fmtDate(r.done_on) }}</td>
              <td :class="[td, r.result === 'ok' ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400']">{{ $t(inspectionResultLabel(r.result)) }}</td>
              <td :class="td">{{ r.done_by || '–' }}</td>
              <td :class="td" class="whitespace-pre-wrap">{{ [r.defects, r.note].filter(Boolean).join(' – ') || '–' }}<div class="text-[10px] text-slate-400">{{ r.created_by }}</div></td>
              <td :class="td" class="text-right"><button v-if="canPlan || (canRecord && r.created_by === me)" :class="btnDanger" @click="removeRecord(r)">{{ $t('Löschen') }}</button></td>
            </tr>
          </tbody>
        </table>
      </li>
    </ul>
    <p v-else-if="!form" class="text-sm text-slate-400">{{ $t('Keine Prüfpläne.') }}</p>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { t, locale } from '../i18n.js'
import { api, errText, getUser } from '../api.js'
import DefectList from './DefectList.vue'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnLink, btnDanger, INSPECTION_KINDS, INSPECTION_RESULTS,
  inspectionKindLabel, inspectionResultLabel, inspectionStatusLabel, inspectionStatusClass, contractStatusLabel, contractStatusClass } from '../ui.js'

/** Wartungs- und Prüfpläne eines Objekts (zunächst Geräte) mit Fälligkeit und Prüfprotokollen. */
const props = defineProps({ objectType: { type: String, default: 'device' }, objectId: { type: Number, default: null } })
const plans = ref([]), canPlan = ref(false), canRecord = ref(false), err = ref(''), busy = ref(false)
const form = ref(null), rec = ref(null), open = ref(new Set()), deals = ref([]), choices = ref([]), dealPick = ref(null)
const down = ref(null), downtimeOk = ref(false)
const me = getUser()?.username || ''
const today = new Date().toISOString().slice(0, 10)
const fmtDate = s => new Date(s + 'T00:00:00').toLocaleDateString(locale())

async function load() {
  if (!props.objectId) { plans.value = []; return }
  try {
    const r = await api.inspections(props.objectType, props.objectId)
    plans.value = r.plans; canPlan.value = r.can_plan; canRecord.value = r.can_record; downtimeOk.value = r.downtime_available; err.value = ''
  } catch (e) { err.value = errText(e) }
  try { const c = await api.contractsFor(props.objectType, props.objectId); deals.value = c.contracts; choices.value = c.choices } catch { deals.value = []; choices.value = [] }
}
async function linkDeal() {
  try { await api.addContractObject(dealPick.value, props.objectId, props.objectType); dealPick.value = null; await load() } catch (e) { err.value = errText(e) }
}
async function unlinkDeal(c) {
  if (!confirm(t('Gerät aus dem Vertrag „{n}“ nehmen?', { n: c.title }))) return
  try { await api.removeContractObject(c.id, props.objectId, props.objectType); await load() } catch (e) { err.value = errText(e) }
}
async function openDowntime(p) {
  try {
    const r = await api.downtimeDevices(p.id)
    down.value = { plan_id: p.id, start: '', hours: 2, comment: '', devices: r.devices, picked: r.devices.filter(d => d.own).map(d => d.device_id), message: '', failed: false }
  } catch (e) { err.value = errText(e) }
}
async function saveDowntime() {
  busy.value = true
  const d = down.value
  try {
    const r = await api.setDowntime(d.plan_id, { start: new Date(d.start).toISOString(), hours: d.hours, comment: d.comment, device_ids: d.picked })
    d.failed = !!r.failed.length
    d.message = [r.set.length ? t('Downtime gesetzt für {h}', { h: r.set.join(', ') }) : '', ...r.failed.map(f => `${f.host_name}: ${f.error}`)].filter(Boolean).join(' · ')
  } catch (e) { d.failed = true; d.message = errText(e) } finally { busy.value = false }
}
function openNew() {
  const only = deals.value.length === 1 ? deals.value[0] : null
  form.value = { id: null, title: '', kind: 'inspection', interval_months: 12, standard: '', contractor: only?.company || '', first_due: '', remind_days: 30, note: '',
    active: true, contract_id: only?.id ?? null }
}
function openEdit(p) {
  form.value = { id: p.id, title: p.title, kind: p.kind, interval_months: p.interval_months, standard: p.standard, contractor: p.contractor,
    first_due: p.first_due || '', remind_days: p.remind_days, note: p.note, active: !!p.active, contract_id: p.contract_id ?? null }
}
async function savePlan() {
  busy.value = true
  const f = form.value
  const body = { title: f.title, kind: f.kind, interval_months: f.interval_months, standard: f.standard, contractor: f.contractor,
    remind_days: f.remind_days, note: f.note, active: f.active }
  const contract = f.contract_id ? { contract_id: f.contract_id } : {}
  try {
    if (f.id) await api.updateInspectionPlan(f.id, { ...body, ...contract, clear_contract: !f.contract_id, first_due: f.first_due || null, clear_first_due: !f.first_due })
    else await api.addInspectionPlan({ ...body, ...contract, object_type: props.objectType, object_id: props.objectId, first_due: f.first_due || null })
    form.value = null; await load()
  } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function removePlan(p) {
  if (!confirm(t('Prüfplan „{n}“ mit {c} Protokollen löschen?', { n: p.title, c: p.records.length }))) return
  try { await api.deleteInspectionPlan(p.id); await load() } catch (e) { err.value = errText(e) }
}
function openRecord(p) {
  const deal = deals.value.find(c => c.id === p.contract_id)
  rec.value = { plan_id: p.id, done_on: today, done_by: p.contractor || deal?.company || '', result: 'ok', defects: '', note: '', defects_due: '', defects_assignee: '' }
}
async function saveRecord() {
  busy.value = true
  const { plan_id, ...body } = rec.value
  body.defects_due = body.defects_due || null
  try { await api.addInspectionRecord(plan_id, body); rec.value = null; open.value = new Set([...open.value, plan_id]); await load() }
  catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function removeRecord(r) {
  if (!confirm(t('Protokoll vom {d} löschen?', { d: fmtDate(r.done_on) }))) return
  try { await api.deleteInspectionRecord(r.id); await load() } catch (e) { err.value = errText(e) }
}
const shownDefects = p => p.defects.filter(d => !d.done_on || open.value.has(p.id))
function toggle(id) { const s = new Set(open.value); s.has(id) ? s.delete(id) : s.add(id); open.value = s }
onMounted(load)
watch(() => [props.objectType, props.objectId], load)
</script>
