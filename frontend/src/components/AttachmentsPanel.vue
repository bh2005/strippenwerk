<template>
  <div :class="card" class="p-4 space-y-3" @dragover.prevent="drag = canUpload" @dragleave.prevent="drag = false" @drop.prevent="onDrop">
    <div class="flex items-center justify-between gap-2 flex-wrap">
      <h2 class="text-sm font-semibold text-slate-700 dark:text-slate-200">{{ $t('Bilder und Dokumente') }} <span class="text-xs font-normal text-slate-400">({{ items.length }})</span></h2>
      <div v-if="canUpload" class="flex gap-3 items-center">
        <label :class="btnLink" class="cursor-pointer">{{ $t('Foto aufnehmen') }}
          <input type="file" accept="image/*" capture="environment" class="hidden" @change="onPick" /></label>
        <label :class="btnLink" class="cursor-pointer">{{ $t('+ Dateien') }}
          <input type="file" multiple :accept="ACCEPT" class="hidden" @change="onPick" /></label>
      </div>
    </div>
    <p v-if="err" class="text-sm text-red-500 dark:text-red-400">{{ err }}</p>
    <div v-if="busy" class="text-xs text-slate-500 dark:text-slate-400">{{ $t('Wird hochgeladen …') }}</div>
    <div v-if="drag" class="rounded-lg border-2 border-dashed border-ks-500 p-6 text-center text-sm text-ks-600 dark:text-ks-400">{{ $t('Dateien hier ablegen') }}</div>

    <div v-if="images.length" class="grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-6 gap-2">
      <button v-for="a in images" :key="a.id" class="group relative aspect-square rounded-lg overflow-hidden bg-slate-100 dark:bg-slate-700" :title="a.caption || a.filename" @click="openImage(a)">
        <img v-if="thumbs[a.id]" :src="thumbs[a.id]" :alt="a.caption || a.filename" class="w-full h-full object-cover group-hover:opacity-90" />
        <span v-if="a.caption" class="absolute inset-x-0 bottom-0 bg-black/50 text-white text-[10px] px-1 py-0.5 truncate">{{ a.caption }}</span>
      </button>
    </div>

    <ul v-if="docs.length" class="divide-y divide-slate-100 dark:divide-slate-700">
      <li v-for="a in docs" :key="a.id" class="flex items-center gap-3 py-1.5">
        <span class="text-[10px] font-bold uppercase w-10 text-center rounded bg-slate-100 dark:bg-slate-700 text-slate-500 dark:text-slate-300 py-0.5">{{ ext(a.filename) }}</span>
        <div class="flex-1 min-w-0">
          <button class="text-sm text-ks-600 dark:text-ks-400 hover:underline truncate block text-left max-w-full" @click="openDoc(a)">{{ a.filename }}</button>
          <div class="text-[11px] text-slate-400">{{ size(a.size) }} · {{ a.created_by }} · {{ when(a.created_at) }}<template v-if="a.caption"> · {{ a.caption }}</template></div>
        </div>
        <button :class="btnLink" @click="download(a)">{{ $t('Herunterladen') }}</button>
        <button v-if="a.can_delete" :class="btnDanger" @click="remove(a)">{{ $t('Löschen') }}</button>
      </li>
    </ul>
    <p v-if="!items.length && !busy" class="text-sm text-slate-400">{{ canUpload ? $t('Noch keine Dateien. Fotos vom Montageort, Typenschild oder Datenblätter hierher ziehen oder hochladen (bis {n} MB).', { n: maxMb }) : $t('Noch keine Dateien.') }}</p>

    <!-- Großansicht -->
    <div v-if="view" class="fixed inset-0 z-50 bg-black/80 flex flex-col" @click.self="closeView" @keydown.esc="closeView" tabindex="0" ref="viewer">
      <div class="flex items-center gap-3 p-3 text-white text-sm">
        <span class="flex-1 truncate">{{ view.a.filename }} <span class="text-white/60">· {{ view.a.width }}×{{ view.a.height }} · {{ size(view.a.size) }} · {{ view.a.created_by }}</span></span>
        <button v-if="images.length > 1" class="px-2 hover:underline" @click="step(-1)">‹</button>
        <button v-if="images.length > 1" class="px-2 hover:underline" @click="step(1)">›</button>
        <button class="hover:underline" @click="download(view.a)">{{ $t('Herunterladen') }}</button>
        <button v-if="view.a.can_delete" class="text-red-300 hover:underline" @click="remove(view.a)">{{ $t('Löschen') }}</button>
        <button class="text-xl leading-none px-2" :title="$t('Schließen')" @click="closeView">×</button>
      </div>
      <div class="flex-1 min-h-0 flex items-center justify-center p-3" @click.self="closeView">
        <img v-if="view.url" :src="view.url" :alt="view.a.caption || view.a.filename" class="max-w-full max-h-full object-contain" />
      </div>
      <div class="p-3 flex gap-2 items-center">
        <input v-if="view.a.can_edit" v-model="view.caption" :class="inp" class="flex-1" maxlength="500" :placeholder="$t('Beschreibung, z. B. Decke Flur über Tür 1.07')" @keydown.enter="saveCaption" />
        <span v-else class="flex-1 text-white text-sm">{{ view.a.caption }}</span>
        <button v-if="view.a.can_edit && view.caption !== view.a.caption" :class="btnPrimary" @click="saveCaption">{{ $t('Speichern') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { t, locale } from '../i18n.js'
import { api, errText } from '../api.js'
import { inp, card, btnPrimary, btnLink, btnDanger } from '../ui.js'

/** Bilder und Dokumente eines Objekts (Gerät, Standort, Location, Kabel, Wartungsvertrag).
 *  Dateien werden mit der Anmeldung abgerufen (Blob), deshalb keine direkten Links auf die API. */
const props = defineProps({ objectType: { type: String, required: true }, objectId: { type: Number, default: null } })
const ACCEPT = 'image/jpeg,image/png,image/webp,.pdf,.txt,.csv,.docx,.xlsx,.pptx,.odt,.ods'
const items = ref([]), canUpload = ref(false), maxMb = ref(20), err = ref(''), busy = ref(false), drag = ref(false)
const thumbs = ref({}), view = ref(null), viewer = ref(null)
const images = computed(() => items.value.filter(a => a.kind === 'image'))
const docs = computed(() => items.value.filter(a => a.kind !== 'image'))
const ext = n => (n.includes('.') ? n.split('.').pop() : '?').slice(0, 4)
const size = b => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`)
const when = ts => new Date(ts * 1000).toLocaleDateString(locale())

function revokeThumbs() { for (const u of Object.values(thumbs.value)) URL.revokeObjectURL(u); thumbs.value = {} }
async function load() {
  revokeThumbs()
  if (!props.objectId) { items.value = []; return }
  try {
    const r = await api.attachments(props.objectType, props.objectId)
    items.value = r.items; canUpload.value = r.can_upload; maxMb.value = r.max_mb; err.value = ''
    for (const a of images.value) api.attachmentBlob(a.id, true).then(b => { thumbs.value = { ...thumbs.value, [a.id]: URL.createObjectURL(b) } }).catch(() => {})
  } catch (e) { err.value = errText(e) }
}
async function upload(files) {
  files = [...files]
  if (!files.length) return
  const tooBig = files.find(f => f.size > maxMb.value * 1048576)
  if (tooBig) { err.value = t('„{n}“ ist größer als {m} MB', { n: tooBig.name, m: maxMb.value }); return }
  busy.value = true; err.value = ''
  try { await api.uploadAttachments(props.objectType, props.objectId, files); await load() } catch (e) { err.value = errText(e) } finally { busy.value = false }
}
function onPick(e) { upload(e.target.files); e.target.value = '' }
function onDrop(e) { drag.value = false; if (canUpload.value) upload(e.dataTransfer.files) }
async function openImage(a) {
  view.value = { a, url: '', caption: a.caption || '' }
  nextTick(() => viewer.value?.focus())
  try { const b = await api.attachmentBlob(a.id); if (view.value?.a.id === a.id) view.value.url = URL.createObjectURL(b) } catch (e) { err.value = errText(e) }
}
function closeView() { if (view.value?.url) URL.revokeObjectURL(view.value.url); view.value = null }
function step(d) {
  const i = images.value.findIndex(a => a.id === view.value.a.id)
  const next = images.value[(i + d + images.value.length) % images.value.length]
  closeView(); openImage(next)
}
async function saveCaption() {
  try { const r = await api.setAttachmentCaption(view.value.a.id, view.value.caption); view.value.a = r; items.value = items.value.map(x => (x.id === r.id ? r : x)) }
  catch (e) { err.value = errText(e) }
}
async function openDoc(a) {
  try {
    const b = await api.attachmentBlob(a.id)
    const u = URL.createObjectURL(b)
    if (a.content_type === 'application/pdf') { window.open(u, '_blank', 'noopener'); setTimeout(() => URL.revokeObjectURL(u), 60000) } else { save(u, a.filename) }
  } catch (e) { err.value = errText(e) }
}
async function download(a) {
  try { save(URL.createObjectURL(await api.attachmentBlob(a.id, false, true)), a.filename) } catch (e) { err.value = errText(e) }
}
function save(u, name) { const l = document.createElement('a'); l.href = u; l.download = name; l.click(); setTimeout(() => URL.revokeObjectURL(u), 1000) }
async function remove(a) {
  if (!confirm(t('„{n}“ löschen?', { n: a.filename }))) return
  try { await api.deleteAttachment(a.id); if (view.value?.a.id === a.id) closeView(); await load() } catch (e) { err.value = errText(e) }
}
onMounted(load)
onBeforeUnmount(() => { revokeThumbs(); closeView() })
watch(() => [props.objectType, props.objectId], load)
</script>
