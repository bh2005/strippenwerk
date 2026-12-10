<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <p class="text-sm text-slate-500 dark:text-slate-400 max-w-3xl">{{ $t('Alle Telefone und DECT-Basisstationen mit ihrem Anschluss: Dose, Switchport, VLAN, PoE und Durchwahl. Hinweise zeigen fehlendes PoE oder Voice-VLAN und nicht angeschlossene Telefone.') }}</p>
      <button v-if="canPlan" :class="btnPrimary" @click="wizard = true">{{ $t('+ Telefon am Arbeitsplatz') }}</button>
    </div>
    <div class="flex flex-wrap gap-3 items-center">
      <select v-model="fSite" :class="inp" class="max-w-[14rem]" @change="load"><option value="">{{ $t('alle Standorte') }}</option><option v-for="s in sites" :key="s.id" :value="s.id">{{ s.code }} · {{ s.name }}</option></select>
      <input v-model="q" :class="inp" class="max-w-xs" :placeholder="$t('Telefon, Dose, Switch, Durchwahl, Name …')" />
      <label class="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300"><input type="checkbox" v-model="onlyWarn" />{{ ' ' + $t('nur mit Hinweisen') }}</label>
      <span class="text-xs text-slate-400">{{ $t('{n} von {m} mit Hinweisen', { n: phones.filter(p => p.warnings.length).length, m: phones.length }) }}</span>
    </div>
    <p v-if="error" class="text-sm text-red-500 dark:text-red-400">{{ error }}</p>
    <p v-if="loading" class="text-sm text-slate-400">{{ $t('Lade …') }}</p>

    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Telefon') }}</th><th :class="th">{{ $t('Dose') }}</th><th :class="th">{{ $t('Switchport') }}</th>
          <th :class="th">{{ $t('VLAN') }}</th><th :class="th">{{ $t('PoE') }}</th><th :class="th">{{ $t('Durchwahl') }}</th><th :class="th">{{ $t('Hinweise') }}</th></tr></thead>
        <tbody>
          <tr v-for="p in shown" :key="p.device_id" class="border-t border-slate-100 dark:border-slate-700 align-top">
            <td :class="td"><router-link :to="`/devices/${p.device_id}`" class="font-mono text-xs text-ks-600 dark:text-ks-400 hover:underline">{{ p.hostname }}</router-link>
              <span v-if="p.status === 'planned'" class="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">{{ $t('geplant') }}</span>
              <span class="block text-xs text-slate-400">{{ typeLabel(p.type) }}{{ p.location ? ' · ' + p.location : '' }}</span></td>
            <td :class="td" class="font-mono text-xs">{{ p.outlet?.label || '–' }}</td>
            <td :class="td" class="font-mono text-xs"><router-link v-if="p.switch_port" :to="`/devices/${p.switch_port.device_id}`" class="text-ks-600 dark:text-ks-400 hover:underline">{{ p.switch_port.label }}</router-link><span v-else class="text-slate-400">–</span></td>
            <td :class="td" class="text-xs">{{ p.config || '–' }}</td>
            <td :class="td" class="text-xs whitespace-nowrap">{{ p.poe ? '⚡ ' + poeShort(p.poe) : (p.switch_port ? $t('nein') : '–') }}</td>
            <td :class="td" class="text-xs"><div v-for="n in p.numbers" :key="n.number"><router-link :to="`/telephony?tab=numbers&block=${n.block_id}&ext=${n.extension}`" class="font-mono text-ks-600 dark:text-ks-400 hover:underline">{{ n.number }}</router-link>
              <span class="text-slate-500"> {{ n.holder }}</span></div><span v-if="!p.numbers.length" class="text-slate-400">–</span></td>
            <td :class="td" class="text-xs text-amber-600 dark:text-amber-400"><div v-for="w in p.warnings" :key="w">⚠ {{ $tApi(w) }}</div></td>
          </tr>
          <tr v-if="!shown.length && !loading"><td colspan="7" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Telefone gefunden.') }}</td></tr>
        </tbody>
      </table>
    </div>
    <WorkplaceWizard v-if="wizard" @close="wizard = false; load()" />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import WorkplaceWizard from './WorkplaceWizard.vue'
import { api, errText, hasRole } from '../api.js'
import { inp, card, th, td, btnPrimary, poeShort, typeLabel } from '../ui.js'

const phones = ref([]), sites = ref([]), fSite = ref(''), q = ref(''), onlyWarn = ref(false), error = ref(''), loading = ref(false), wizard = ref(false)
const canPlan = hasRole('planer')
const shown = computed(() => {
  const ql = q.value.trim().toLowerCase(), qd = ql.replace(/\D/g, '').replace(/^0+/, '')
  return phones.value.filter(p => (!onlyWarn.value || p.warnings.length) && (!ql
    || [p.hostname, p.location, p.outlet?.label, p.switch_port?.label, ...p.numbers.map(n => n.holder)].join(' ').toLowerCase().includes(ql)
    || (qd.length >= 2 && p.numbers.some(n => n.number.replace(/\D/g, '').includes(qd)))))
})

async function load() {
  loading.value = true; error.value = ''
  try { phones.value = await api.phones({ site_id: fSite.value || undefined }) } catch (e) { error.value = errText(e) } finally { loading.value = false }
}
onMounted(async () => { try { sites.value = await api.sites() } catch {} ; load() })
</script>
