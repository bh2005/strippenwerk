<template>
  <div class="space-y-3">
    <p class="text-sm text-slate-500 dark:text-slate-400">{{ $t('Verzeichnis der Ansprechpartner. Zugeordnet werden sie am Standort, an Location/Rack und an der WAN-Leitung. Inaktive Kontakte bleiben eingetragen, lassen sich aber nicht neu zuordnen.') }}</p>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
    <div class="flex items-center gap-3">
      <input v-model="q" :class="inp" class="!w-64" :placeholder="$t('Suchen …')" @input="load" />
      <label class="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300"><input v-model="all" type="checkbox" @change="load" /> {{ $t('auch inaktive') }}</label>
      <button :class="btnPrimary" class="ml-auto" @click="open()">{{ $t('+ Kontakt') }}</button>
    </div>
    <div :class="card" class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead><tr><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Organisation') }}</th><th :class="th">{{ $t('E-Mail') }}</th><th :class="th">{{ $t('Telefon') }}</th><th :class="th">{{ $t('Zuordnungen') }}</th><th :class="th"></th></tr></thead>
        <tbody>
          <tr v-if="!rows.length"><td colspan="6" class="px-3 py-6 text-center text-slate-400">{{ $t('Keine Kontakte.') }}</td></tr>
          <tr v-for="c in rows" :key="c.id" class="border-t border-slate-100 dark:border-slate-700" :class="c.active ? '' : 'opacity-60'">
            <td :class="td">{{ c.name }}</td><td :class="td" class="text-slate-500">{{ c.org || '–' }}</td><td :class="td" class="text-xs">{{ c.email || '–' }}</td>
            <td :class="td" class="text-xs">{{ [c.phone, c.mobile].filter(Boolean).join(' / ') || '–' }}</td>
            <td :class="td"><button v-if="c.links" :class="btnLink" @click="show(c)">{{ c.links }}</button><span v-else class="text-slate-400">0</span></td>
            <td :class="td" class="text-right whitespace-nowrap"><button :class="btnLink" @click="open(c)">{{ $t('Bearbeiten') }}</button>
              <button :class="btnDanger" class="ml-2" @click="remove(c)">{{ $t('Löschen') }}</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="where" :class="card" class="p-3 text-sm space-y-1">
      <div class="font-medium">{{ where.c.name }} – {{ $t('eingetragen bei') }}</div>
      <div v-for="(o, i) in where.items" :key="i" class="text-slate-600 dark:text-slate-300">{{ typeLabel(o.object_type) }}: {{ o.label }}<span v-if="o.role" class="text-slate-400"> ({{ o.role }})</span></div>
    </div>

    <ModalDialog v-if="form" :title="form.id ? $t('Kontakt bearbeiten') : $t('Neuer Kontakt')" :error="formErr" @close="form = null">
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div><label :class="lbl">{{ $t('Name') }}</label><input v-model="form.name" :class="inp" maxlength="120" /></div>
        <div><label :class="lbl">{{ $t('Organisation') }}</label><input v-model="form.org" :class="inp" maxlength="120" /></div>
        <div><label :class="lbl">{{ $t('E-Mail') }}</label><input v-model="form.email" :class="inp" maxlength="160" /></div>
        <div><label :class="lbl">{{ $t('Telefon') }}</label><input v-model="form.phone" :class="inp" maxlength="60" /></div>
        <div><label :class="lbl">{{ $t('Mobil') }}</label><input v-model="form.mobile" :class="inp" maxlength="60" /></div>
        <div><label :class="lbl">{{ $t('Notiz') }}</label><input v-model="form.note" :class="inp" maxlength="500" /></div>
      </div>
      <label class="flex items-center gap-1.5 text-sm"><input v-model="form.active" type="checkbox" /> {{ $t('aktiv (zuordenbar)') }}</label>
      <template #footer>
        <button :class="btnGhost" @click="form = null">{{ $t('Abbrechen') }}</button>
        <button :class="btnPrimary" :disabled="!form.name.trim()" @click="save">{{ $t('Speichern') }}</button>
      </template>
    </ModalDialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import ModalDialog from './ModalDialog.vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnDanger, btnLink } from '../ui.js'
import { t } from '../i18n.js'

/** Verwaltung des Kontaktverzeichnisses (Anlegen, Ändern, Deaktivieren, Löschen mit Zuordnungen). */
const rows = ref([]), err = ref(''), formErr = ref(''), form = ref(null), q = ref(''), all = ref(false), where = ref(null)
const typeLabel = k => ({ site: t('Standort'), location: t('Location / Rack'), wan: t('WAN-Leitung') }[k] || k)

async function load() { try { rows.value = await api.contacts({ q: q.value, ...(all.value ? { all: true } : {}) }); err.value = '' } catch (e) { err.value = errText(e) } }
function open(c) { formErr.value = ''; form.value = c ? { ...c } : { id: null, name: '', org: '', email: '', phone: '', mobile: '', note: '', active: true } }
async function save() {
  const f = form.value
  const b = { name: f.name, org: f.org, email: f.email, phone: f.phone, mobile: f.mobile, note: f.note, active: f.active }
  try { f.id ? await api.updateContact(f.id, b) : await api.createContact(b); form.value = null; await load() } catch (e) { formErr.value = errText(e) }
}
async function show(c) { try { where.value = { c, items: await api.contactObjects(c.id) } } catch (e) { err.value = errText(e) } }
async function remove(c) {
  if (!confirm(t('Kontakt „{n}“ löschen? Seine {k} Zuordnungen werden ebenfalls entfernt.', { n: c.name, k: c.links }))) return
  try { await api.deleteContact(c.id); where.value = null; await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
</script>
