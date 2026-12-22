<template>
  <div v-if="visible" :class="card" class="p-4 space-y-3">
    <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Kontakte') }} <span class="font-normal text-slate-400">({{ links.length }})</span></h2>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>

    <table v-if="links.length" class="w-full text-sm">
      <thead><tr><th :class="th">{{ $t('Rolle') }}</th><th :class="th">{{ $t('Name') }}</th><th :class="th">{{ $t('Erreichbar unter') }}</th><th v-if="canWrite" :class="th"></th></tr></thead>
      <tbody>
        <tr v-for="l in links" :key="l.id" class="border-t border-slate-100 dark:border-slate-700">
          <td :class="td" class="text-slate-500">{{ l.role || '–' }}</td>
          <td :class="td">{{ l.name }}<span v-if="l.org" class="text-slate-400"> · {{ l.org }}</span></td>
          <td :class="td" class="text-xs space-x-2">
            <a v-if="l.email" :href="'mailto:' + l.email" class="text-ks-600 dark:text-ks-400 hover:underline">{{ l.email }}</a>
            <a v-if="l.phone" :href="'tel:' + l.phone.replace(/\s/g, '')" class="hover:underline">{{ l.phone }}</a>
            <a v-if="l.mobile" :href="'tel:' + l.mobile.replace(/\s/g, '')" class="hover:underline">{{ l.mobile }}</a>
            <span v-if="!l.email && !l.phone && !l.mobile" class="text-slate-400">–</span></td>
          <td v-if="canWrite" :class="td" class="text-right"><button :class="btnDanger" @click="remove(l)">{{ $t('Entfernen') }}</button></td>
        </tr>
      </tbody>
    </table>
    <p v-else class="text-sm text-slate-400">{{ $t('Keine Kontakte eingetragen.') }}</p>

    <template v-if="canWrite">
      <div class="grid grid-cols-1 sm:grid-cols-[2fr_2fr_auto] gap-2 items-end">
        <div><label :class="lbl">{{ $t('Kontakt') }}</label>
          <select v-model="pick" :class="inp"><option value="">{{ $t('– wählen –') }}</option><option v-for="c in directory" :key="c.id" :value="c.id">{{ c.name }}{{ c.org ? ' · ' + c.org : '' }}</option></select></div>
        <div><label :class="lbl">{{ $t('Rolle') }}</label><input v-model="role" :class="inp" list="contact-roles" maxlength="80" :placeholder="$t('z. B. Ansprechpartner vor Ort')" />
          <datalist id="contact-roles"><option v-for="r in roles" :key="r" :value="r" /></datalist></div>
        <button :class="btnPrimary" :disabled="!pick || busy" @click="add">{{ $t('Zuordnen') }}</button>
      </div>
      <button v-if="!creating" :class="btnLink" @click="creating = true">{{ $t('+ Neuen Kontakt anlegen') }}</button>
      <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-2 border-t border-slate-100 dark:border-slate-700 pt-3">
        <div><label :class="lbl">{{ $t('Name') }}</label><input v-model="nc.name" :class="inp" maxlength="120" /></div>
        <div><label :class="lbl">{{ $t('Organisation') }}</label><input v-model="nc.org" :class="inp" maxlength="120" /></div>
        <div><label :class="lbl">{{ $t('E-Mail') }}</label><input v-model="nc.email" :class="inp" maxlength="160" /></div>
        <div><label :class="lbl">{{ $t('Telefon') }}</label><input v-model="nc.phone" :class="inp" maxlength="60" /></div>
        <div class="sm:col-span-2 flex gap-2 justify-end">
          <button :class="btnGhost" @click="creating = false">{{ $t('Abbrechen') }}</button>
          <button :class="btnPrimary" :disabled="!nc.name.trim() || busy" @click="create">{{ $t('Anlegen und zuordnen') }}</button></div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { api, errText } from '../api.js'
import { inp, lbl, card, th, td, btnPrimary, btnGhost, btnDanger, btnLink } from '../ui.js'

/** Kontakte mit Rolle an Standort, Location/Rack oder WAN-Leitung (object-type: site | location | wan). */
const props = defineProps({ objectType: { type: String, required: true }, objectId: { type: Number, required: true } })
const links = ref([]), canWrite = ref(false), visible = ref(false), err = ref(''), busy = ref(false)
const directory = ref([]), roles = ref([])
const pick = ref(''), role = ref(''), creating = ref(false)
const nc = reactive({ name: '', org: '', email: '', phone: '' })

async function load() {
  try {
    const r = await api.contactLinks(props.objectType, props.objectId)
    links.value = r.links; canWrite.value = r.can_write; visible.value = true; err.value = ''
    if (r.can_write) { directory.value = await api.contacts(); roles.value = await api.contactRoles() }
  } catch (e) { visible.value = false }
}
async function add() {
  busy.value = true
  try { await api.addContactLink(props.objectType, props.objectId, { contact_id: pick.value, role: role.value }); pick.value = ''; role.value = ''; await load() }
  catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function create() {
  busy.value = true
  try {
    const c = await api.createContact({ ...nc })
    await api.addContactLink(props.objectType, props.objectId, { contact_id: c.id, role: role.value })
    Object.assign(nc, { name: '', org: '', email: '', phone: '' }); creating.value = false; role.value = ''; await load()
  } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
async function remove(l) { try { await api.removeContactLink(l.id); await load() } catch (e) { err.value = errText(e) } }
onMounted(load)
watch(() => [props.objectType, props.objectId], load)
</script>
