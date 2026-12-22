<template>
  <div class="max-w-5xl space-y-4">
    <div class="flex items-center justify-between gap-3">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Berichte') }}</h1>
      <button :class="btnPrimary" @click="openForm()">{{ $t('+ Berichtsvorlage') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Berichtsvorlagen speichern Datenart, Filter, Spalten und Format. Ein Klick erzeugt CSV oder PDF – mit den Rechten des Aufrufenden, eine freigegebene Vorlage zeigt jedem also nur, was er sehen darf.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Datenart') }}</th><th :class="th">{{ $t('Filter') }}</th><th :class="th">{{ $t('Spalten') }}</th><th :class="th">{{ $t('Format') }}</th><th :class="th">{{ $t('Versand') }}</th><th :class="th"></th></tr></thead>
        <tbody>
          <tr v-if="!templates.length"><td colspan="7" class="px-3 py-6 text-center text-slate-400">{{ $t('Noch keine Berichtsvorlagen.') }}</td></tr>
          <tr v-for="r in templates" :key="r.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td" class="font-medium">{{ r.name }}<span v-if="r.shared" class="ml-1 text-amber-500" :title="$t('Für alle freigegeben')">★</span></td>
            <td :class="td">{{ $t(r.dataset_label) }}</td>
            <td :class="td" class="text-xs text-slate-500">{{ filterText(r.params) }}</td>
            <td :class="td" class="text-xs text-slate-500">{{ r.columns.length || $t('Standard') }}</td>
            <td :class="td" class="uppercase text-xs">{{ r.format }}</td>
            <td :class="td" class="text-xs text-slate-500">
              <template v-if="r.schedule">{{ scheduleText(r) }}<br /><span class="text-slate-400">{{ $t('nächster Versand') }}: {{ r.next_send }}</span></template>
              <span v-else-if="r.recipients.length">{{ $t('nur manuell') }}</span>
              <div v-if="r.last_status" :class="r.last_status.startsWith('ok') ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-500'" :title="r.last_status">{{ r.last_status.slice(0, 60) }}</div>
            </td>
            <td :class="td" class="text-right whitespace-nowrap">
              <button :class="btnPrimary" :disabled="busy === r.id" @click="run(r, r.format)">{{ r.format.toUpperCase() }}</button>
              <button :class="btnGhost" class="ml-1" :disabled="busy === r.id" @click="run(r, r.format === 'csv' ? 'pdf' : 'csv')">{{ (r.format === 'csv' ? 'PDF' : 'CSV') }}</button>
              <template v-if="r.can_edit"><button v-if="r.recipients.length" :class="btnGhost" class="ml-1" :disabled="busy === r.id" @click="sendNow(r)">{{ $t('Jetzt mailen') }}</button>
                <button :class="btnLink" class="ml-2" @click="openForm(r)">{{ $t('Bearbeiten') }}</button>
                <button :class="btnDanger" class="ml-2" @click="remove(r)">{{ $t('Löschen') }}</button></template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ModalDialog v-if="form" wide :title="form.id ? $t('Berichtsvorlage bearbeiten') : $t('Neue Berichtsvorlage')" :error="formErr" @close="form = null">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div><label :class="lbl">{{ $t('Name') }}</label><input v-model="form.name" :class="inp" maxlength="80" /></div>
        <div><label :class="lbl">{{ $t('Datenart') }}</label>
          <select v-model="form.dataset" :class="inp" @change="onDataset"><option v-for="d in datasets" :key="d.key" :value="d.key">{{ $t(d.label) }}</option></select></div>
        <div><label :class="lbl">{{ $t('Filter aus gespeichertem Filter übernehmen') }}</label>
          <select v-model="pickFilter" :class="inp" @change="takeFilter"><option value="">{{ $t('– keiner / unverändert –') }}</option>
            <option v-for="f in savedFilters" :key="f.id" :value="f.id">{{ f.name }}{{ f.shared ? ' ★' : '' }}</option></select>
          <p class="text-[11px] text-slate-400 mt-0.5">{{ filterText(form.params) || $t('ohne Filter (alle Einträge)') }}</p></div>
        <div><label :class="lbl">{{ $t('Format') }}</label>
          <select v-model="form.format" :class="inp"><option value="csv">CSV</option><option value="pdf">PDF</option></select></div>
      </div>
      <div>
        <div class="flex items-center justify-between"><label :class="lbl" class="!mb-0">{{ $t('Spalten (in dieser Reihenfolge)') }}</label>
          <button :class="btnLink" @click="form.columns = [...ds.default_columns]">{{ $t('Standard') }}</button></div>
        <div class="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-1 mt-1">
          <label v-for="c in ds.columns" :key="c.key" class="flex items-center gap-1.5 text-sm"><input type="checkbox" :checked="form.columns.includes(c.key)" @change="toggle(c.key)" />
            {{ $t(c.label) }}<span v-if="form.columns.includes(c.key)" class="text-[10px] text-slate-400">{{ form.columns.indexOf(c.key) + 1 }}</span></label>
        </div>
      </div>
      <fieldset class="border border-slate-200 dark:border-slate-700 rounded p-3 space-y-2">
        <legend class="text-xs font-medium px-1 text-slate-500">{{ $t('Versand per E-Mail') }}</legend>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div><label :class="lbl">{{ $t('Zeitplan') }}</label>
            <select v-model="form.schedule" :class="inp"><option value="">{{ $t('kein (nur manuell)') }}</option><option value="daily">{{ $t('täglich') }}</option>
              <option value="weekly">{{ $t('wöchentlich') }}</option><option value="monthly">{{ $t('monatlich') }}</option></select></div>
          <div v-if="form.schedule"><label :class="lbl">{{ $t('Uhrzeit') }}</label><input v-model="form.send_time" type="time" :class="inp" /></div>
          <div v-if="form.schedule === 'weekly'"><label :class="lbl">{{ $t('Wochentag') }}</label>
            <select v-model.number="form.weekday" :class="inp"><option v-for="(d, i) in weekdays" :key="i" :value="i">{{ $t(d) }}</option></select></div>
          <div v-if="form.schedule === 'monthly'"><label :class="lbl">{{ $t('Tag im Monat') }}</label><input v-model.number="form.monthday" type="number" min="1" max="28" :class="inp" /></div>
        </div>
        <div><label :class="lbl">{{ $t('Empfänger (eine Adresse pro Zeile oder mit Komma getrennt, höchstens 20)') }}</label>
          <textarea v-model="form.recipientsText" rows="2" :class="inp" placeholder="name@firma.example"></textarea>
          <p class="text-[11px] text-slate-400 mt-0.5">{{ $t('Der Bericht wird mit Ihren Rechten erzeugt und als Anhang verschickt. Der E-Mail-Versand muss unter Verwaltung → E-Mail eingerichtet sein.') }}</p></div>
      </fieldset>
      <label v-if="admin" class="flex items-center gap-1.5 text-sm"><input v-model="form.shared" type="checkbox" /> {{ $t('Für alle Benutzer freigeben') }}</label>
      <template #footer>
        <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
        <button :class="btnGhost" @click="preview">{{ $t('Testlauf') }}</button>
        <button :class="btnPrimary" :disabled="!form.name.trim()" @click="save">{{ $t('Speichern') }}</button>
      </template>
    </ModalDialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import ModalDialog from '../components/ModalDialog.vue'
import { api, errText, isAdmin } from '../api.js'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnDanger, btnLink } from '../ui.js'
import { t } from '../i18n.js'

/** Berichtsvorlagen (CSV/PDF): Datenart, Filter, Spalten, Format. Ausführung mit den Rechten des Aufrufers. */
const admin = isAdmin()
const templates = ref([]), datasets = ref([]), err = ref(''), formErr = ref(''), form = ref(null), busy = ref(0)
const savedFilters = ref([]), pickFilter = ref('')
const ds = computed(() => datasets.value.find(d => d.key === form.value?.dataset) || { columns: [], default_columns: [] })

const filterText = p => Object.entries(p || {}).map(([k, v]) => `${k}=${v}`).join(', ')
async function load() {
  try { [templates.value, datasets.value] = await Promise.all([api.reports(), api.reportDatasets()]); err.value = '' } catch (e) { err.value = errText(e) }
}
async function loadFilters() { try { savedFilters.value = await api.savedFilters(form.value.dataset) } catch { savedFilters.value = [] } }
function openForm(r) {
  formErr.value = ''; pickFilter.value = ''
  form.value = r ? { id: r.id, name: r.name, dataset: r.dataset, params: { ...r.params }, columns: [...r.columns], format: r.format, shared: r.shared,
                     schedule: r.schedule, send_time: r.send_time, weekday: r.weekday, monthday: r.monthday, recipientsText: r.recipients.join('\n') }
                 : { id: null, name: '', dataset: datasets.value[0]?.key || 'devices', params: {}, columns: [], format: 'csv', shared: false,
                     schedule: '', send_time: '06:00', weekday: 0, monthday: 1, recipientsText: '' }
  if (!r) form.value.columns = [...(datasets.value[0]?.default_columns || [])]
  loadFilters()
}
function onDataset() { form.value.params = {}; form.value.columns = [...ds.value.default_columns]; pickFilter.value = ''; loadFilters() }
function takeFilter() { const f = savedFilters.value.find(x => x.id === pickFilter.value); if (f) form.value.params = { ...f.params } }
function toggle(k) { const c = form.value.columns; const i = c.indexOf(k); i >= 0 ? c.splice(i, 1) : c.push(k) }

function saveBlob(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href) }
async function run(r, fmt) {
  busy.value = r.id
  try { saveBlob(await api.runReport(r.id, fmt), `${r.name}.${fmt}`); err.value = '' } catch (e) { err.value = await blobErr(e) } finally { busy.value = 0 }
}
async function preview() {
  const f = form.value
  try { saveBlob(await api.runAdhocReport({ dataset: f.dataset, params: f.params, columns: f.columns, format: f.format, title: f.name }), `${f.name || 'bericht'}.${f.format}`); formErr.value = '' }
  catch (e) { formErr.value = await blobErr(e) }
}
async function blobErr(e) {                                   // Fehlertext steckt bei Datei-Downloads im Blob
  try { const j = JSON.parse(await e.response.data.text()); return j.detail || errText(e) } catch { return errText(e) }
}
async function save() {
  const f = form.value
  const b = { name: f.name, dataset: f.dataset, params: f.params, columns: f.columns, format: f.format, shared: f.shared,
    schedule: f.schedule, send_time: f.send_time || '06:00', weekday: f.weekday, monthday: f.monthday,
    recipients: f.recipientsText.split(/[\s,;]+/).map(x => x.trim()).filter(Boolean) }
  try { f.id ? await api.updateReport(f.id, b) : await api.createReport(b); form.value = null; await load() } catch (e) { formErr.value = errText(e) }
}
const weekdays = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']
function scheduleText(r) {
  const at = `${t('um')} ${r.send_time}`
  if (r.schedule === 'daily') return `${t('täglich')} ${at}`
  if (r.schedule === 'weekly') return `${t('wöchentlich')} ${t(weekdays[r.weekday])} ${at}`
  return `${t('monatlich')} ${t('am')} ${r.monthday}. ${at}`
}
async function sendNow(r) {
  if (!confirm(t('Bericht „{n}“ jetzt an {m} Empfänger senden?', { n: r.name, m: r.recipients.length }))) return
  busy.value = r.id
  try { const j = await api.sendReport(r.id); err.value = ''; alert(j.status) } catch (e) { err.value = errText(e) } finally { busy.value = 0; await load() }
}
async function remove(r) {
  if (!confirm(t('Berichtsvorlage „{n}“ löschen?', { n: r.name }))) return
  try { await api.deleteReport(r.id); await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
