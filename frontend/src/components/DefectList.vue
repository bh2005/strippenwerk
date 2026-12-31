<template>
  <ul class="space-y-2">
    <li v-for="d in items" :key="d.id" class="rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-2 space-y-2">
      <div class="flex items-start gap-2 flex-wrap">
        <div class="flex-1 min-w-0">
          <div v-if="showDevice" class="text-xs text-slate-500 dark:text-slate-400">
            <span class="font-mono">{{ d.site_code || '–' }}</span> ·
            <router-link :to="`/devices/${d.object_id}`" class="text-ks-600 dark:text-ks-400 hover:underline font-medium">{{ d.hostname }}</router-link> · {{ d.plan_title }}
          </div>
          <div class="text-sm whitespace-pre-wrap" :class="d.done_on ? 'text-slate-400 line-through' : 'text-slate-800 dark:text-slate-100'">{{ d.title }}</div>
          <div class="text-xs text-slate-500 dark:text-slate-400">
            {{ $t('festgestellt am {d}', { d: fmtDate(d.found_on) }) }}
            <template v-if="d.assignee"> · {{ d.assignee }}</template>
            <template v-if="d.done_on"> · {{ $t('behoben am {d}', { d: fmtDate(d.done_on) }) }}<template v-if="d.done_by"> ({{ d.done_by }})</template><template v-if="d.done_note"> – {{ d.done_note }}</template></template>
            <template v-else> · <span :class="d.overdue ? 'text-red-600 dark:text-red-400 font-medium' : ''">{{ d.due_on ? $t('Frist {d}', { d: fmtDate(d.due_on) }) : $t('ohne Frist') }}</span></template>
          </div>
        </div>
        <span class="text-[11px] font-medium px-2 py-0.5 rounded-full whitespace-nowrap" :class="stateClass(d)">{{ d.done_on ? $t('behoben') : d.overdue ? $t('überfällig') : $t('offen') }}</span>
      </div>

      <div v-if="editable(d)" class="flex gap-3 flex-wrap">
        <template v-if="!d.done_on">
          <button :class="btnLink" @click="openDone(d)">{{ $t('Als behoben eintragen') }}</button>
          <button :class="btnLink" @click="openEdit(d)">{{ $t('Frist / Verantwortliche') }}</button>
        </template>
        <button v-else :class="btnLink" @click="reopen(d)">{{ $t('Wieder öffnen') }}</button>
      </div>

      <div v-if="form && form.id === d.id" class="rounded-lg bg-slate-50 dark:bg-slate-700/40 p-3 space-y-2">
        <div v-if="form.mode === 'done'" class="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <div><label :class="lbl">{{ $t('Behoben am') }}</label><input v-model="form.done_on" type="date" :min="d.found_on" :max="today" :class="inp" /></div>
          <div><label :class="lbl">{{ $t('Behoben durch') }}</label><input v-model="form.done_by" :class="inp" maxlength="200" /></div>
          <div><label :class="lbl">{{ $t('Notiz') }}</label><input v-model="form.note" :class="inp" maxlength="4000" /></div>
        </div>
        <div v-else class="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <div class="sm:col-span-3"><label :class="lbl">{{ $t('Mangel') }}</label><textarea v-model="form.title" rows="2" :class="inp" maxlength="4000" /></div>
          <div><label :class="lbl">{{ $t('Frist') }}</label><input v-model="form.due_on" type="date" :class="inp" /></div>
          <div class="sm:col-span-2"><label :class="lbl">{{ $t('Verantwortlich') }}</label><input v-model="form.assignee" :class="inp" maxlength="200" /></div>
        </div>
        <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
        <div class="flex gap-2 justify-end">
          <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
          <button :class="btnPrimary" :disabled="busy || (form.mode === 'done' ? !form.done_on : !form.title.trim())" @click="save">{{ $t('Speichern') }}</button>
        </div>
      </div>
    </li>
  </ul>
</template>

<script setup>
import { ref } from 'vue'
import { locale } from '../i18n.js'
import { api, errText } from '../api.js'
import { inp, lbl, btnPrimary, btnGhost, btnLink } from '../ui.js'

/** Mängel aus Prüfungen: Frist und Verantwortliche pflegen, als behoben eintragen, wieder öffnen. */
const props = defineProps({ items: { type: Array, required: true }, canEdit: { type: Boolean, default: false }, showDevice: { type: Boolean, default: false } })
const emit = defineEmits(['changed'])
const form = ref(null), err = ref(''), busy = ref(false)
const today = new Date().toISOString().slice(0, 10)
const fmtDate = s => new Date(s + 'T00:00:00').toLocaleDateString(locale())
const editable = d => d.can_edit ?? props.canEdit
const stateClass = d => d.done_on ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
  : d.overdue ? 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400' : 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'

function openDone(d) { err.value = ''; form.value = { id: d.id, mode: 'done', done_on: today, done_by: d.assignee, note: '' } }
function openEdit(d) { err.value = ''; form.value = { id: d.id, mode: 'edit', title: d.title, due_on: d.due_on || '', assignee: d.assignee } }
async function save() {
  busy.value = true
  const { id, mode, ...f } = form.value
  try {
    if (mode === 'done') await api.resolveDefect(id, f)
    else await api.updateDefect(id, { title: f.title, assignee: f.assignee, due_on: f.due_on || null, clear_due: !f.due_on })
    form.value = null; emit('changed')
  } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function reopen(d) {
  try { await api.reopenDefect(d.id); emit('changed') } catch (e) { err.value = errText(e); alert(err.value) }
}
</script>
