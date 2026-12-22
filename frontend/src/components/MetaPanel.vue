<template>
  <div v-if="visible" :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Tags und Felder') }}</h2>
      <button v-if="canWrite && !editing" :class="btnLink" @click="startEdit">{{ $t('Bearbeiten') }}</button>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <template v-if="!editing">
      <div v-if="tags.length" class="flex flex-wrap gap-1.5">
        <span v-for="g in tags" :key="g.id" class="rounded-full px-2 py-0.5 text-xs font-medium" :style="chip(g.color)">{{ g.name }}</span>
      </div>
      <p v-else class="text-sm text-slate-400">{{ $t('Keine Tags.') }}</p>
      <dl v-if="fields.length" class="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 text-sm">
        <template v-for="f in fields" :key="f.id">
          <div class="flex gap-2"><dt class="text-slate-400 min-w-[8rem]">{{ f.label }}</dt><dd class="text-slate-800 dark:text-slate-100 break-words">{{ show(f) }}</dd></div>
        </template>
      </dl>
    </template>

    <template v-else>
      <div v-if="allTags.length">
        <label :class="lbl">{{ $t('Tags') }}</label>
        <div class="flex flex-wrap gap-1.5">
          <button v-for="g in allTags" :key="g.id" type="button" class="rounded-full px-2 py-0.5 text-xs font-medium border"
                  :style="sel.has(g.id) ? chip(g.color) : { borderColor: g.color, color: g.color }" @click="toggle(g.id)">{{ g.name }}</button>
        </div>
      </div>
      <div v-if="fields.length" class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div v-for="f in fields" :key="f.id">
          <label :class="lbl">{{ f.label }}<span v-if="f.required" class="text-amber-600"> *</span></label>
          <select v-if="f.field_type === 'select'" v-model="form[f.key]" :class="inp"><option value="">–</option><option v-for="o in f.options" :key="o" :value="o">{{ o }}</option></select>
          <select v-else-if="f.field_type === 'bool'" v-model="form[f.key]" :class="inp"><option value="">–</option><option :value="true">{{ $t('Ja') }}</option><option :value="false">{{ $t('Nein') }}</option></select>
          <input v-else-if="f.field_type === 'date'" v-model="form[f.key]" type="date" :class="inp" />
          <input v-else-if="f.field_type === 'number'" v-model="form[f.key]" type="number" step="any" :class="inp" />
          <input v-else v-model="form[f.key]" :class="inp" maxlength="500" />
          <p v-if="f.note" class="text-[11px] text-slate-400 mt-0.5">{{ f.note }}</p>
        </div>
      </div>
      <div class="flex justify-end gap-2">
        <button :class="btnGhost" :disabled="busy" @click="editing = false">{{ $t('Abbrechen') }}</button>
        <button :class="btnPrimary" :disabled="busy || missing" :title="missing ? $t('Pflichtfelder ausfüllen') : ''" @click="save">{{ $t('Speichern') }}</button>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, btnPrimary, btnGhost, btnLink } from '../ui.js'
import { t } from '../i18n.js'

/** Tags und eigene Felder eines Objekts (Gerät, Location, Kabel). Die Definitionen pflegt die Verwaltung; Werte setzen darf, wer am Standort schreiben darf. */
const props = defineProps({ objectType: { type: String, required: true }, objectId: { type: Number, default: null } })
const tags = ref([]), fields = ref([]), allTags = ref([]), canWrite = ref(false), err = ref('')
const editing = ref(false), busy = ref(false), sel = ref(new Set()), form = reactive({})
const missing = computed(() => fields.value.some(f => f.required && (form[f.key] === '' || form[f.key] === null || form[f.key] === undefined)))
const defined = ref(false)                                   // gibt es überhaupt Tags oder Felder?
const visible = computed(() => !!props.objectId && (defined.value || tags.value.length > 0))

function chip(color) {                                       // Schriftfarbe nach Helligkeit des Hintergrunds
  const n = parseInt((color || '#00594f').slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255
  return { backgroundColor: color, borderColor: color, color: (r * 299 + g * 587 + b * 114) / 1000 > 150 ? '#1e293b' : '#ffffff' }
}
function show(f) {
  if (f.value === null || f.value === undefined) return '–'
  if (f.field_type === 'bool') return f.value ? t('Ja') : t('Nein')
  return String(f.value)
}
async function load() {
  if (!props.objectId) return
  try {
    const m = await api.objectMeta(props.objectType, props.objectId)
    tags.value = m.tags; fields.value = m.fields; canWrite.value = m.can_write; err.value = ''
    allTags.value = await api.tags()
    defined.value = allTags.value.length > 0 || m.fields.length > 0
  } catch (e) { err.value = errText(e) }
}
function startEdit() {
  sel.value = new Set(tags.value.map(g => g.id))
  for (const k of Object.keys(form)) delete form[k]
  for (const f of fields.value) form[f.key] = f.value !== null && f.value !== undefined ? f.value : (f.default !== null && f.default !== undefined ? f.default : '')
  editing.value = true
}
function toggle(id) { const s = new Set(sel.value); s.has(id) ? s.delete(id) : s.add(id); sel.value = s }
async function save() {
  busy.value = true
  try {
    const values = {}
    for (const f of fields.value) values[f.key] = form[f.key] === '' ? null : form[f.key]
    const m = await api.setObjectMeta(props.objectType, props.objectId, { tags: [...sel.value], fields: values })
    tags.value = m.tags; fields.value = m.fields; editing.value = false; err.value = ''
  } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
onMounted(load)
watch(() => [props.objectType, props.objectId], () => { editing.value = false; load() })
</script>
