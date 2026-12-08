<template>
  <router-link v-slot="{ href, navigate, isActive }" :to="link.to" custom>
    <a
      :href="href"
      @click="navigate"
      class="relative flex items-center gap-2 rounded-lg p-2 transition-colors w-full"
      :class="[isActive
        ? 'bg-white/20 text-white font-medium'
        : 'hover:bg-white/10 hover:text-white',
        collapsed ? 'justify-center' : '']"
      :title="collapsed ? (link.desc ? `${link.label} – ${link.desc}` : link.label) : link.desc"
    >
      <svg v-if="!nested" class="w-[18px] h-[18px] flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" :d="link.icon"/>
      </svg>
      <span v-if="!collapsed" class="truncate">{{ link.label }}</span>
    </a>
  </router-link>
</template>

<script setup>
defineProps({
  link:      { type: Object,  required: true },
  collapsed: { type: Boolean, default: false },
  nested:    { type: Boolean, default: false },   // Untereintrag einer Gruppe: ohne Icon (Linie links kommt von der Gruppe)
})
</script>
