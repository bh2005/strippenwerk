<template>
  <div :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between">
      <h2 class="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{{ $t('Module') }} <span class="font-normal text-slate-400">({{ modules.length }})</span></h2>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <table v-if="modules.length" class="w-full text-sm">
      <thead><tr><th :class="th">{{ $t('Schacht') }}</th><th :class="th">{{ $t('Modul') }}</th><th :class="th">{{ $t('Art') }}</th><th :class="th">{{ $t('Ports') }}</th><th :class="th">{{ $t('Seriennummer') }}</th><th v-if="canWrite" :class="th"></th></tr></thead>
      <tbody>
        <tr v-for="m in modules" :key="m.id" class="border-t border-slate-100 dark:border-slate-700">
          <td :class="td" class="font-mono text-xs">{{ m.bay }}</td>
          <td :class="td">{{ [m.vendor, m.model].filter(Boolean).join(' ') }}<div v-if="m.note" class="text-[11px] text-slate-400">{{ m.note }}</div></td>
          <td :class="td" class="text-slate-500">{{ $t(KINDS[m.kind] || m.kind) }}</td>
          <td :class="td">{{ m.port_count }}<span v-if="m.cabled_ports" class="text-[11px] text-slate-400"> ({{ $t('{n} verkabelt', { n: m.cabled_ports }) }})</span></td>
          <td :class="td" class="font-mono text-xs">{{ m.serial || '–' }}</td>
          <td v-if="canWrite" :class="td" class="text-right whitespace-nowrap">
            <button :class="btnDanger" :title="m.cabled_ports ? $t('Erst die Kabel an den Ports des Moduls entfernen') : ''" :disabled="m.cabled_ports > 0" @click="remove(m)">{{ $t('Ausbauen') }}</button></td>
        </tr>
      </tbody>
    </table>
    <p v-else class="text-sm text-slate-400">{{ $t('Keine Module eingebaut.') }}</p>

    <div v-if="canWrite" class="grid grid-cols-1 sm:grid-cols-[2fr_1fr_1fr_auto] gap-2 items-end">
      <div><label :class="lbl">{{ $t('Modul') }}</label>
        <select v-model="form.model_id" :class="inp"><option value="">{{ $t('– wählen –') }}</option>
          <option v-for="m in models" :key="m.id" :value="m.id">{{ [m.vendor, m.model].filter(Boolean).join(' ') }}{{ m.port_total ? ' · ' + m.port_total + ' ' + $t('Ports') : '' }}</option></select></div>
      <div><label :class="lbl">{{ $t('Schacht') }}</label><input v-model="form.bay" :class="inp" maxlength="40" :placeholder="$t('z. B. 2 oder Te1/0/49')" /></div>
      <div><label :class="lbl">{{ $t('Seriennummer') }}</label><input v-model="form.serial" :class="inp" maxlength="80" /></div>
      <button :class="btnPrimary" :disabled="!form.model_id || !form.bay.trim() || busy" @click="install">{{ $t('Einbauen') }}</button>
    </div>
    <p v-if="canWrite && preview" class="text-[11px] text-slate-400">{{ $t('Ports entstehen z. B. als: {names}', { names: preview }) }}</p>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, th, td, btnPrimary, btnDanger } from '../ui.js'
import { t } from '../i18n.js'

/** Module (Steckmodule, Linecards, Netzteile) eines Geräts: Einbau in einen Schacht erzeugt die Ports, Ausbau nur ohne Kabel. */
const props = defineProps({ deviceId: { type: Number, required: true }, canWrite: { type: Boolean, default: false } })
const emit = defineEmits(['changed'])
const KINDS = { sfp: 'Steckmodul (SFP)', linecard: 'Linecard', psu: 'Netzteil', other: 'Sonstiges' }
const modules = ref([]), models = ref([]), err = ref(''), busy = ref(false)
const form = reactive({ model_id: '', bay: '', serial: '' })

const preview = computed(() => {                         // Beispiel-Portnamen aus Vorlage und Schacht
  const m = models.value.find(x => x.id === form.model_id)
  if (!m || !form.bay.trim()) return ''
  const names = []
  for (const g of m.ports) for (let i = g.start ?? 1; i < (g.start ?? 1) + (g.count ?? 1) && names.length < 3; i++) names.push(g.pattern.replace('{bay}', form.bay.trim()).replace('{n}', i))
  return names.join(', ') + (m.port_total > names.length ? ' …' : '')
})
async function load() {
  try { modules.value = await api.deviceModules(props.deviceId); err.value = '' } catch (e) { err.value = errText(e) }
}
async function install() {
  busy.value = true
  try { await api.installModule(props.deviceId, { model_id: form.model_id, bay: form.bay.trim(), serial: form.serial.trim() }); form.bay = ''; form.serial = ''; await load(); emit('changed') }
  catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function remove(m) {
  if (!confirm(t('Modul in Schacht „{b}“ ausbauen? Seine {n} Ports werden gelöscht.', { b: m.bay, n: m.port_count }))) return
  try { await api.removeModule(m.id); await load(); emit('changed') } catch (e) { err.value = errText(e) }
}
onMounted(async () => { load(); try { models.value = await api.moduleModels() } catch {} })
watch(() => props.deviceId, load)
</script>
