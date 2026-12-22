<template>
  <div v-if="data" :class="card" class="p-4 space-y-3">
    <div class="flex items-center justify-between gap-2 flex-wrap">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Strom & Umgebung') }}</h2>
      <span class="text-[11px] px-2 py-0.5 rounded-full" :class="badge.cls">{{ $t(badge.text) }}</span>
    </div>

    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
      <div><div class="text-xs text-slate-500">{{ $t('Geplante Last') }}</div><div class="font-semibold">{{ fmt(data.planned_w) }} W</div></div>
      <div><div class="text-xs text-slate-500">{{ $t('Kapazität') }}</div>
        <div v-if="!editCap" class="font-semibold">{{ data.capacity_w ? fmt(data.capacity_w) + ' W' : '–' }}<button v-if="canWrite" :class="btnLink" class="ml-1 text-xs" @click="startCap">✎</button></div>
        <form v-else class="flex gap-1" @submit.prevent="saveCap"><input v-model.number="cap" type="number" min="0" step="any" :class="inp" class="!py-0.5 !w-24" /><button :class="btnLink" type="submit">{{ $t('OK') }}</button></form></div>
      <div><div class="text-xs text-slate-500">{{ $t('Frei') }}</div><div class="font-semibold" :class="data.free_w != null && data.free_w < 0 ? 'text-red-600 dark:text-red-400' : ''">{{ data.free_w != null ? fmt(data.free_w) + ' W' : '–' }}</div></div>
      <div><div class="text-xs text-slate-500">{{ $t('Auslastung') }}</div><div class="font-semibold">{{ data.pct != null ? fmt(data.pct) + ' %' : '–' }}</div></div>
    </div>
    <div v-if="data.pct != null" class="h-2 rounded bg-slate-100 dark:bg-slate-700 overflow-hidden"><div class="h-full" :class="data.pct >= 100 ? 'bg-red-500' : data.pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500'" :style="{ width: Math.min(100, data.pct) + '%' }"></div></div>
    <p v-if="data.unknown_count" class="text-xs text-amber-600 dark:text-amber-400">{{ $t('{n} Geräte ohne Angabe der Leistungsaufnahme – am Gerät „Leistungsaufnahme (W)“ eintragen.', { n: data.unknown_count }) }}</p>
    <p v-if="data.status === 'unknown' && !data.capacity_w" class="text-xs text-slate-400">{{ $t('Kapazität eintragen (z. B. Summe der Absicherung oder PDU-Leistung), dann wird die Auslastung berechnet.') }}</p>

    <!-- Umgebung -->
    <div class="space-y-1.5">
      <div class="text-xs text-slate-500">{{ $t('Temperatur & Feuchte (Checkmk)') }}</div>
      <p v-if="data.env_error" class="text-xs text-slate-400">{{ $t('Checkmk nicht verfügbar:') }} {{ data.env_error }}</p>
      <p v-else-if="!data.sensors.length" class="text-xs text-slate-400">{{ $t('Kein Sensor-Host zugeordnet.') }}</p>
      <div v-for="s in data.sensors" :key="s.id" class="text-xs">
        <div class="flex items-center justify-between gap-2"><span class="font-mono">{{ s.cmk_host }}<span v-if="s.inherited" class="text-slate-400 font-sans"> · {{ $t('von') }} {{ s.location }}</span></span>
          <button v-if="canWrite && !s.inherited" :class="btnLink" :title="$t('Zuordnung entfernen')" @click="removeSensor(s)">×</button></div>
        <div class="flex flex-wrap gap-1.5 mt-0.5">
          <span v-for="r in s.readings" :key="r.name" class="px-2 py-0.5 rounded-full" :class="chip(r)" :title="r.name">{{ r.kind === 'temperature' ? '🌡' : '💧' }} {{ fmt(r.value) }} {{ r.unit }}<span class="opacity-70"> · {{ r.name }}</span></span>
          <span v-if="!s.readings.length && !data.env_error" class="text-slate-400">{{ $t('keine Temperatur-/Feuchte-Services gefunden') }}</span>
        </div>
      </div>
      <form v-if="canWrite" class="flex gap-1.5 pt-1" @submit.prevent="addSensor">
        <input v-model="newHost" :class="inp" class="!py-1 !w-56" :placeholder="$t('Checkmk-Host, z. B. env-de-be-01')" /><button :class="btnLink" type="submit" :disabled="!newHost.trim()">{{ $t('Zuordnen') }}</button>
      </form>
      <p v-if="err" class="text-xs text-red-500">{{ err }}</p>
    </div>

    <div v-if="data.devices.length">
      <button :class="btnLink" @click="open = !open">{{ open ? $t('Geräte ausblenden') : $t('{n} Geräte anzeigen', { n: data.devices.length }) }}</button>
      <table v-if="open" class="mt-2 w-full text-xs">
        <thead><tr><th :class="th">{{ $t('Gerät') }}</th><th :class="th" class="text-right">{{ $t('Aufnahme') }}</th></tr></thead>
        <tbody><tr v-for="d in data.devices" :key="d.id" class="border-t border-slate-100 dark:border-slate-700">
          <td :class="td"><router-link :to="'/devices/' + d.id" class="hover:underline">{{ d.hostname }}</router-link><span v-if="d.planned" class="text-slate-400"> · {{ $t('geplant') }}</span></td>
          <td :class="td" class="text-right">{{ d.power_w != null ? fmt(d.power_w) + ' W' : '–' }}</td></tr></tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api, errText, canWriteMaster, hasRole } from '../api.js'
import { inp, card, th, td, btnLink } from '../ui.js'

/** Strom (geplante Last gegen Kapazität) und Umgebung (Temperatur/Feuchte aus Checkmk) einer Location. */
const props = defineProps({ locationId: { type: Number, required: true }, reload: { type: Number, default: 0 } })
const data = ref(null), open = ref(false), editCap = ref(false), cap = ref(null), newHost = ref(''), err = ref('')
const canWrite = canWriteMaster() || hasRole('planer')
const fmt = n => (n == null ? '–' : Number(n).toLocaleString('de-DE', { maximumFractionDigits: 1 }))
const BADGES = {
  ok: ['Im Rahmen', 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'],
  warn: ['Wenig Reserve (ab 80 %)', 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'],
  over: ['Kapazität überschritten', 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'],
  unknown: ['Keine Kapazität hinterlegt', 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300'],
}
const badge = computed(() => { const b = BADGES[data.value?.status] || BADGES.unknown; return { text: b[0], cls: b[1] } })
// Richtwerte: Temperatur ab 27 °C gelb, ab 32 °C rot; Feuchte außerhalb 20–80 % gelb
function chip(r) {
  const bad = r.kind === 'temperature' ? (r.value >= 32 ? 2 : r.value >= 27 ? 1 : 0) : (r.value < 20 || r.value > 80 ? 1 : 0)
  return ['bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200', 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400', 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'][bad]
}
async function load() { try { data.value = await api.locationPower(props.locationId) } catch { data.value = null } }
function startCap() { cap.value = data.value.capacity_w; editCap.value = true }
async function saveCap() { try { await api.setLocationPower(props.locationId, { capacity_w: cap.value === '' ? null : cap.value }); editCap.value = false; await load() } catch (e) { err.value = errText(e) } }
async function addSensor() { err.value = ''; try { await api.addLocationSensor(props.locationId, { cmk_host: newHost.value.trim() }); newHost.value = ''; await load() } catch (e) { err.value = errText(e) } }
async function removeSensor(s) { try { await api.deleteLocationSensor(s.id); await load() } catch (e) { err.value = errText(e) } }
watch(() => [props.locationId, props.reload], load, { immediate: true })
</script>
