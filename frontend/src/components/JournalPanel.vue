<template>
  <div :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Journal') }} <span class="text-xs font-normal text-slate-400">({{ entries.length }})</span></h2>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div v-if="canWrite" class="flex flex-col sm:flex-row gap-2">
      <select v-model="kind" :class="inp" class="sm:!w-36"><option v-for="[k, l] in KINDS" :key="k" :value="k">{{ $t(l) }}</option></select>
      <input v-model="comment" :class="inp" :placeholder="$t('Notiz zum Objekt (Strg+Enter speichert) …')" maxlength="4000" @keydown.ctrl.enter="add" />
      <button :class="btnPrimary" :disabled="!comment.trim() || busy" @click="add">{{ $t('Eintragen') }}</button>
    </div>

    <ul v-if="entries.length" class="space-y-2">
      <li v-for="e in entries" :key="e.id" class="flex gap-3 items-start border-l-4 pl-3 py-1" :class="BORDER[e.kind]">
        <div class="flex-1 min-w-0">
          <div class="text-sm text-slate-800 dark:text-slate-100 whitespace-pre-wrap break-words">{{ e.comment }}</div>
          <div class="text-[11px] text-slate-400"><span class="font-medium">{{ $t(LABEL[e.kind]) }}</span> · {{ e.created_by }} · {{ when(e.created_at) }}</div>
        </div>
        <button v-if="e.can_delete" :class="btnLink" @click="remove(e)">{{ $t('Löschen') }}</button>
      </li>
    </ul>
    <p v-else class="text-sm text-slate-400">{{ $t('Noch keine Journal-Einträge.') }}</p>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { t } from '../i18n.js'
import { api, errText } from '../api.js'
import { inp, card, btnPrimary, btnLink } from '../ui.js'

/** Journal eines Objekts (Gerät, Location, Kabel): Einträge mit Art; Schreiben für Planer/Techniker/Administratoren des Standorts. */
const props = defineProps({ objectType: { type: String, required: true }, objectId: { type: Number, default: null } })
const KINDS = [['info', 'Info'], ['success', 'Erfolg'], ['warning', 'Warnung'], ['danger', 'Fehler']]
const LABEL = { info: 'Info', success: 'Erfolg', warning: 'Warnung', danger: 'Fehler' }
const BORDER = { info: 'border-slate-300 dark:border-slate-600', success: 'border-emerald-500', warning: 'border-amber-500', danger: 'border-red-500' }
const entries = ref([]), canWrite = ref(false), err = ref(''), kind = ref('info'), comment = ref(''), busy = ref(false)
const when = ts => new Date(ts * 1000).toLocaleString()

async function load() {
  if (!props.objectId) { entries.value = []; return }
  try { const r = await api.journal(props.objectType, props.objectId); entries.value = r.entries; canWrite.value = r.can_write; err.value = '' } catch (e) { err.value = errText(e) }
}
async function add() {
  if (!comment.value.trim() || busy.value) return
  busy.value = true
  try { await api.addJournal({ object_type: props.objectType, object_id: props.objectId, kind: kind.value, comment: comment.value }); comment.value = ''; await load() }
  catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function remove(e) {
  if (!confirm(t('Journal-Eintrag löschen?'))) return
  try { await api.deleteJournal(e.id); await load() } catch (x) { err.value = errText(x) }
}
onMounted(load)
watch(() => [props.objectType, props.objectId], load)
</script>
