<template>
  <ModalDialog huge :title="title" :error="err" @close="done ? $emit('done', done) : $emit('close')">
    <!-- Schritt 1: was soll geändert werden? -->
    <div v-if="!result && !done" class="space-y-3">
      <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Haken setzen bei den Angaben, die für alle {n} Einträge gesetzt werden sollen. Nicht angehakte Angaben bleiben unverändert. Vor dem Ändern gibt es eine Vorschau.', { n: idList.length }) }}</p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-3">
        <template v-if="kind === 'cable'">
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.cable_type" type="checkbox" /> {{ $t('Kabelart') }}</label>
            <select v-model="form.cable_type" :class="inp" :disabled="!on.cable_type"><option v-for="ty in cableTypes" :key="ty.name" :value="ty.name">{{ ty.name }}</option></select>
          </div>
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.color" type="checkbox" /> {{ $t('Farbe') }}</label>
            <input v-model="form.color" :class="inp" :disabled="!on.color" maxlength="40" :placeholder="$t('leer = Farbe entfernen')" />
          </div>
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.provisional" type="checkbox" /> {{ $t('Vorläufig') }}</label>
            <select v-model="form.provisional" :class="inp" :disabled="!on.provisional"><option :value="true">{{ $t('ja (noch nicht verlegt)') }}</option><option :value="false">{{ $t('nein (verlegt)') }}</option></select>
          </div>
        </template>
        <template v-else-if="kind === 'port'">
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.medium" type="checkbox" /> {{ $t('Medium') }}</label>
            <select v-model="form.medium" :class="inp" :disabled="!on.medium"><option v-for="m in PORT_MEDIA" :key="m" :value="m">{{ m }}</option></select>
          </div>
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.speed" type="checkbox" /> {{ $t('Geschwindigkeit (Mbit/s)') }}</label>
            <input v-model="form.speed" type="number" min="0" :class="inp" :disabled="!on.speed" />
          </div>
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.poe" type="checkbox" /> {{ $t('PoE') }}</label>
            <select v-model="form.poe" :class="inp" :disabled="!on.poe"><option v-for="[k, l] in POE_CLASSES" :key="k" :value="k">{{ $t(l) }}</option></select>
          </div>
          <div>
            <label class="flex items-center gap-2" :class="lbl"><input v-model="on.description" type="checkbox" /> {{ $t('Beschreibung') }}</label>
            <div class="flex gap-2">
              <input v-model="form.description" :class="inp" :disabled="!on.description" maxlength="500" />
              <select v-model="form.description_mode" :class="inp" class="!w-36" :disabled="!on.description"><option value="replace">{{ $t('ersetzen') }}</option><option value="append">{{ $t('anhängen') }}</option></select>
            </div>
          </div>
        </template>
        <template v-else-if="kind === 'device'">
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.type" type="checkbox" /> {{ $t('Typ') }}</label>
          <select v-model="form.type" :class="inp" :disabled="!on.type"><option v-for="[k, l] in DEVICE_TYPES" :key="k" :value="k">{{ $t(l) }}</option></select>
        </div>
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.model" type="checkbox" /> {{ $t('Modell') }}</label>
          <input v-model="form.model" :class="inp" :disabled="!on.model" maxlength="120" :placeholder="$t('leer = Modell entfernen')" />
        </div>
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.status" type="checkbox" /> {{ $t('Status') }}</label>
          <select v-model="form.status" :class="inp" :disabled="!on.status"><option v-for="[k, l] in DEVICE_STATUS" :key="k" :value="k">{{ $t(l) }}</option></select>
        </div>
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.vendor" type="checkbox" /> {{ $t('Hersteller') }}</label>
          <input v-model="form.vendor" :class="inp" :disabled="!on.vendor" maxlength="120" :placeholder="$t('leer = Hersteller entfernen')" />
        </div>
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.location" type="checkbox" /> {{ $t('Location') }}</label>
          <select v-model="form.location_id" :class="inp" :disabled="!on.location"><option value="">{{ $t('– ohne Location –') }}</option><option v-for="l in locations" :key="l.id" :value="l.id">{{ l.path }}</option></select>
          <p class="text-[11px] text-slate-400 mt-0.5">{{ $t('Geräte mit HE-Position im Rack lassen sich nicht gesammelt verschieben.') }}</p>
        </div>
        </template>
        <div v-if="kind !== 'port'">
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.note" type="checkbox" /> {{ $t('Notiz') }}</label>
          <div class="flex gap-2">
            <input v-model="form.note" :class="inp" :disabled="!on.note" maxlength="2000" />
            <select v-model="form.note_mode" :class="inp" class="!w-36" :disabled="!on.note"><option value="replace">{{ $t('ersetzen') }}</option><option value="append">{{ $t('anhängen') }}</option></select>
          </div>
        </div>
        <div v-if="tags.length && kind !== 'port'">
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.addTags" type="checkbox" /> {{ $t('Tags hinzufügen') }}</label>
          <div class="flex flex-wrap gap-1.5" :class="on.addTags ? '' : 'opacity-50 pointer-events-none'">
            <button v-for="g in tags" :key="g.id" type="button" class="rounded-full px-2 py-0.5 text-xs font-medium border" :style="chip(g, form.addTags.has(g.id))" @click="toggle(form.addTags, g.id)">{{ g.name }}</button>
          </div>
        </div>
        <div v-if="tags.length && kind !== 'port'">
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.removeTags" type="checkbox" /> {{ $t('Tags entfernen') }}</label>
          <div class="flex flex-wrap gap-1.5" :class="on.removeTags ? '' : 'opacity-50 pointer-events-none'">
            <button v-for="g in tags" :key="g.id" type="button" class="rounded-full px-2 py-0.5 text-xs font-medium border" :style="chip(g, form.removeTags.has(g.id))" @click="toggle(form.removeTags, g.id)">{{ g.name }}</button>
          </div>
        </div>
        <div v-for="f in fields" :key="f.id">
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on['cf:' + f.key]" type="checkbox" /> {{ f.label }}</label>
          <select v-if="f.field_type === 'select'" v-model="form['cf:' + f.key]" :class="inp" :disabled="!on['cf:' + f.key]"><option value="">{{ $t('leer = Wert entfernen') }}</option><option v-for="o in f.options" :key="o" :value="o">{{ o }}</option></select>
          <select v-else-if="f.field_type === 'bool'" v-model="form['cf:' + f.key]" :class="inp" :disabled="!on['cf:' + f.key]"><option value="">{{ $t('leer = Wert entfernen') }}</option><option :value="true">{{ $t('Ja') }}</option><option :value="false">{{ $t('Nein') }}</option></select>
          <input v-else-if="f.field_type === 'date'" v-model="form['cf:' + f.key]" type="date" :class="inp" :disabled="!on['cf:' + f.key]" />
          <input v-else-if="f.field_type === 'number'" v-model="form['cf:' + f.key]" type="number" step="any" :class="inp" :disabled="!on['cf:' + f.key]" />
          <input v-else v-model="form['cf:' + f.key]" :class="inp" :disabled="!on['cf:' + f.key]" maxlength="500" />
        </div>
      </div>
    </div>

    <!-- Fertig: Rückgängig anbieten -->
    <div v-else-if="done" class="space-y-3">
      <p class="text-sm font-medium text-green-700 dark:text-green-400">{{ undone ? $t('Zurückgesetzt: {n} Einträge sind wieder im alten Zustand.', { n: done.changed }) : $t('{n} Einträge wurden geändert.', { n: done.changed }) }}</p>
      <p v-if="!undone" class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Die Massenänderung lässt sich zurücksetzen, solange die Einträge seither nicht erneut geändert wurden (auch später über „Letzte Massenänderungen“).') }}</p>
    </div>

    <!-- Schritt 2: Vorschau -->
    <div v-else class="space-y-3">
      <p class="text-sm">
        <span class="font-medium text-slate-700 dark:text-slate-200">{{ $t('{c} Einträge werden geändert', { c: result.changed }) }}</span>
        <span v-if="result.unchanged" class="text-slate-400"> · {{ $t('{n} unverändert', { n: result.unchanged }) }}</span>
        <span v-if="result.errors" class="text-red-500 dark:text-red-400"> · {{ $t('{n} mit Fehler', { n: result.errors }) }}</span>
      </p>
      <p v-if="result.errors" class="text-xs text-amber-600 dark:text-amber-400">{{ $t('Es wird nur ausgeführt, wenn alle Einträge fehlerfrei sind. Fehlerhafte Einträge lassen sich ausschließen.') }}</p>
      <div class="overflow-x-auto border border-slate-100 dark:border-slate-700 rounded-lg">
        <table class="w-full text-sm">
          <thead><tr class="bg-slate-50 dark:bg-slate-700/40"><th :class="th">{{ $t(KIND[kind].one) }}</th><th :class="th">{{ $t('Änderung') }}</th></tr></thead>
          <tbody>
            <tr v-for="i in result.items" :key="i.id" class="border-t border-slate-100 dark:border-slate-700 align-top">
              <td :class="td" class="font-medium whitespace-nowrap">{{ i.hostname }}</td>
              <td :class="td">
                <div v-if="!i.ok" class="text-red-500 dark:text-red-400">{{ i.error }}</div>
                <div v-else-if="!i.changes.length" class="text-slate-400">{{ $t('unverändert') }}</div>
                <ul v-else class="space-y-0.5">
                  <li v-for="c in i.changes" :key="c.field"><span class="text-slate-400">{{ c.label }}:</span>
                    <span class="text-slate-500 line-through ml-1 break-all">{{ show(c, c.old) }}</span> → <span class="font-medium text-slate-800 dark:text-slate-100 break-all">{{ show(c, c.new) }}</span></li>
                </ul>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <template #footer>
      <template v-if="done">
        <button v-if="!undone" :class="btnGhost" :disabled="busy" @click="undo">{{ $t('Rückgängig machen') }}</button>
        <button :class="btnPrimary" @click="$emit('done', done)">{{ $t('Schließen') }}</button>
      </template>
      <template v-else>
      <button :class="btnGhost" :disabled="busy" @click="result ? (result = null) : $emit('close')">{{ result ? $t('Zurück') : $t('Abbrechen') }}</button>
      <button v-if="!result" :class="btnPrimary" :disabled="busy || !anyChosen" @click="preview">{{ $t('Vorschau') }}</button>
      <template v-else>
        <button v-if="result.errors && result.errors < result.total" :class="btnGhost" :disabled="busy" @click="dropErrors">{{ $t('Fehlerhafte ausschließen') }}</button>
        <button :class="btnPrimary" :disabled="busy || result.errors > 0 || result.changed === 0" @click="apply">{{ $t('{c} Einträge ändern', { c: result.changed }) }}</button>
      </template>
      </template>
    </template>
  </ModalDialog>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import ModalDialog from './ModalDialog.vue'
import { api, errText } from '../api.js'
import { inp, lbl, th, td, btnPrimary, btnGhost, DEVICE_STATUS, DEVICE_TYPES, PORT_MEDIA, POE_CLASSES, statusLabel } from '../ui.js'
import { cableTypes, loadCableTypes } from '../catalog.js'
import { t } from '../i18n.js'

/** Massenänderung von Geräten mit Vorschau. Schritt 1: Angaben wählen, Schritt 2: Vorschau je Gerät, dann anwenden (alles oder nichts). */
const props = defineProps({ ids: { type: Array, required: true }, kind: { type: String, default: 'device' } })
const emit = defineEmits(['close', 'done'])
const KIND = { device: { one: 'Gerät', api: 'Devices' }, cable: { one: 'Kabel', api: 'Cables' }, port: { one: 'Port', api: 'Ports' }, location: { one: 'Location', api: 'Locations' } }
const run = what => api[`bulk${what}${KIND[props.kind].api}`](body())
const idList = ref([...props.ids])
const tags = ref([]), fields = ref([]), locations = ref([])
const on = reactive({ status: false, type: false, model: false, vendor: false, location: false, note: false, addTags: false, removeTags: false, cable_type: false, color: false, provisional: false, medium: false, speed: false, poe: false, description: false })
const form = reactive({ medium: 'RJ45', speed: '', poe: '', description: '', description_mode: 'replace', status: 'active', type: 'switch', model: '', cable_type: '', color: '', provisional: true, vendor: '', location_id: '', note: '', note_mode: 'replace', addTags: new Set(), removeTags: new Set() })
const result = ref(null), busy = ref(false), err = ref(''), done = ref(null), undone = ref(false)
const TITLE = { device: 'Massenänderung: {n} Geräte', cable: 'Massenänderung: {n} Kabel', port: 'Massenänderung: {n} Ports', location: 'Massenänderung: {n} Locations' }
const title = computed(() => t(TITLE[props.kind], { n: idList.value.length }))
const anyChosen = computed(() => on.medium || on.speed || on.poe || on.description || on.status || on.type || on.model || on.cable_type || on.color || on.provisional || on.vendor || on.location || on.note || (on.addTags && form.addTags.size) || (on.removeTags && form.removeTags.size) || fields.value.some(f => on['cf:' + f.key]))

function chip(g, active) { return active ? { backgroundColor: g.color, borderColor: g.color, color: '#fff' } : { borderColor: g.color, color: g.color } }
function toggle(set, id) { set.has(id) ? set.delete(id) : set.add(id) }
function show(c, v) {
  if (v === '' || v === null || v === undefined) return '–'
  return c.field === 'status' ? t(statusLabel(v)) : v
}
function body() {
  const b = { ids: idList.value }
  if (props.kind === 'device') {
    for (const k of ['status', 'type', 'model', 'vendor']) if (on[k]) b[k] = form[k]
    if (on.location) b.location_id = form.location_id === '' ? null : form.location_id
  } else if (props.kind === 'cable') {
    for (const k of ['cable_type', 'color', 'provisional']) if (on[k]) b[k] = form[k]
  } else if (props.kind === 'port') {
    if (on.medium) b.medium = form.medium
    if (on.speed) b.speed_mbps = form.speed === '' ? null : Number(form.speed)
    if (on.poe) b.poe = form.poe
    if (on.description) { b.description = form.description; b.description_mode = form.description_mode }
  }
  if (on.note) { b.note = form.note; b.note_mode = form.note_mode }
  if (on.addTags) b.add_tags = [...form.addTags]
  if (on.removeTags) b.remove_tags = [...form.removeTags]
  const fv = {}
  for (const f of fields.value) if (on['cf:' + f.key]) fv[f.key] = form['cf:' + f.key] === '' || form['cf:' + f.key] === undefined ? null : form['cf:' + f.key]
  if (Object.keys(fv).length) b.fields = fv
  return b
}
async function preview() {
  busy.value = true; err.value = ''
  try { result.value = await run('Preview') } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function undo() {
  busy.value = true; err.value = ''
  try { await api.undoBulkRun(done.value.run_id); undone.value = true } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
function dropErrors() { const bad = new Set(result.value.items.filter(i => !i.ok).map(i => i.id)); idList.value = idList.value.filter(i => !bad.has(i)); preview() }
async function apply() {
  busy.value = true; err.value = ''
  try { done.value = await run('Apply') } catch (e) { err.value = errText(e); try { result.value = await run('Preview') } catch {} } finally { busy.value = false }
}
onMounted(async () => {
  try { tags.value = await api.tags() } catch {}
  try { fields.value = (await api.customFields()).filter(f => f.applies_to.includes(props.kind)) } catch {}
  if (props.kind === 'cable') { await loadCableTypes(); form.cable_type = cableTypes.value[0]?.name || '' }
  try { locations.value = await api.locations() } catch {}
  for (const f of fields.value) { on['cf:' + f.key] = false; form['cf:' + f.key] = '' }
})
</script>
