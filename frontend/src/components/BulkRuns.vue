<template>
  <ModalDialog :title="$t('Letzte Massenänderungen')" :error="err" @close="$emit('close')">
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Eine Massenänderung lässt sich {d} Tage lang zurücksetzen – nur, wenn die Einträge seither nicht erneut geändert wurden (alles oder nichts).', { d: 14 }) }}</p>
    <p v-if="!runs.length" class="text-sm text-slate-400">{{ $t('Noch keine Massenänderungen.') }}</p>
    <table v-else class="w-full text-sm">
      <thead><tr><th :class="th">{{ $t('Zeit') }}</th><th :class="th">{{ $t('Von') }}</th><th :class="th">{{ $t('Änderung') }}</th><th :class="th">{{ $t('Einträge') }}</th><th :class="th"></th></tr></thead>
      <tbody>
        <tr v-for="r in runs" :key="r.id" class="border-t border-slate-100 dark:border-slate-700">
          <td :class="td" class="whitespace-nowrap text-xs">{{ time(r.created_at) }}</td>
          <td :class="td" class="text-xs">{{ r.actor }}</td>
          <td :class="td" class="text-xs">{{ $t({ cable: 'Kabel', port: 'Ports', location: 'Locations' }[r.object_type] || 'Geräte') }}: {{ r.summary }}</td>
          <td :class="td">{{ r.changed }}</td>
          <td :class="td" class="text-right whitespace-nowrap">
            <span v-if="r.undone" class="text-xs text-slate-400">{{ $t('zurückgesetzt von {u}', { u: r.undone_by }) }}</span>
            <button v-else-if="r.can_undo" :class="btnGhost" :disabled="busy === r.id" @click="undo(r)">{{ $t('Rückgängig') }}</button>
          </td>
        </tr>
      </tbody>
    </table>
    <template #footer><button :class="btnPrimary" @click="$emit('close')">{{ $t('Schließen') }}</button></template>
  </ModalDialog>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import ModalDialog from './ModalDialog.vue'
import { api, errText } from '../api.js'
import { th, td, btnPrimary, btnGhost } from '../ui.js'

/** Liste der letzten Massenänderungen mit „Rückgängig“. */
const emit = defineEmits(['close', 'changed'])
const runs = ref([]), err = ref(''), busy = ref(0)
const time = ts => new Date(ts * 1000).toLocaleString()
async function load() { try { runs.value = await api.bulkRuns(); err.value = '' } catch (e) { err.value = errText(e) } }
async function undo(r) {
  busy.value = r.id
  try { await api.undoBulkRun(r.id); emit('changed'); await load() } catch (e) { err.value = errText(e) } finally { busy.value = 0 }
}
onMounted(load)
</script>
