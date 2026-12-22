<template>
  <div v-if="data" :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between gap-2">
      <h2 class="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{{ $t('Checkmk live') }}</h2>
      <button :class="btnLink" :title="$t('Neu laden')" @click="load">↻</button>
    </div>
    <p v-if="!data.available" class="text-xs text-slate-400">{{ $t('Checkmk nicht verfügbar:') }} {{ data.reason }}</p>
    <p v-else-if="!data.known" class="text-xs text-slate-400">{{ $t('Der Host ist in Checkmk nicht bekannt.') }}</p>
    <template v-else>
      <div>
        <div class="text-xs text-slate-500">{{ $t('Host-Status') }}</div>
        <div class="flex items-center gap-2 mt-0.5"><span class="text-xs font-semibold px-2 py-0.5 rounded-full" :class="hostCls">{{ data.host.text }}</span>
          <span class="text-xs text-slate-500 truncate" :title="data.host.output">{{ data.host.output }}</span></div>
        <div v-if="data.host.last_check" class="text-[10px] text-slate-400 mt-0.5">{{ $t('letzte Prüfung') }} {{ ago(data.host.last_check) }}</div>
      </div>

      <div v-if="data.poe.services.length" class="space-y-1.5">
        <div class="text-xs text-slate-500">{{ $t('PoE-Verbrauch') }}</div>
        <div v-for="s in data.poe.services" :key="s.name" class="space-y-0.5">
          <div class="flex items-center justify-between text-xs"><span class="font-mono">{{ s.name.replace(' consumption', '') }}</span>
            <span>{{ s.used_w != null ? `${fmt(s.used_w)} W / ${fmt(s.budget_w)} W` : s.output }}<template v-if="s.pct != null"> · {{ fmt(s.pct) }} %</template></span></div>
          <div v-if="s.pct != null" class="h-2 rounded bg-slate-100 dark:bg-slate-700 overflow-hidden"><div class="h-full" :class="bar(s.pct)" :style="{ width: Math.min(100, s.pct) + '%' }"></div></div>
        </div>
      </div>

      <div v-if="data.power.length" class="space-y-1">
        <div class="text-xs text-slate-500">{{ $t('Netzteil / Strom') }}</div>
        <div v-for="s in data.power" :key="s.name" class="text-xs flex items-start gap-2">
          <span class="mt-1 h-2 w-2 rounded-full shrink-0" :class="dot(s.state)"></span>
          <span><span class="font-medium">{{ s.name }}</span> <span class="text-slate-500">{{ s.output }}</span></span>
        </div>
      </div>
      <p v-if="!data.poe.services.length && !data.power.length" class="text-xs text-slate-400">{{ $t('Keine PoE- oder Netzteil-Services in Checkmk.') }}</p>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '../api.js'
import { card, btnLink } from '../ui.js'

/** Live-Daten aus Checkmk neben den Stammdaten: Host-Status, PoE-Verbrauch, Netzteil-Services. */
const props = defineProps({ deviceId: { type: Number, required: true } })
const data = ref(null)
const fmt = n => (n == null ? '–' : Number(n).toLocaleString('de-DE', { maximumFractionDigits: 1 }))
const bar = pct => pct >= 95 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500'
const dot = s => s === 0 ? 'bg-emerald-500' : s === 1 ? 'bg-amber-500' : s === 2 ? 'bg-red-500' : 'bg-slate-400'
const hostCls = computed(() => {
  const s = data.value?.host?.state
  return s === 0 ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' : s == null ? 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300' : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
})
function ago(ts) {
  const m = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60))
  return m < 1 ? 'gerade eben' : m < 60 ? `vor ${m} Min.` : m < 1440 ? `vor ${Math.round(m / 60)} Std.` : `vor ${Math.round(m / 1440)} Tagen`
}
async function load() { try { data.value = await api.deviceCmkLive(props.deviceId) } catch { data.value = null } }
watch(() => props.deviceId, load, { immediate: true })
</script>
