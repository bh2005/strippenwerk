<template>
  <div class="flex flex-wrap items-center gap-2">
    <select v-model="selectedId" :class="inp" class="!w-52" :title="$t('Gespeicherte Filter')" @change="apply">
      <option value="">{{ filters.length ? $t('Gespeicherte Filter …') : $t('Keine gespeicherten Filter') }}</option>
      <option v-for="f in filters" :key="f.id" :value="f.id">{{ f.name }}{{ f.shared ? ' ★' : '' }}</option>
    </select>
    <button v-if="selected?.can_delete" :class="btnDanger" @click="remove">{{ $t('Löschen') }}</button>
    <button :class="btnLink" @click="saving = !saving">{{ $t('Aktuellen Filter speichern') }}</button>
    <template v-if="saving">
      <input v-model="name" :class="inp" class="!w-44" maxlength="60" :placeholder="$t('Name des Filters')" @keydown.enter="save" />
      <label v-if="isAdmin()" class="flex items-center gap-1 text-xs text-slate-600 dark:text-slate-300" :title="$t('Für alle Benutzer sichtbar')"><input v-model="shared" type="checkbox" /> {{ $t('für alle') }}</label>
      <button :class="btnPrimary" :disabled="!name.trim()" @click="save">{{ $t('Speichern') }}</button>
    </template>
    <span v-if="err" class="text-xs text-red-500 dark:text-red-400">{{ err }}</span>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, errText, isAdmin } from '../api.js'
import { inp, btnPrimary, btnLink, btnDanger } from '../ui.js'
import { t } from '../i18n.js'

/** Gespeicherte Filter einer Listenansicht: persönlich, Administratoren können Filter für alle freigeben (★).
 *  `params` sind die aktuellen Filterwerte der Ansicht; beim Auswählen sendet die Komponente `apply` mit den gespeicherten Werten. */
const props = defineProps({ view: { type: String, required: true }, params: { type: Object, required: true } })
const emit = defineEmits(['apply'])
const filters = ref([]), selectedId = ref(''), saving = ref(false), name = ref(''), shared = ref(false), err = ref('')
const selected = computed(() => filters.value.find(f => f.id === selectedId.value))

async function load() { try { filters.value = await api.savedFilters(props.view); err.value = '' } catch (e) { err.value = errText(e) } }
function apply() { if (selected.value) emit('apply', { ...selected.value.params }) }
async function save() {
  if (!name.value.trim()) return
  try {
    const r = await api.saveFilter({ view: props.view, name: name.value.trim(), params: props.params, shared: shared.value })
    await load(); selectedId.value = r.id; saving.value = false; name.value = ''; shared.value = false; err.value = ''
  } catch (e) { err.value = errText(e) }
}
async function remove() {
  if (!selected.value || !confirm(t('Filter „{n}“ löschen?', { n: selected.value.name }))) return
  try { await api.deleteSavedFilter(selected.value.id); selectedId.value = ''; await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
