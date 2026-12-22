<template>
  <ModalDialog huge :title="title" :error="err" @close="$emit('close')">
    <!-- Schritt 1: was soll geändert werden? -->
    <div v-if="!result" class="space-y-3">
      <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Haken setzen bei den Angaben, die für alle {n} Geräte gesetzt werden sollen. Nicht angehakte Angaben bleiben unverändert. Vor dem Ändern gibt es eine Vorschau.', { n: idList.length }) }}</p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-3">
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
        <div>
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.note" type="checkbox" /> {{ $t('Notiz') }}</label>
          <div class="flex gap-2">
            <input v-model="form.note" :class="inp" :disabled="!on.note" maxlength="2000" />
            <select v-model="form.note_mode" :class="inp" class="!w-36" :disabled="!on.note"><option value="replace">{{ $t('ersetzen') }}</option><option value="append">{{ $t('anhängen') }}</option></select>
          </div>
        </div>
        <div v-if="tags.length">
          <label class="flex items-center gap-2" :class="lbl"><input v-model="on.addTags" type="checkbox" /> {{ $t('Tags hinzufügen') }}</label>
          <div class="flex flex-wrap gap-1.5" :class="on.addTags ? '' : 'opacity-50 pointer-events-none'">
            <button v-for="g in tags" :key="g.id" type="button" class="rounded-full px-2 py-0.5 text-xs font-medium border" :style="chip(g, form.addTags.has(g.id))" @click="toggle(form.addTags, g.id)">{{ g.name }}</button>
          </div>
        </div>
        <div v-if="tags.length">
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

    <!-- Schritt 2: Vorschau -->
    <div v-else class="space-y-3">
      <p class="text-sm">
        <span class="font-medium text-slate-700 dark:text-slate-200">{{ $t('{c} Geräte werden geändert', { c: result.changed }) }}</span>
        <span v-if="result.unchanged" class="text-slate-400"> · {{ $t('{n} unverändert', { n: result.unchanged }) }}</span>
        <span v-if="result.errors" class="text-red-500 dark:text-red-400"> · {{ $t('{n} mit Fehler', { n: result.errors }) }}</span>
      </p>
      <p v-if="result.errors" class="text-xs text-amber-600 dark:text-amber-400">{{ $t('Es wird nur ausgeführt, wenn alle Geräte fehlerfrei sind. Fehlerhafte Geräte lassen sich ausschließen.') }}</p>
      <div class="overflow-x-auto border border-slate-100 dark:border-slate-700 rounded-lg">
        <table class="w-full text-sm">
          <thead><tr class="bg-slate-50 dark:bg-slate-700/40"><th :class="th">{{ $t('Gerät') }}</th><th :class="th">{{ $t('Änderung') }}</th></tr></thead>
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
      <button :class="btnGhost" :disabled="busy" @click="result ? (result = null) : $emit('close')">{{ result ? $t('Zurück') : $t('Abbrechen') }}</button>
      <button v-if="!result" :class="btnPrimary" :disabled="busy || !anyChosen" @click="preview">{{ $t('Vorschau') }}</button>
      <template v-else>
        <button v-if="result.errors && result.errors < result.total" :class="btnGhost" :disabled="busy" @click="dropErrors">{{ $t('Fehlerhafte ausschließen') }}</button>
        <button :class="btnPrimary" :disabled="busy || result.errors > 0 || result.changed === 0" @click="apply">{{ $t('{c} Geräte ändern', { c: result.changed }) }}</button>
      </template>
    </template>
  </ModalDialog>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import ModalDialog from './ModalDialog.vue'
import { api, errText } from '../api.js'
import { inp, lbl, th, td, btnPrimary, btnGhost, DEVICE_STATUS, statusLabel } from '../ui.js'
import { t } from '../i18n.js'

/** Massenänderung von Geräten mit Vorschau. Schritt 1: Angaben wählen, Schritt 2: Vorschau je Gerät, dann anwenden (alles oder nichts). */
const props = defineProps({ ids: { type: Array, required: true } })
const emit = defineEmits(['close', 'done'])
const idList = ref([...props.ids])
const tags = ref([]), fields = ref([]), locations = ref([])
const on = reactive({ status: false, vendor: false, location: false, note: false, addTags: false, removeTags: false })
const form = reactive({ status: 'active', vendor: '', location_id: '', note: '', note_mode: 'replace', addTags: new Set(), removeTags: new Set() })
const result = ref(null), busy = ref(false), err = ref('')
const title = computed(() => t('Massenänderung: {n} Geräte', { n: idList.value.length }))
const anyChosen = computed(() => on.status || on.vendor || on.location || on.note || (on.addTags && form.addTags.size) || (on.removeTags && form.removeTags.size) || fields.value.some(f => on['cf:' + f.key]))

function chip(g, active) { return active ? { backgroundColor: g.color, borderColor: g.color, color: '#fff' } : { borderColor: g.color, color: g.color } }
function toggle(set, id) { set.has(id) ? set.delete(id) : set.add(id) }
function show(c, v) {
  if (v === '' || v === null || v === undefined) return '–'
  return c.field === 'status' ? t(statusLabel(v)) : v
}
function body() {
  const b = { ids: idList.value }
  if (on.status) b.status = form.status
  if (on.vendor) b.vendor = form.vendor
  if (on.location) b.location_id = form.location_id === '' ? null : form.location_id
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
  try { result.value = await api.bulkPreviewDevices(body()) } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
function dropErrors() { const bad = new Set(result.value.items.filter(i => !i.ok).map(i => i.id)); idList.value = idList.value.filter(i => !bad.has(i)); preview() }
async function apply() {
  busy.value = true; err.value = ''
  try { const r = await api.bulkApplyDevices(body()); emit('done', r) } catch (e) { err.value = errText(e); try { result.value = await api.bulkPreviewDevices(body()) } catch {} } finally { busy.value = false }
}
onMounted(async () => {
  try { tags.value = await api.tags() } catch {}
  try { fields.value = (await api.customFields()).filter(f => f.applies_to.includes('device')) } catch {}
  try { locations.value = await api.locations() } catch {}
  for (const f of fields.value) { on['cf:' + f.key] = false; form['cf:' + f.key] = '' }
})
</script>
