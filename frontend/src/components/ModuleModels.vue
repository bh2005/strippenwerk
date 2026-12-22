<template>
  <div class="space-y-3">
    <div class="flex items-center justify-between gap-3">
      <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Modulmodelle (Steckmodule, Linecards, Netzteile) mit Port-Vorlage. Beim Einbau in einen Schacht eines Geräts entstehen die Ports; im Muster steht {bay} für den Schacht und {n} für den Zähler.') }}</p>
      <button v-if="canWrite" :class="btnPrimary" class="whitespace-nowrap" @click="open()">{{ $t('+ Modulmodell') }}</button>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
    <label class="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300"><input v-model="all" type="checkbox" @change="load" /> {{ $t('auch inaktive') }}</label>
    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Art') }}</th><th :class="th">{{ $t('Modell') }}</th><th :class="th">{{ $t('Ports') }}</th><th :class="th">{{ $t('Eingebaut') }}</th><th :class="th">{{ $t('Status') }}</th><th v-if="canWrite" :class="th"></th></tr></thead>
        <tbody>
          <tr v-if="!rows.length"><td :colspan="canWrite ? 6 : 5" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Modulmodelle.') }}</td></tr>
          <tr v-for="m in rows" :key="m.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td" class="text-slate-500">{{ $t(KINDS[m.kind] || m.kind) }}</td>
            <td :class="td">{{ [m.vendor, m.model].filter(Boolean).join(' ') }}<div v-if="m.description" class="text-[11px] text-slate-400">{{ m.description }}</div></td>
            <td :class="td">{{ m.port_total }}</td>
            <td :class="td">{{ m.installed }}</td>
            <td :class="td"><span class="text-[11px] px-2 py-0.5 rounded-full" :class="m.active ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-700'">{{ m.active ? $t('aktiv') : $t('inaktiv') }}</span></td>
            <td v-if="canWrite" :class="td" class="text-right whitespace-nowrap"><button :class="btnLink" @click="open(m)">{{ $t('Bearbeiten') }}</button>
              <button :class="btnDanger" class="ml-2" :disabled="m.installed > 0" :title="m.installed ? $t('Eingebaut – stattdessen auf inaktiv setzen') : ''" @click="remove(m)">{{ $t('Löschen') }}</button></td>
          </tr>
        </tbody>
      </table>
    </div>

    <ModalDialog v-if="form" wide :title="form.id ? $t('Modulmodell bearbeiten') : $t('Neues Modulmodell')" :error="formErr" @close="form = null">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div><label :class="lbl">{{ $t('Hersteller') }}</label><input v-model="form.vendor" :class="inp" maxlength="80" /></div>
        <div><label :class="lbl">{{ $t('Modell') }}</label><input v-model="form.model" :class="inp" maxlength="120" /></div>
        <div><label :class="lbl">{{ $t('Art') }}</label><select v-model="form.kind" :class="inp"><option v-for="(l, k) in KINDS" :key="k" :value="k">{{ $t(l) }}</option></select></div>
        <div><label :class="lbl">{{ $t('Artikelnummer') }}</label><input v-model="form.article_no" :class="inp" maxlength="60" /></div>
        <div class="sm:col-span-2"><label :class="lbl">{{ $t('Beschreibung') }}</label><input v-model="form.description" :class="inp" maxlength="500" /></div>
      </div>
      <div class="space-y-2">
        <div class="flex items-center justify-between"><label :class="lbl" class="!mb-0">{{ $t('Port-Vorlage') }}</label><button :class="btnLink" @click="addGroup">{{ $t('+ Port-Gruppe') }}</button></div>
        <p v-if="!form.ports.length" class="text-xs text-slate-400">{{ $t('Keine Ports (z. B. Netzteil).') }}</p>
        <div v-for="(g, i) in form.ports" :key="i" class="grid grid-cols-2 sm:grid-cols-[2fr_4rem_4rem_5rem_5rem_5rem_auto_auto] gap-2 items-end border-t border-slate-100 dark:border-slate-700 pt-2">
          <div class="col-span-2 sm:col-span-1"><label :class="lbl">{{ $t('Muster') }}</label><input v-model="g.pattern" :class="inp" class="font-mono text-xs" placeholder="{bay}/{n}" /></div>
          <div><label :class="lbl">{{ $t('ab') }}</label><input v-model.number="g.start" type="number" min="0" :class="inp" /></div>
          <div><label :class="lbl">{{ $t('Anzahl') }}</label><input v-model.number="g.count" type="number" min="1" max="256" :class="inp" /></div>
          <div><label :class="lbl">{{ $t('Medium') }}</label><select v-model="g.medium" :class="inp"><option v-for="x in PORT_MEDIA" :key="x" :value="x">{{ x }}</option></select></div>
          <div><label :class="lbl">Mbit/s</label><input v-model.number="g.speed_mbps" type="number" min="0" :class="inp" /></div>
          <div><label :class="lbl">PoE</label><select v-model="g.poe" :class="inp"><option v-for="[k, l] in POE_CLASSES" :key="k" :value="k">{{ k ? poeShort(k) : '–' }}</option></select></div>
          <label class="flex items-center gap-1 text-xs pb-2"><input v-model="g.dual" type="checkbox" /> {{ $t('dual') }}</label>
          <button :class="btnDanger" class="pb-2" @click="form.ports.splice(i, 1)">✕</button>
        </div>
      </div>
      <label class="flex items-center gap-1.5 text-sm"><input v-model="form.active" type="checkbox" /> {{ $t('aktiv (zum Einbau wählbar)') }}</label>
      <template #footer>
        <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
        <button :class="btnPrimary" :disabled="!form.model.trim()" @click="save">{{ $t('Speichern') }}</button>
      </template>
    </ModalDialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import ModalDialog from './ModalDialog.vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnDanger, btnLink, PORT_MEDIA, POE_CLASSES, poeShort } from '../ui.js'
import { t } from '../i18n.js'

/** Katalog der Modulmodelle (Steckmodule, Linecards, Netzteile) mit Port-Vorlage; Pflege wie bei den Gerätemodellen. */
defineProps({ canWrite: { type: Boolean, default: false } })
const KINDS = { sfp: 'Steckmodul (SFP)', linecard: 'Linecard', psu: 'Netzteil', other: 'Sonstiges' }
const rows = ref([]), err = ref(''), formErr = ref(''), form = ref(null), all = ref(false)
const blankGroup = () => ({ pattern: '{bay}/{n}', start: 1, count: 1, medium: 'RJ45', speed_mbps: null, poe: '', dual: false })

async function load() { try { rows.value = await api.moduleModels(all.value ? { all: true } : {}); err.value = '' } catch (e) { err.value = errText(e) } }
function open(m) {
  formErr.value = ''
  form.value = m ? JSON.parse(JSON.stringify(m)) : { id: null, vendor: '', model: '', kind: 'sfp', article_no: '', description: '', ports: [], note: '', active: true }
}
function addGroup() { form.value.ports.push(blankGroup()) }
async function save() {
  const f = form.value
  const b = { vendor: f.vendor, model: f.model, kind: f.kind, article_no: f.article_no, description: f.description, note: f.note || '', active: f.active,
              ports: f.ports.map(g => ({ ...g, speed_mbps: g.speed_mbps || null })) }
  try { f.id ? await api.updateModuleModel(f.id, b) : await api.createModuleModel(b); form.value = null; await load() } catch (e) { formErr.value = errText(e) }
}
async function remove(m) {
  if (!confirm(t('Modulmodell „{n}“ löschen?', { n: m.model }))) return
  try { await api.deleteModuleModel(m.id); await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
