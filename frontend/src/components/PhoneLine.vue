<template>
  <!-- Anschluss eines Telefons: Telefon → Dose → … → Switchport, VLAN, PoE, PC dahinter, Durchwahlen, Hinweise -->
  <div class="text-sm space-y-1.5">
    <div class="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-xs">
      <span class="text-slate-700 dark:text-slate-200">☎ {{ p.hostname }}<template v-if="p.lan">:{{ p.lan.name }}</template></span>
      <span class="text-slate-400">→</span>
      <router-link v-if="p.outlet" :to="`/devices/${p.outlet.device_id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ p.outlet.label }}</router-link>
      <span v-else class="text-slate-400">{{ $t('(keine Dose)') }}</span>
      <span class="text-slate-400">→ … →</span>
      <router-link v-if="p.switch_port" :to="`/devices/${p.switch_port.device_id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ p.switch_port.label }}</router-link>
      <span v-else class="text-slate-400">{{ $t('(kein Switch)') }}</span>
    </div>
    <div v-if="p.switch_port" class="flex flex-wrap gap-2 text-xs">
      <span class="px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 dark:bg-indigo-900/30 dark:text-indigo-300">{{ p.config || $t('keine VLAN-Konfiguration') }}</span>
      <span v-if="p.poe" class="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">⚡ {{ poeShort(p.poe) }}</span>
    </div>
    <div v-if="p.pc?.label" class="text-xs text-slate-500">{{ $t('Dahinter am Port {p}:', { p: p.pc.port }) + ' ' }}
      <router-link :to="`/devices/${p.pc.device_id}`" class="font-mono text-ks-600 dark:text-ks-400 hover:underline">{{ p.pc.label }}</router-link></div>
    <div v-for="n in p.numbers" :key="n.number" class="text-xs">
      <router-link :to="`/telephony?tab=numbers&block=${n.block_id}&ext=${n.extension}`" class="font-mono text-ks-600 dark:text-ks-400 hover:underline">☎ {{ n.number }}</router-link>
      <span class="text-slate-500"> · {{ n.holder }}</span></div>
    <p v-for="w in p.warnings" :key="w" class="text-xs text-amber-600 dark:text-amber-400">⚠ {{ $tApi(w) }}</p>
  </div>
</template>

<script setup>
import { poeShort } from '../ui.js'

defineProps({ p: { type: Object, required: true } })
</script>
