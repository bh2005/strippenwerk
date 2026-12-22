<template>
  <div class="space-y-6">
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <section :class="card" class="p-4 space-y-3">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Tags') }}</h2>
      <p class="text-xs text-slate-500">{{ $t('Schlagwörter, die sich an Geräte, Locations, Kabel, Standorte, WAN-Leitungen und Aufträge hängen lassen (z. B. „Brandschutz“, „Außenanlage“).') }}</p>
      <table v-if="tags.length" class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Farbe') }}</th><th :class="th">{{ $t('Notiz') }}</th><th :class="th">{{ $t('Verwendet') }}</th><th></th></tr></thead>
        <tbody>
          <tr v-for="g in tags" :key="g.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td"><span class="rounded-full px-2 py-0.5 text-xs font-medium" :style="{ backgroundColor: g.color, color: dark(g.color) ? '#fff' : '#1e293b' }">{{ g.name }}</span></td>
            <td :class="td" class="text-xs text-slate-500">{{ g.color }}</td>
            <td :class="td" class="text-slate-500">{{ g.note }}</td>
            <td :class="td"><button v-if="g.count" :class="btnLink" :title="$t('Objekte mit diesem Tag anzeigen')" @click="showUse(g)">{{ g.count }}</button><span v-else>0</span></td>
            <td :class="td" class="text-right whitespace-nowrap"><button :class="btnLink" @click="editTag(g)">{{ $t('Bearbeiten') }}</button> <button :class="btnDanger" class="ml-2" @click="delTag(g)">{{ $t('Löschen') }}</button></td>
          </tr>
        </tbody>
      </table>
      <div v-if="tagUse" class="rounded border border-slate-200 dark:border-slate-700 p-3 text-sm space-y-1">
        <div class="font-medium">{{ $t('Objekte mit dem Tag') }} „{{ tagUse.tag.name }}“ ({{ tagUse.items.length }})</div>
        <p v-if="!tagUse.items.length" class="text-slate-400">{{ $t('Keine sichtbaren Objekte.') }}</p>
        <div v-for="(o, i) in tagUse.items" :key="i"><span class="text-slate-400">{{ $t(OBJECTS[o.object_type] || o.object_type) }}:</span> <router-link :to="OBJECT_ROUTE[o.object_type](o)" class="text-ks-600 dark:text-ks-400 hover:underline">{{ o.label }}</router-link></div>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-[1fr_6rem_2fr_auto_auto] gap-2 items-end">
        <div><label :class="lbl">{{ $t('Name') }}</label><input v-model="tagForm.name" :class="inp" maxlength="40" /></div>
        <div><label :class="lbl">{{ $t('Farbe') }}</label><input v-model="tagForm.color" type="color" :class="inp" class="!p-1 h-[38px]" /></div>
        <div><label :class="lbl">{{ $t('Notiz') }}</label><input v-model="tagForm.note" :class="inp" maxlength="300" /></div>
        <button :class="btnPrimary" :disabled="!tagForm.name.trim()" @click="saveTag">{{ tagForm.id ? $t('Speichern') : $t('Anlegen') }}</button>
        <button v-if="tagForm.id" :class="btnGhost" @click="resetTag">{{ $t('Abbrechen') }}</button>
      </div>
    </section>

    <section :class="card" class="p-4 space-y-3">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Eigene Felder') }}</h2>
      <p class="text-xs text-slate-500">{{ $t('Zusatzfelder (z. B. Kostenstelle, Anlagennummer), die an Geräten, Locations und Kabeln gepflegt werden. Technischer Name und Feldart lassen sich nachträglich nicht ändern.') }}</p>
      <table v-if="fields.length" class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Bezeichnung') }}</th><th :class="th">{{ $t('Technischer Name') }}</th><th :class="th">{{ $t('Art') }}</th><th :class="th">{{ $t('Gilt für') }}</th><th :class="th">{{ $t('Werte') }}</th><th></th></tr></thead>
        <tbody>
          <tr v-for="f in fields" :key="f.id" class="border-t border-slate-100 dark:border-slate-700">
            <td :class="td">{{ f.label }}</td>
            <td :class="td" class="font-mono text-xs">{{ f.key }}</td>
            <td :class="td">{{ $t(TYPES[f.field_type]) }}<span v-if="f.options.length" class="text-xs text-slate-400"> ({{ f.options.join(', ') }})</span></td>
            <td :class="td" class="text-xs text-slate-500">{{ f.applies_to.map(a => $t(OBJECTS[a])).join(', ') }}<span v-if="f.required" class="ml-1 text-amber-600" :title="$t('Pflichtfeld')">*</span></td>
            <td :class="td">{{ f.count }}</td>
            <td :class="td" class="text-right whitespace-nowrap"><button :class="btnLink" @click="editField(f)">{{ $t('Bearbeiten') }}</button> <button :class="btnDanger" class="ml-2" @click="delField(f)">{{ $t('Löschen') }}</button></td>
          </tr>
        </tbody>
      </table>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div><label :class="lbl">{{ $t('Bezeichnung') }}</label><input v-model="fieldForm.label" :class="inp" maxlength="60" /></div>
        <div><label :class="lbl">{{ $t('Technischer Name') }}</label><input v-model="fieldForm.key" :class="inp" :disabled="!!fieldForm.id" maxlength="40" placeholder="kostenstelle" /></div>
        <div><label :class="lbl">{{ $t('Art') }}</label>
          <select v-model="fieldForm.field_type" :class="inp" :disabled="!!fieldForm.id"><option v-for="(l, k) in TYPES" :key="k" :value="k">{{ $t(l) }}</option></select></div>
        <div v-if="fieldForm.field_type === 'select'" class="sm:col-span-2"><label :class="lbl">{{ $t('Auswahl (durch Komma getrennt)') }}</label><input v-model="optionsText" :class="inp" placeholder="A, B, C" /></div>
        <div><label :class="lbl">{{ $t('Reihenfolge') }}</label><input v-model.number="fieldForm.sort" type="number" :class="inp" /></div>
        <div><label :class="lbl">{{ $t('Standardwert (Vorschlag)') }}</label><input v-model="fieldForm.default_value" :class="inp" maxlength="500" /></div>
        <label class="flex items-center gap-1.5 text-sm pb-2"><input v-model="fieldForm.required" type="checkbox" /> {{ $t('Pflichtfeld (nicht leerbar)') }}</label>
        <div class="sm:col-span-2"><label :class="lbl">{{ $t('Hinweis (unter dem Feld)') }}</label><input v-model="fieldForm.note" :class="inp" maxlength="300" /></div>
        <div class="sm:col-span-3 flex flex-wrap items-center gap-4 text-sm">
          <span :class="lbl" class="!mb-0">{{ $t('Gilt für') }}</span>
          <label v-for="(l, k) in OBJECTS" :key="k" class="flex items-center gap-1"><input type="checkbox" :value="k" v-model="fieldForm.applies_to" /> {{ $t(l) }}</label>
        </div>
      </div>
      <div class="flex gap-2">
        <button :class="btnPrimary" :disabled="!fieldForm.label.trim() || !fieldForm.key.trim() || !fieldForm.applies_to.length" @click="saveField">{{ fieldForm.id ? $t('Speichern') : $t('Anlegen') }}</button>
        <button v-if="fieldForm.id" :class="btnGhost" @click="resetField">{{ $t('Abbrechen') }}</button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, errText } from '../api.js'
import { t } from '../i18n.js'
import { inp, lbl, card, btnPrimary, btnGhost, btnLink, btnDanger, th, td } from '../ui.js'

/** Verwaltung der Tags und eigenen Felder (nur globale Administratoren). */
const TYPES = { text: 'Text', number: 'Zahl', bool: 'Ja/Nein', date: 'Datum', select: 'Auswahlliste' }
const OBJECTS = { device: 'Geräte', location: 'Locations', cable: 'Kabel', site: 'Standorte', wan: 'WAN-Leitungen', workorder: 'Aufträge' }
const OBJECT_ROUTE = { device: o => '/devices/' + o.object_id, workorder: o => '/workorders/' + o.object_id, site: () => '/sites', location: () => '/sites', wan: () => '/wan', cable: () => '/cablelist' }
const tagUse = ref(null)
async function showUse(g) { try { tagUse.value = tagUse.value?.tag.id === g.id ? null : { tag: g, items: await api.tagObjects(g.id) } } catch (e) { err.value = errText(e) } }
const tags = ref([]), fields = ref([]), err = ref('')
const blankTag = () => ({ id: null, name: '', color: '#00594f', note: '' })
const blankField = () => ({ id: null, key: '', label: '', field_type: 'text', options: [], applies_to: ['device', 'location', 'cable'], sort: 0, note: '', required: false, default_value: '' })
const tagForm = ref(blankTag()), fieldForm = ref(blankField()), optionsText = ref('')

const dark = c => { const n = parseInt(c.slice(1), 16); return (((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000) <= 150 }
async function load() { try { [tags.value, fields.value] = await Promise.all([api.tags(), api.customFields()]); err.value = '' } catch (e) { err.value = errText(e) } }

const resetTag = () => { tagForm.value = blankTag() }
const editTag = g => { tagForm.value = { ...g } }
async function saveTag() {
  const b = { name: tagForm.value.name, color: tagForm.value.color, note: tagForm.value.note }
  try { tagForm.value.id ? await api.updateTag(tagForm.value.id, b) : await api.createTag(b); resetTag(); await load() } catch (e) { err.value = errText(e) }
}
async function delTag(g) {
  if (!confirm(t('Tag „{n}“ löschen? Er wird von {c} Objekten entfernt.', { n: g.name, c: g.count }))) return
  try { await api.deleteTag(g.id); await load() } catch (e) { err.value = errText(e) }
}

const resetField = () => { fieldForm.value = blankField(); optionsText.value = '' }
const editField = f => { fieldForm.value = { ...f, applies_to: [...f.applies_to] }; optionsText.value = f.options.join(', ') }
async function saveField() {
  const f = fieldForm.value
  const b = { key: f.key.trim(), label: f.label, field_type: f.field_type, options: f.field_type === 'select' ? optionsText.value.split(',').map(s => s.trim()).filter(Boolean) : [],
              applies_to: f.applies_to, sort: f.sort || 0, note: f.note, required: !!f.required, default_value: f.default_value || '' }
  try { f.id ? await api.updateCustomField(f.id, b) : await api.createCustomField(b); resetField(); await load() } catch (e) { err.value = errText(e) }
}
async function delField(f) {
  if (!confirm(t('Feld „{n}“ löschen? Die {c} gespeicherten Werte gehen verloren.', { n: f.label, c: f.count }))) return
  try { await api.deleteCustomField(f.id); await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
