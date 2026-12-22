<template>
  <div :class="card" class="p-4 space-y-2">
    <div class="flex items-center justify-between">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Änderungsverlauf') }}</h2>
      <button :class="btnLink" @click="toggle">{{ open ? $t('Ausblenden') : $t('Anzeigen') }}</button>
    </div>
    <template v-if="open">
      <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
      <p v-else-if="loaded && !entries.length" class="text-sm text-slate-400">{{ $t('Noch keine Änderungen an Feldern aufgezeichnet.') }}</p>
      <ul class="space-y-2">
        <li v-for="e in entries" :key="e.id" class="text-sm border-t border-slate-100 dark:border-slate-700 pt-2 first:border-0 first:pt-0">
          <div class="text-xs text-slate-500">{{ fmtTime(e.ts) }} · {{ e.actor }}<span v-if="e.action.includes('bulk')"> · {{ $t('Massenänderung') }}</span><span v-if="e.request_id" class="font-mono text-[10px] text-slate-400" :title="$t('Aktion-ID')"> · {{ e.request_id }}</span></div>
          <table class="mt-1 text-xs">
            <tr v-for="c in e.changes" :key="c.field">
              <td class="pr-3 text-slate-500 align-top whitespace-nowrap">{{ c.label }}</td>
              <td class="pr-2 text-red-600 dark:text-red-400 line-through align-top break-all">{{ c.old ?? '–' }}</td>
              <td class="pr-2 text-slate-400 align-top">→</td>
              <td class="text-emerald-700 dark:text-emerald-400 align-top break-all">{{ c.new ?? '–' }}</td>
            </tr>
          </table>
        </li>
      </ul>
      <button v-if="more" :class="btnLink" @click="load(true)">{{ $t('Mehr laden') }}</button>
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api, errText } from '../api.js'
import { card, btnLink, fmtTime } from '../ui.js'

/** Änderungsverlauf eines Objekts (Vorher/Nachher je Feld); wird erst beim Aufklappen geladen. */
const props = defineProps({ objectType: { type: String, required: true }, objectId: { type: Number, required: true } })
const PAGE = 50
const open = ref(false), loaded = ref(false), entries = ref([]), more = ref(false), err = ref('')
async function load(append = false) {
  try {
    const rows = await api.objectChanges(props.objectType, props.objectId, { limit: PAGE, offset: append ? entries.value.length : 0 })
    entries.value = append ? [...entries.value, ...rows] : rows
    more.value = rows.length === PAGE; err.value = ''; loaded.value = true
  } catch (e) { err.value = errText(e) }
}
function toggle() { open.value = !open.value; if (open.value && !loaded.value) load() }
</script>
