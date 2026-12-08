<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <h1 class="text-lg font-semibold text-slate-800 dark:text-slate-100">{{ $t('Kabelbündel') }}</h1>
      <button v-if="canEdit" :class="btnPrimary" @click="startNew">{{ $t('Neues Bündel') }}</button>
    </div>
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Ein Bündel fasst zusammengehörige Kabel unter einem Namen zusammen, z. B. einen Trunk mit 24 Kabeln oder ein Leerrohr. Kabel ordnest du hier zu, in der Massenverkabelung oder in der Kabelliste (Filter „Bündel“).') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <div v-if="edit" :class="card" class="p-4 grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
      <div><label class="text-xs text-slate-500">{{ $t('Name') }}</label><input v-model="edit.name" :class="inp" maxlength="120" /></div>
      <div class="md:col-span-2"><label class="text-xs text-slate-500">{{ $t('Beschreibung') }}</label><input v-model="edit.description" :class="inp" maxlength="2000" /></div>
      <div class="flex gap-2"><button :class="btnPrimary" @click="save">{{ $t('Speichern') }}</button><button :class="btnGhost" @click="edit = null">{{ $t('Abbrechen') }}</button></div>
    </div>

    <div v-for="b in bundles" :key="b.id" :class="card" class="overflow-hidden">
      <div class="px-4 py-2 flex items-center gap-3 flex-wrap bg-slate-50 dark:bg-slate-700/40">
        <button class="font-medium text-slate-800 dark:text-slate-100 hover:underline" @click="toggle(b)">{{ open === b.id ? '▾' : '▸' }} {{ b.name }}</button>
        <span class="text-xs text-slate-400">{{ $t('{n} Kabel', { n: b.cable_count }) }}</span>
        <span v-if="b.summary" class="text-xs font-mono text-slate-500">{{ b.summary }}</span>
        <span class="text-xs text-slate-500 flex-1">{{ b.description }}</span>
        <template v-if="canEdit">
          <button :class="btnLink" @click="edit = { id: b.id, name: b.name, description: b.description }">{{ $t('Bearbeiten') }}</button>
          <button :class="btnLink" @click="remove(b)">{{ $t('Löschen') }}</button>
        </template>
      </div>
      <div v-if="open === b.id" class="p-3 space-y-3">
        <table v-if="detail?.cables.length" class="w-full text-sm">
          <tbody>
            <tr v-for="c in detail.cables" :key="c.id" class="border-t first:border-t-0 border-slate-100 dark:border-slate-700">
              <td :class="td" class="font-mono text-xs">{{ c.cable_label || '#' + c.id }}</td>
              <td :class="td" class="text-xs">{{ c.cable_type }}<span v-if="c.spec"> · {{ c.spec }}</span><span v-if="c.length_m"> · {{ c.length_m }} m</span></td>
              <td :class="td" class="text-xs">{{ c.a_host }}:{{ c.a_port }} ↔ {{ c.b_host }}:{{ c.b_port }}</td>
              <td v-if="canEdit" :class="td" class="text-right"><button :class="btnLink" @click="unassign(b, c)">{{ $t('Entfernen') }}</button></td>
            </tr>
          </tbody>
        </table>
        <p v-else class="text-sm text-slate-400">{{ $t('Noch keine Kabel in diesem Bündel.') }}</p>
        <div v-if="canEdit" class="flex items-center gap-2 flex-wrap">
          <input v-model="search" :class="inp" class="!w-64 !py-1.5" :placeholder="$t('Kabel suchen (Nummer, Notiz) …')" @input="debouncedSearch" />
          <ul v-if="found.length" class="w-full text-sm">
            <li v-for="c in found" :key="c.id" class="flex items-center gap-3 py-1 border-t border-slate-100 dark:border-slate-700">
              <span class="font-mono text-xs w-32">{{ c.cable_label || '#' + c.id }}</span>
              <span class="text-xs flex-1">{{ c.port_a.device_hostname }}:{{ c.port_a.name }} ↔ {{ c.port_b.device_hostname }}:{{ c.port_b.name }}<span v-if="c.bundle_name" class="text-amber-600 dark:text-amber-400"> · {{ $t('in Bündel') }} {{ c.bundle_name }}</span></span>
              <button :class="btnLink" @click="assign(b, c)">{{ $t('Hinzufügen') }}</button>
            </li>
          </ul>
        </div>
      </div>
    </div>
    <p v-if="!bundles.length" class="text-sm text-slate-400">{{ $t('Keine Kabelbündel.') }}</p>
  </div>
</template>

<script setup>
import { t } from '../i18n.js'
import { onMounted, ref } from 'vue'
import { api, errText, hasRole } from '../api.js'
import { inp, card, td, btnPrimary, btnGhost, btnLink } from '../ui.js'

const bundles = ref([]), edit = ref(null), open = ref(null), detail = ref(null), err = ref('')
const search = ref(''), found = ref([]), canEdit = hasRole('planer')

async function load() { try { bundles.value = await api.bundles(); err.value = '' } catch (e) { err.value = errText(e) } }
async function reloadDetail() { if (open.value) detail.value = await api.bundle(open.value) }
async function toggle(b) {
  if (open.value === b.id) { open.value = null; detail.value = null; return }
  open.value = b.id; found.value = []; search.value = ''
  try { detail.value = await api.bundle(b.id) } catch (e) { err.value = errText(e) }
}
function startNew() { edit.value = { id: null, name: '', description: '' } }
async function save() {
  try {
    const body = { name: edit.value.name, description: edit.value.description }
    edit.value.id ? await api.updateBundle(edit.value.id, body) : await api.createBundle(body)
    edit.value = null; await load()
  } catch (e) { err.value = errText(e) }
}
async function remove(b) {
  if (!confirm(t('Bündel „{n}“ löschen? Die Kabel bleiben bestehen.', { n: b.name }))) return
  try { await api.deleteBundle(b.id); if (open.value === b.id) open.value = null; await load() } catch (e) { err.value = errText(e) }
}
let timer
function debouncedSearch() {
  clearTimeout(timer)
  timer = setTimeout(async () => {
    if (search.value.trim().length < 2) { found.value = []; return }
    try { found.value = (await api.cables({ q: search.value.trim() })).slice(0, 20) } catch (e) { err.value = errText(e) }
  }, 300)
}
async function assign(b, c) {
  try { await api.addBundleCables(b.id, [c.id]); found.value = found.value.filter(x => x.id !== c.id); await load(); await reloadDetail() } catch (e) { err.value = errText(e) }
}
async function unassign(b, c) {
  try { await api.removeBundleCables(b.id, [c.id]); await load(); await reloadDetail() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
