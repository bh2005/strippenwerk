<template>
  <div v-if="show" class="grid grid-cols-3 gap-3 col-span-full">
    <div><label :class="lbl">{{ $t('Anzahl parallel') }}</label><input v-model.number="m.parallel_count" type="number" min="1" :class="inp" placeholder="z.B. 3" /></div>
    <div><label :class="lbl">{{ $t('Adern je Kabel') }}</label><input v-model.number="m.core_count" type="number" min="1" :class="inp" placeholder="z.B. 1" /></div>
    <div><label :class="lbl">{{ $t('Querschnitt (mm²)') }}</label><input v-model.number="m.cross_section_mm2" type="number" min="0" step="any" :class="inp" placeholder="z.B. 300" /></div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { inp, lbl } from '../ui.js'
import { cableTypes } from '../catalog.js'

/** Kabelaufbau (Anzahl parallel, Adern, Querschnitt) – nur für Stromkabel sichtbar (Kabelart der Kategorie „Strom“). Bearbeitet das Formularobjekt direkt. */
const props = defineProps({ modelValue: { type: Object, required: true }, cableType: { type: String, default: '' } })
const m = props.modelValue
const show = computed(() => (cableTypes.value || []).find(t => t.name === props.cableType)?.category === 'power')
</script>
