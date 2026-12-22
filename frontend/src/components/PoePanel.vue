<template>
  <div v-if="data && (data.budget_w || data.poe_ports || data.live.services.length)" :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between gap-2 flex-wrap">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('PoE-Budget') }}</h2>
      <span class="text-[11px] px-2 py-0.5 rounded-full" :class="badge.cls">{{ $t(badge.text) }}</span>
    </div>

    <!-- aktueller Verbrauch aus Checkmk -->
    <div v-if="data.live.available && data.live.services.length" class="space-y-1.5">
      <div class="text-xs text-slate-500">{{ $t('Aktueller Verbrauch (Checkmk)') }}</div>
      <div v-for="s in data.live.services" :key="s.name" class="space-y-0.5">
        <div class="flex items-center justify-between text-xs"><span class="font-mono">{{ s.name.replace(' consumption', '') }}</span>
          <span>{{ s.used_w != null ? `${fmt(s.used_w)} W / ${fmt(s.budget_w)} W` : s.output }}<template v-if="s.pct != null"> · {{ fmt(s.pct) }} %</template></span></div>
        <div v-if="s.pct != null" class="h-2 rounded bg-slate-100 dark:bg-slate-700 overflow-hidden"><div class="h-full" :class="bar(s.pct)" :style="{ width: Math.min(100, s.pct) + '%' }"></div></div>
      </div>
    </div>
    <p v-else-if="!data.live.available" class="text-xs text-slate-400">{{ $t('Aktueller Verbrauch nicht verfügbar:') }} {{ data.live.reason }}</p>
    <p v-else class="text-xs text-slate-400">{{ $t('In Checkmk gibt es keinen PoE-Service („POE n consumption“) für dieses Gerät.') }}</p>

    <!-- Planung: Summe der Verbraucher gegen das Budget -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
      <div><div class="text-xs text-slate-500">{{ $t('Budget') }}</div><div class="font-semibold">{{ data.budget_w ? fmt(data.budget_w) + ' W' : '–' }}</div>
        <div v-if="data.budget_source === 'checkmk'" class="text-[10px] text-slate-400">{{ $t('aus Checkmk') }}</div></div>
      <div><div class="text-xs text-slate-500">{{ $t('Geplant (Summe Verbraucher)') }}</div><div class="font-semibold">{{ fmt(data.planned_w) }} W</div></div>
      <div><div class="text-xs text-slate-500">{{ $t('Frei') }}</div><div class="font-semibold" :class="data.free_w != null && data.free_w < 0 ? 'text-red-600 dark:text-red-400' : ''">{{ data.free_w != null ? fmt(data.free_w) + ' W' : '–' }}</div></div>
      <div :title="$t('Alle verbundenen PoE-Ports mit ihrer Klasse (af 15,4 W, at 30 W, bt 60 W)')"><div class="text-xs text-slate-500">{{ $t('Worst-Case (Port-Klassen)') }}</div><div class="font-semibold">{{ fmt(data.worst_case_w) }} W</div></div>
    </div>
    <p v-if="data.unknown_count" class="text-xs text-amber-600 dark:text-amber-400">{{ $t('{n} verbundene Verbraucher ohne Angabe der PoE-Aufnahme – dort am Gerät „PoE-Aufnahme (W)“ eintragen.', { n: data.unknown_count }) }}</p>

    <div v-if="data.consumers.length">
      <button :class="btnLink" @click="open = !open">{{ open ? $t('Verbraucher ausblenden') : $t('{n} Verbraucher anzeigen', { n: data.consumers.length }) }}</button>
      <table v-if="open" class="mt-2 w-full text-xs">
        <thead><tr><th :class="th">{{ $t('Port') }}</th><th :class="th">{{ $t('Klasse') }}</th><th :class="th">{{ $t('Verbraucher') }}</th><th :class="th" class="text-right">{{ $t('Aufnahme') }}</th></tr></thead>
        <tbody><tr v-for="c in data.consumers" :key="c.port_id" class="border-t border-slate-100 dark:border-slate-700">
          <td :class="td" class="font-mono">{{ c.port }}</td><td :class="td">{{ c.class || '–' }}</td>
          <td :class="td"><router-link :to="'/devices/' + c.device_id" class="hover:underline">{{ c.device }}</router-link></td>
          <td :class="td" class="text-right">{{ c.draw_w != null ? fmt(c.draw_w) + ' W' : '–' }}</td></tr></tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '../api.js'
import { card, th, td, btnLink } from '../ui.js'

/** PoE-Budget eines Geräts: Live-Verbrauch aus Checkmk, Summe der Verbraucher gegen das Budget, Worst-Case nach Port-Klassen. */
const props = defineProps({ deviceId: { type: Number, required: true }, reload: { type: Number, default: 0 } })
const data = ref(null), open = ref(false)
const fmt = n => (n == null ? '–' : Number(n).toLocaleString('de-DE', { maximumFractionDigits: 1 }))
const bar = pct => pct >= 95 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500'
const BADGES = {
  ok: ['Im Budget', 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'],
  warn: ['Wenig Reserve (ab 80 %)', 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'],
  over: ['Budget überschritten', 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'],
  risk: ['Nur im Worst-Case zu knapp', 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'],
  unknown: ['Kein Budget hinterlegt', 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300'],
}
const badge = computed(() => { const b = BADGES[data.value?.status] || BADGES.unknown; return { text: b[0], cls: b[1] } })
async function load() { try { data.value = await api.devicePoe(props.deviceId) } catch { data.value = null } }
watch(() => [props.deviceId, props.reload], load, { immediate: true })
</script>
